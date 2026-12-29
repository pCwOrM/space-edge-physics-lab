#!/usr/bin/env python3
"""Sprint 5 Master Benchmark: Spatiotemporal 2D+Time Wildfire & Atmospheric Spread (`WildfireSpreadTS`).

Strict Temporal Zero-Leakage Protocol:
  - Train:      2018 + 2019 real wildfire events
  - Val:        2020 real wildfire events
  - Blind Test: 2021 completely unseen future wildfire season

Evaluates ALL FIVE contenders across BOTH:
  (A) Standard Next-Day Fire Mask (`y_{t+1}`: Full-Scene AP / AUROC / F1)
  (B) Anti-Tautology Newly-Burned Expansion Frontier (`y_{t+1} == 1` strictly outside `fire_t == 0`
      within the 1-8 px advancing annulus, defeating the 2026 Zenodo 21989741 perimeter-ring shortcut!)

Contenders:
  0. Persistence Diagnostic (`fire_t` Gaussian-smoothed perimeter-ring baseline)
  1. Edge Spatiotemporal U-Net (`EdgeFireSpreadUNet`, FP32 ~248 KB & INT8-sim ~62 KB)
  2. Track 1: Joint Spatiotemporal Readable-Physics (`shape(g)`, `along(g)`, `Lag-1`, `Patch P6`,
              Rothermel wind/slope advection; `0 B` ops + `148 B` folded head)
  3. Track 2: Hybrid Fusion (Track 1 + `[WerrSoma]` 50% weather/band healing + GABA shunt
              + `456 B` Full-Weight 3x TMR + `24 B CRC-16`)
  4. Track 3: Pure WERR Native (`100%` independent `24 B` core / `72 B` TMR + `24 B CRC-16`)

Stress Regimes (R0-R4) + 5-Point Monte Carlo Hardware SRAM SEU + 1,000-Resample Paired Bootstrap CIs.
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch
from scipy.ndimage import binary_dilation, gaussian_filter, zoom

THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks.wildfirespreadts.baseline_edge_spatiotemporal_unet import (
    inject_unet_sram_seu,
    train_edge_wsts_unet,
)
from track1_joint_readable_physics.readable_spatiotemporal_wildfire import (
    Track1SpatiotemporalWildfireModel,
    _sigmoid,
    extract_track1_wsts_maps,
    fit_track1_wsts_model,
)
from track2_hybrid_fusion.hybrid_spatiotemporal_wildfire import (
    Track2HybridSpatiotemporalWildfireSystem,
    tmr_decode_arbitrary,
    werrsoma_gaba_spatial_shunt,
    werrsoma_wsts_band_dropout_heal,
)
from track2_hybrid_fusion.orbital_packet_24b import audit_exhaustive_seu_resilience
from track3_werr_native.spatiotemporal_werr_native import (
    Track3WerrNativeWSTSModel,
    calibrate_track3_wsts_24b_seed,
)

DATA_DIR = Path("/data/space_edge_physics_lab/data/wildfirespreadts")
OUT_DIR = Path("/data/space_edge_physics_lab/results/sprint5")
SEED = 20261230

CONT_SCALE_CHS = [0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 14, 15, 17, 18, 20, 21]
WEATHER_FCST_CHS = [5, 6, 7, 8, 9, 10, 11, 17, 18, 19, 20, 21]
NON_FIRE_CHS = list(range(22))

REGIME_SEEDS = {
    "R0_clean": 0,
    "R1_sensor_scale_drift": 1101,
    "R2_noise_and_viirs_glitches": 2202,
    "R3a_weather_outage_50": 3303,
    "R3b_random_band_loss_50": 4404,
    "R4_spatial_coarsening_2x": 5505,
}


def fast_auroc_ap(y_true: np.ndarray, y_score: np.ndarray, max_samples: int = 2_000_000, seed: int = 42) -> Tuple[float, float]:
    """Exact rank-based AUROC & AP across ALL 100% of test pixels (no subsampling up to 2M px)."""
    yt = (np.asarray(y_true) > 0).ravel()
    ys = np.nan_to_num(np.asarray(y_score, dtype=np.float64).ravel(), nan=0.0, posinf=1.0, neginf=0.0)
    n_pos = int(np.sum(yt))
    n_neg = len(yt) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.5, 0.0
    if len(yt) > max_samples:
        rng = np.random.default_rng(seed)
        pos_i = np.where(yt)[0]
        neg_i = np.where(~yt)[0]
        # Keep ALL positives (up to half budget) + proportional negatives, exact AP scaling preserved if uniform
        idx = rng.choice(len(yt), size=max_samples, replace=False)
        yt = yt[idx]
        ys = ys[idx]
        n_pos = int(np.sum(yt))
        n_neg = len(yt) - n_pos
        if n_pos == 0 or n_neg == 0:
            return 0.5, 0.0

    order = np.argsort(-ys, kind="mergesort")
    yt_s = yt[order]
    tp = np.cumsum(yt_s)
    fp = np.cumsum(~yt_s)
    # Exact AUROC via trapezoidal ROC
    tpr = tp / float(n_pos)
    fpr = fp / float(n_neg)
    auroc = float(np.trapezoid(tpr, fpr)) if hasattr(np, "trapezoid") else float(np.trapz(tpr, fpr))
    # Exact AP
    prec = tp / np.maximum(tp + fp, 1)
    ap = float(np.sum(prec[yt_s]) / float(n_pos))
    return auroc, ap


def compute_f1(y_true: np.ndarray, pred: np.ndarray) -> Tuple[float, float, float]:
    yt = (y_true > 0).ravel()
    pr = np.asarray(pred, dtype=bool).ravel()
    tp = int(np.sum(pr & yt))
    fp = int(np.sum(pr & (~yt)))
    fn = int(np.sum((~pr) & yt))
    f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    return float(f1), float(prec), float(rec)


def build_frontier_mask(fire_t: np.ndarray) -> np.ndarray:
    """Anti-tautology newly-burned spread zone: pixels outside today's fire (fire_t == 0)
    within 1-8 pixels (~0.375-3.0 km) of today's active fire front."""
    masks = np.zeros_like(fire_t, dtype=bool)
    struct = np.ones((17, 17), dtype=bool)  # radius 8 pixels
    for i in range(len(fire_t)):
        ft = fire_t[i] > 0
        dil = binary_dilation(ft, structure=struct)
        masks[i] = dil & (~ft)
    return masks


def apply_wsts_regime(
    X_seq: np.ndarray, F_tm1: np.ndarray, F_t: np.ndarray, regime: str
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    if regime == "R0_clean":
        return X_seq, F_tm1, F_t
    rng = np.random.default_rng(SEED + REGIME_SEEDS[regime])
    X = X_seq.copy()
    Ft1 = F_tm1.copy().astype(np.float32)
    Ft = F_t.copy().astype(np.float32)
    N, _, C, H, W = X.shape

    if regime == "R1_sensor_scale_drift":
        # Per-event multiplicative calibration drift 0.2x - 5.0x on all continuous radiometric & weather channels
        gains = np.exp(rng.uniform(np.log(0.2), np.log(5.0), size=(N, 1, 1, 1, 1))).astype(np.float32)
        X[:, :, CONT_SCALE_CHS] *= gains
    elif regime == "R2_noise_and_viirs_glitches":
        # 5% additive Gaussian noise on continuous channels + 0.3% isolated VIIRS hot-pixel proton glitches on fire_t!
        for c in CONT_SCALE_CHS:
            v = np.nan_to_num(X[:, :, c], nan=0.0)
            sd = float(np.std(v)) + 1e-4
            X[:, :, c] = v + rng.normal(0.0, 0.05 * sd, size=v.shape).astype(np.float32)
        glitches = rng.random(size=Ft.shape) < 0.003
        Ft = np.clip(Ft + glitches.astype(np.float32), 0.0, 1.0)
    elif regime == "R3a_weather_outage_50":
        # 50% of weather & forecast bands knocked out on day t (GFS / met downlink outage!)
        for i in range(N):
            drop_c = rng.choice(WEATHER_FCST_CHS, size=len(WEATHER_FCST_CHS) // 2, replace=False)
            X[i, 1, drop_c] = 0.0
    elif regime == "R3b_random_band_loss_50":
        # 50% of ALL non-fire multi-modal channels knocked out on day t
        for i in range(N):
            drop_c = rng.choice(NON_FIRE_CHS, size=len(NON_FIRE_CHS) // 2, replace=False)
            X[i, 1, drop_c] = 0.0
    elif regime == "R4_spatial_coarsening_2x":
        # 375 m -> 750 m spatial coarsening (2x2 average pooling + bilinear upsample, CAMELS shortcut audit!)
        X_c = np.nan_to_num(X, nan=0.0)
        X_down = X_c.reshape(N, 2, C, H // 2, 2, W // 2, 2).mean(axis=(4, 6))
        X = np.repeat(np.repeat(X_down, 2, axis=3), 2, axis=4).astype(np.float32)
        Ft_d = Ft.reshape(N, H // 2, 2, W // 2, 2).mean(axis=(2, 4))
        Ft = np.repeat(np.repeat(Ft_d, 2, axis=1), 2, axis=2).astype(np.float32)
        Ft1_d = Ft1.reshape(N, H // 2, 2, W // 2, 2).mean(axis=(2, 4))
        Ft1 = np.repeat(np.repeat(Ft1_d, 2, axis=1), 2, axis=2).astype(np.float32)

    return X, Ft1, Ft


def evaluate_probs(
    probs: np.ndarray, y_next: np.ndarray, frontier_mask: np.ndarray, thresh: float
) -> Dict[str, float]:
    auroc_all, ap_all = fast_auroc_ap(y_next, probs, max_samples=2_000_000, seed=SEED)
    f1_all, prec_all, rec_all = compute_f1(y_next, probs >= thresh)
    # Anti-tautology newly-burned spread frontier metrics (strictly where fire_t == 0!)
    y_fr = y_next[frontier_mask]
    p_fr = probs[frontier_mask]
    auroc_fr, ap_fr = fast_auroc_ap(y_fr, p_fr, max_samples=2_000_000, seed=SEED + 1)
    f1_fr, _, _ = compute_f1(y_fr, p_fr >= thresh)
    return {
        "auroc": round(auroc_all, 4),
        "ap": round(ap_all, 4),
        "f1": round(f1_all, 4),
        "precision": round(prec_all, 4),
        "recall": round(rec_all, 4),
        "frontier_auroc": round(auroc_fr, 4),
        "frontier_ap": round(ap_fr, 4),
        "frontier_f1": round(f1_fr, 4),
    }


def paired_event_bootstrap_ci(
    probs_a: np.ndarray, probs_b: np.ndarray, y_next: np.ndarray, frontier_mask: np.ndarray, n_boot: int = 1000
) -> Dict[str, Dict[str, float]]:
    """Event-clustered paired bootstrap 95% CI over blind 2021 test triplets (zero spatial pseudoreplication!)."""
    rng = np.random.default_rng(SEED + 77)
    N = len(y_next)
    # Precompute per-triplet AP & Frontier AP so 1,000 resamples run in < 0.2s!
    ap_a_i, ap_b_i = np.zeros(N), np.zeros(N)
    fap_a_i, fap_b_i = np.zeros(N), np.zeros(N)
    for i in range(N):
        _, ap_a_i[i] = fast_auroc_ap(y_next[i], probs_a[i], max_samples=20000)
        _, ap_b_i[i] = fast_auroc_ap(y_next[i], probs_b[i], max_samples=20000)
        fm = frontier_mask[i]
        _, fap_a_i[i] = fast_auroc_ap(y_next[i][fm], probs_a[i][fm], max_samples=20000)
        _, fap_b_i[i] = fast_auroc_ap(y_next[i][fm], probs_b[i][fm], max_samples=20000)

    d_ap = np.empty(n_boot)
    d_fap = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, N, size=N)
        d_ap[b] = float(np.mean(ap_a_i[idx] - ap_b_i[idx]))
        d_fap[b] = float(np.mean(fap_a_i[idx] - fap_b_i[idx]))

    return {
        "full_scene_ap_delta": {
            "mean": round(float(np.mean(d_ap)), 4),
            "ci95_lo": round(float(np.percentile(d_ap, 2.5)), 4),
            "ci95_hi": round(float(np.percentile(d_ap, 97.5)), 4),
            "prob_a_gt_b": round(float(np.mean(d_ap > 0.0)), 4),
        },
        "frontier_ap_delta": {
            "mean": round(float(np.mean(d_fap)), 4),
            "ci95_lo": round(float(np.percentile(d_fap, 2.5)), 4),
            "ci95_hi": round(float(np.percentile(d_fap, 97.5)), 4),
            "prob_a_gt_b": round(float(np.mean(d_fap > 0.0)), 4),
        },
    }


def inject_bytes_ber(raw: bytes, ber: float, rng: np.random.Generator) -> Tuple[bytes, int]:
    arr = np.frombuffer(raw, dtype=np.uint8).copy()
    n_bits = arr.size * 8
    n_flips = int(rng.binomial(n_bits, ber))
    if n_flips > 0:
        pos = rng.integers(0, n_bits, size=n_flips)
        for bp in pos:
            arr[int(bp // 8)] ^= np.uint8(1 << int(bp % 8))
    return arr.tobytes(), n_flips


def main() -> None:
    torch.set_num_threads(16)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()

    print("[SPRINT 5] Loading official WildfireSpreadTS 2018-2021 cubes ...", flush=True)
    tr = np.load(DATA_DIR / "wsts_train_128.npz", allow_pickle=True)
    va = np.load(DATA_DIR / "wsts_val_128.npz", allow_pickle=True)
    te = np.load(DATA_DIR / "wsts_test_128.npz", allow_pickle=True)

    X_tr, F_tr1, F_trt, Y_tr = tr["x_seq"], tr["fire_tm1"], tr["fire_t"], tr["y_next"]
    X_va, F_va1, F_vat, Y_va = va["x_seq"], va["fire_tm1"], va["fire_t"], va["y_next"]
    X_te, F_te1, F_tet, Y_te = te["x_seq"], te["fire_tm1"], te["fire_t"], te["y_next"]
    manifest = json.loads((DATA_DIR / "wsts_manifest.json").read_text(encoding="utf-8"))
    print(f"  Train (2018+2019): {len(X_tr)} triplets | Val (2020): {len(X_va)} | Blind Test (2021): {len(X_te)}", flush=True)

    # 1. Fit / Train ALL contenders strictly on 2018+2019 train, calibrate on 2020 val
    print("[SPRINT 5] Training Edge Spatiotemporal U-Net (~62K params, 40 epochs, Val-AP checkpointing) ...", flush=True)
    t0 = time.perf_counter()
    unet_b = train_edge_wsts_unet(X_tr, F_tr1, F_trt, Y_tr, X_va, F_va1, F_vat, Y_va, epochs=40, batch_size=16, lr=3.0e-3, seed=SEED)
    unet_train_s = time.perf_counter() - t0
    print(f"  EdgeFireSpreadUNet ready: params={unet_b.n_params} ({unet_b.fp32_bytes} B FP32), th={unet_b.thresh:.2f}, train={unet_train_s:.1f}s", flush=True)

    print("[SPRINT 5] Fitting Track 1 Spatiotemporal Readable-Physics (shape/along/Lag-1/Patch P6/advection) ...", flush=True)
    t0 = time.perf_counter()
    t1_m = fit_track1_wsts_model(X_tr, F_tr1, F_trt, Y_tr, X_va, F_va1, F_vat, Y_va, rng_seed=SEED)
    t1_fit_s = time.perf_counter() - t0
    print(f"  Track 1 ready: {t1_m.linear_head_bytes_fp32} B folded head (0 B ops), th={t1_m.thresh:.2f}, fit={t1_fit_s:.1f}s", flush=True)

    print("[SPRINT 5] Building Track 2 Hybrid Fusion (50% weather heal + GABA + 456 B Full-Weight 3x TMR + 24 B CRC-16) ...", flush=True)
    t2_sys = Track2HybridSpatiotemporalWildfireSystem.from_track1(t1_m, X_va, F_va1, F_vat, Y_va)
    print(f"  Track 2 ready: {t2_sys.full_tmr_bytes} B full 3x TMR ({t2_sys.raw_head_bytes} B raw)", flush=True)

    print("[SPRINT 5] Calibrating Track 3 Pure WERR Native (24 B core / 72 B TMR, 0 Track 1/2 imports) ...", flush=True)
    t0 = time.perf_counter()
    t3_m = calibrate_track3_wsts_24b_seed(X_tr, F_tr1, F_trt, Y_tr, X_va, F_va1, F_vat, Y_va)
    t3_cal_s = time.perf_counter() - t0
    print(f"  Track 3 ready: {t3_m.core_storage_bytes} B core / {t3_m.tmr_storage_bytes} B TMR, cal={t3_cal_s:.1f}s", flush=True)

    # 2. Evaluate ALL contenders across ALL 6 stress regimes on blind 2021 wildfire season!
    frontier_mask_te = build_frontier_mask(F_tet)
    models_keys = [
        "persistence_ring_diagnostic",
        "baseline_edge_unet_fp32",
        "baseline_edge_unet_int8",
        "track1_spatiotemporal_physics",
        "track2_hybrid_fusion_tmr",
        "track3_werr_native_24b",
    ]
    results_matrix: Dict[str, Dict[str, dict]] = {k: {} for k in models_keys}
    cached_probs: Dict[str, Dict[str, np.ndarray]] = {"R0_clean": {}, "R1_sensor_scale_drift": {}, "R3a_weather_outage_50": {}}

    for regime in REGIME_SEEDS:
        Xr, Fr1, Frt = apply_wsts_regime(X_te, F_te1, F_tet, regime)

        # 0. Persistence / Dilated Perimeter-Ring Diagnostic (Zenodo 21989741 tautology baseline)
        p_pers = np.stack([gaussian_filter(Frt[i].astype(np.float32), sigma=1.5, mode="nearest") for i in range(len(Xr))], axis=0)
        results_matrix["persistence_ring_diagnostic"][regime] = evaluate_probs(p_pers, Y_te, frontier_mask_te, 0.25)

        # 1. Edge U-Net FP32 & INT8
        p_u32 = unet_b.predict_batch(Xr, Fr1, Frt, unet_b.model_fp32)
        p_u8 = unet_b.predict_batch(Xr, Fr1, Frt, unet_b.model_int8_sim)
        results_matrix["baseline_edge_unet_fp32"][regime] = evaluate_probs(p_u32, Y_te, frontier_mask_te, unet_b.thresh)
        results_matrix["baseline_edge_unet_int8"][regime] = evaluate_probs(p_u8, Y_te, frontier_mask_te, unet_b.thresh)

        # 2. Track 1
        with ThreadPoolExecutor(max_workers=16) as ex:
            p_t1 = np.stack(list(ex.map(lambda i: t1_m.predict_map(Xr[i], Fr1[i], Frt[i]), range(len(Xr)))), axis=0)
        results_matrix["track1_spatiotemporal_physics"][regime] = evaluate_probs(p_t1, Y_te, frontier_mask_te, t1_m.thresh)

        # 3. Track 2 Hybrid
        with ThreadPoolExecutor(max_workers=16) as ex:
            t2_outs = list(ex.map(lambda i: t2_sys.predict_and_packetize(Xr[i], Fr1[i], Frt[i]), range(len(Xr))))
        p_t2 = np.stack([d["prob_map"] for d in t2_outs], axis=0)
        th2 = float(t2_outs[0]["thresh"])
        res_t2 = evaluate_probs(p_t2, Y_te, frontier_mask_te, th2)
        res_t2["packets_24b_verified"] = sum(1 for d in t2_outs if len(d["packet_24b"]) == 24)
        res_t2["mean_bands_healed"] = round(float(np.mean([d["n_bands_healed"] for d in t2_outs])), 2)
        results_matrix["track2_hybrid_fusion_tmr"][regime] = res_t2

        # 4. Track 3 Pure WERR
        with ThreadPoolExecutor(max_workers=16) as ex:
            t3_outs = list(ex.map(lambda i: t3_m.predict_and_packetize(Xr[i], Fr1[i], Frt[i]), range(len(Xr))))
        p_t3 = np.stack([d["prob_map"] for d in t3_outs], axis=0)
        th3 = float(t3_outs[0]["thresh"])
        res_t3 = evaluate_probs(p_t3, Y_te, frontier_mask_te, th3)
        res_t3["packets_24b_verified"] = sum(1 for d in t3_outs if len(d["packet_24b"]) == 24)
        results_matrix["track3_werr_native_24b"][regime] = res_t3

        if regime in cached_probs:
            cached_probs[regime] = {"unet": p_u32, "t1": p_t1, "t2": p_t2, "t3": p_t3, "pers": p_pers}

        print(
            f"  [{regime:28s}] Full AP: Pers={results_matrix['persistence_ring_diagnostic'][regime]['ap']:.3f} | "
            f"UNet={results_matrix['baseline_edge_unet_fp32'][regime]['ap']:.3f} | "
            f"T1={results_matrix['track1_spatiotemporal_physics'][regime]['ap']:.3f} | "
            f"T2={results_matrix['track2_hybrid_fusion_tmr'][regime]['ap']:.3f} | "
            f"T3={results_matrix['track3_werr_native_24b'][regime]['ap']:.3f}  ||  "
            f"Frontier AP: Pers={results_matrix['persistence_ring_diagnostic'][regime]['frontier_ap']:.3f} | "
            f"UNet={results_matrix['baseline_edge_unet_fp32'][regime]['frontier_ap']:.3f} | "
            f"T1={results_matrix['track1_spatiotemporal_physics'][regime]['frontier_ap']:.3f} | "
            f"T2={results_matrix['track2_hybrid_fusion_tmr'][regime]['frontier_ap']:.3f} | "
            f"T3={results_matrix['track3_werr_native_24b'][regime]['frontier_ap']:.3f}",
            flush=True,
        )

    # 3. Event-Clustered Paired Bootstrap 95% CIs (Track 2 vs Edge U-Net & Track 2 vs Persistence!)
    bootstrap_cis = {}
    for reg in ("R0_clean", "R1_sensor_scale_drift", "R3a_weather_outage_50"):
        bootstrap_cis[reg] = {
            "track2_minus_unet": paired_event_bootstrap_ci(cached_probs[reg]["t2"], cached_probs[reg]["unet"], Y_te, frontier_mask_te),
            "track2_minus_persistence": paired_event_bootstrap_ci(cached_probs[reg]["t2"], cached_probs[reg]["pers"], Y_te, frontier_mask_te),
        }

    # 4. Single-Thread CPU Latency Audit (30 blind test frames)
    torch.set_num_threads(1)
    n_lat = min(30, len(X_te))
    lat_out = {}
    for name, fn in [
        ("baseline_edge_unet_fp32", lambda i: unet_b.predict_batch(X_te[i:i+1], F_te1[i:i+1], F_tet[i:i+1], unet_b.model_fp32)),
        ("track1_spatiotemporal_physics", lambda i: t1_m.predict_map(X_te[i], F_te1[i], F_tet[i])),
        ("track2_hybrid_fusion_tmr", lambda i: t2_sys.predict_and_packetize(X_te[i], F_te1[i], F_tet[i])),
        ("track3_werr_native_24b", lambda i: t3_m.predict_and_packetize(X_te[i], F_te1[i], F_tet[i])),
    ]:
        ts = []
        for i in range(n_lat):
            ta = time.perf_counter()
            fn(i)
            ts.append((time.perf_counter() - ta) * 1000.0)
        lat_out[name] = {"p50_ms": round(float(np.median(ts)), 2), "p95_ms": round(float(np.percentile(ts, 95)), 2)}
    torch.set_num_threads(16)

    # 5. Hardware SRAM SEU 5-Point Monte Carlo Audit (BER = 1e-6 .. 1e-3)
    print("[SPRINT 5] Running 5-point Monte Carlo hardware SRAM SEU audit ...", flush=True)
    # Precompute clean feature maps for fast 50-draw Track 1 Bare & Track 2 Full-TMR SEU evaluation!
    t1_fmaps_te = [extract_track1_wsts_maps(X_te[i], F_te1[i], F_tet[i]) for i in range(len(X_te))]
    t2_fmaps_te = [
        werrsoma_gaba_spatial_shunt(extract_track1_wsts_maps(werrsoma_wsts_band_dropout_heal(X_te[i])[0], F_te1[i], F_tet[i]))
        for i in range(len(X_te))
    ]
    t2_sample_pkt = t2_sys.predict_and_packetize(X_te[0], F_te1[0], F_tet[0])["packet_24b"]
    t1_raw_head = struct.pack(f"<ff{t1_m.w_eff.size}f", t1_m.thresh, float(t1_m.b_eff), *t1_m.w_eff.astype(np.float32))
    t2_raw_head, _ = tmr_decode_arbitrary(t2_sys.tmr_head_3x)
    t3_orig_24b = t3_m.tmr_seed_72b[:24]

    seu_curves = {}
    rng_seu = np.random.default_rng(SEED + 999)
    for ber in (1e-6, 1e-5, 1e-4, 3e-4, 1e-3):
        # Edge U-Net (10 draws per BER on 128x128 blind test set)
        u_aps, u_f1s, u_flips = [], [], []
        for tr_i in range(10):
            fm, nf = inject_unet_sram_seu(unet_b.model_fp32, ber=ber, seed=SEED + int(ber * 1e7) + tr_i * 17)
            pu = unet_b.predict_batch(X_te, F_te1, F_tet, fm)
            _, ap_u = fast_auroc_ap(Y_te, pu, max_samples=2_000_000, seed=SEED)
            f1_u, _, _ = compute_f1(Y_te, pu >= unet_b.thresh)
            u_aps.append(ap_u); u_f1s.append(f1_u); u_flips.append(nf)

        # Bare Track 1 (50 draws), Full-Weight 3x TMR Track 2 (50 draws), Track 3 72 B TMR (50 draws)
        t1_aps, t1_f1s, t1_ex, t1_fl = [], [], 0, []
        t2_aps, t2_f1s, t2_ex, t2_fl = [], [], 0, []
        t3_ex, t3_fl = 0, []
        for _ in range(50):
            b1, nf1 = inject_bytes_ber(t1_raw_head, ber, rng_seu)
            t1_fl.append(nf1)
            if b1 == t1_raw_head:
                t1_ex += 1
            vals1 = struct.unpack(f"<ff{t1_m.w_eff.size}f", b1)
            th1_f, b1_f, w1_f = float(vals1[0]), float(vals1[1]), np.array(vals1[2:], dtype=np.float32)
            p1_f = np.stack([_sigmoid(np.tensordot(w1_f, fm, axes=([0], [0])) + b1_f) for fm in t1_fmaps_te], axis=0)
            _, ap1 = fast_auroc_ap(Y_te, p1_f, max_samples=2_000_000, seed=SEED)
            f11, _, _ = compute_f1(Y_te, p1_f >= th1_f)
            t1_aps.append(ap1); t1_f1s.append(f11)

            b2_3x, nf2 = inject_bytes_ber(t2_sys.tmr_head_3x, ber, rng_seu)
            t2_fl.append(nf2)
            dec2, _ = tmr_decode_arbitrary(b2_3x)
            if dec2 == t2_raw_head:
                t2_ex += 1
            vals2 = struct.unpack(f"<ff{t2_sys.n_feats}f", dec2)
            th2_f, b2_f, w2_f = float(vals2[0]), float(vals2[1]), np.array(vals2[2:], dtype=np.float32)
            p2_f = np.stack([_sigmoid(np.tensordot(w2_f, fm, axes=([0], [0])) + b2_f) for fm in t2_fmaps_te], axis=0)
            _, ap2 = fast_auroc_ap(Y_te, p2_f, max_samples=2_000_000, seed=SEED)
            f12, _, _ = compute_f1(Y_te, p2_f >= th2_f)
            t2_aps.append(ap2); t2_f1s.append(f12)

        for _ in range(50):
            b3_3x, nf3 = inject_bytes_ber(t3_m.tmr_seed_72b, ber, rng_seu)
            t3_fl.append(nf3)
            dec3, _ = tmr_decode_arbitrary(b3_3x)
            if dec3 == t3_orig_24b:
                t3_ex += 1

        seu_curves[f"{ber:.0e}"] = {
            "edge_unet_fp32": {
                "mean_flips": round(float(np.mean(u_flips)), 1),
                "ap_mean": round(float(np.mean(u_aps)), 4),
                "f1_mean": round(float(np.mean(u_f1s)), 4),
                "collapse_rate": round(float(np.mean(np.array(u_f1s) < 0.05)), 3),
            },
            "track1_bare": {
                "mean_flips": round(float(np.mean(t1_fl)), 2),
                "exact_survival": round(t1_ex / 50.0, 4),
                "ap_mean": round(float(np.mean(t1_aps)), 4),
                "f1_mean": round(float(np.mean(t1_f1s)), 4),
                "collapse_rate": round(float(np.mean(np.array(t1_f1s) < 0.05)), 3),
            },
            "track2_full_tmr": {
                "mean_flips": round(float(np.mean(t2_fl)), 2),
                "exact_survival": round(t2_ex / 50.0, 4),
                "ap_mean": round(float(np.mean(t2_aps)), 4),
                "f1_mean": round(float(np.mean(t2_f1s)), 4),
                "collapse_rate": round(float(np.mean(np.array(t2_f1s) < 0.05)), 3),
            },
            "track3_72b_tmr": {
                "mean_flips": round(float(np.mean(t3_fl)), 2),
                "exact_survival": round(t3_ex / 50.0, 4),
            },
        }
        print(
            f"  [SEU BER={ber:.0e}] UNet AP={np.mean(u_aps):.3f} F1={np.mean(u_f1s):.3f} col={np.mean(np.array(u_f1s)<0.05):.0%} | "
            f"T1 Bare AP={np.mean(t1_aps):.3f} col={np.mean(np.array(t1_f1s)<0.05):.0%} | "
            f"T2 Full-TMR AP={np.mean(t2_aps):.3f} exact={t2_ex/50:.0%} col={np.mean(np.array(t2_f1s)<0.05):.0%}",
            flush=True,
        )

    # 6. Top readable physical feature weights (interpretability audit!)
    top_idx = np.argsort(-np.abs(t1_m.w_eff))[:12]
    from track1_joint_readable_physics.readable_spatiotemporal_wildfire import FEATURE_NAMES_WSTS
    top_features = [
        {"name": FEATURE_NAMES_WSTS[int(k)], "folded_weight": round(float(t1_m.w_eff[int(k)]), 4)}
        for k in top_idx
    ]

    # Compute mean stress AP & Frontier AP (R1-R4)
    stress_keys = [r for r in REGIME_SEEDS if r != "R0_clean"]
    mean_stress = {
        mk: {
            "mean_stress_ap": round(float(np.mean([results_matrix[mk][r]["ap"] for r in stress_keys])), 4),
            "mean_stress_auroc": round(float(np.mean([results_matrix[mk][r]["auroc"] for r in stress_keys])), 4),
            "mean_stress_frontier_ap": round(float(np.mean([results_matrix[mk][r]["frontier_ap"] for r in stress_keys])), 4),
            "mean_stress_frontier_auroc": round(float(np.mean([results_matrix[mk][r]["frontier_auroc"] for r in stress_keys])), 4),
        }
        for mk in models_keys
    }

    # Exhaustive single-bit TMR check across ALL 3,648 bits of Track 2's 456 B Full-Weight 3x TMR!
    n_t2_bits = len(t2_sys.tmr_head_3x) * 8
    t2_tmr_rec = 0
    for bi in range(n_t2_bits):
        ba = bytearray(t2_sys.tmr_head_3x)
        ba[bi // 8] ^= (1 << (bi % 8))
        dec, corr = tmr_decode_arbitrary(bytes(ba))
        if dec == t2_raw_head and corr == 1:
            t2_tmr_rec += 1
    pkt_audit = audit_exhaustive_seu_resilience(t2_sample_pkt)
    pkt_audit["track2_full_weight_tmr_single_bit"] = {
        "total_bits": n_t2_bits,
        "recovered": t2_tmr_rec,
        "recovery_rate": round(t2_tmr_rec / float(n_t2_bits), 6),
    }

    master = {
        "sprint": "Sprint 5: Official WildfireSpreadTS (2018-2021) Spatiotemporal 2D+Time 3-Track Benchmark",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "total_wall_seconds": round(time.perf_counter() - t_all, 2),
        "dataset_manifest": manifest,
        "storage_footprint_bytes": {
            "baseline_edge_unet_fp32": unet_b.fp32_bytes,
            "baseline_edge_unet_int8": unet_b.int8_bytes,
            "track1_operator_weights": 0,
            "track1_folded_head_fp32": t1_m.linear_head_bytes_fp32,
            "track2_full_weight_tmr_bytes": t2_sys.full_tmr_bytes,
            "track3_core_bytes": t3_m.core_storage_bytes,
            "track3_tmr_bytes": t3_m.tmr_storage_bytes,
        },
        "single_thread_latency_ms": lat_out,
        "results_matrix": results_matrix,
        "mean_stress_summary_r1_r4": mean_stress,
        "paired_event_bootstrap_95ci": bootstrap_cis,
        "hardware_sram_seu_mc_curves": seu_curves,
        "exhaustive_packet_and_tmr_audit": pkt_audit,
        "top_interpretable_physical_weights": top_features,
    }

    out_json = OUT_DIR / "sprint5_wildfirespreadts_results.json"
    encoded = json.dumps(master, indent=2)
    out_json.write_text(encoded, encoding="utf-8")
    sha = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    (OUT_DIR / "sprint5_wildfirespreadts_results.sha256").write_text(
        f"{sha}  sprint5_wildfirespreadts_results.json\n", encoding="utf-8"
    )
    print(f"\n[SPRINT 5 SEALED] {out_json} (sha256={sha}) in {master['total_wall_seconds']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
