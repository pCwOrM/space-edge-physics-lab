#!/usr/bin/env python3
"""Unified Sprint 1 Benchmark: Sen2Fire Three-Track + Quantized Edge CNN Orbital Stress Suite.

Evaluates ALL contenders on the EXACT SAME official Sen2Fire split
(Zenodo 10881058; train = scene1+2 [1,458], val = scene3 [504], test = scene4 [504]):
  0. Baseline: Compact OroraTech-style Edge CNN (FP32, INT8-sim, and SRAM SEU bit-flips)
  1. Track 1: Joint Readable-Physics (Weight-free operators + Patch P6 + Lag-1 + linear readout)
  2. Track 2: Hybrid Fusion (Track 1 + [NASA Space Apps 2026 OrbitalSAR 24B CRC-16]
              + [WerrSoma / SomaOrbit] 72B TMR & 50% channel-dropout healing reflex)
  3. Track 3: Pure WERR Native (100% independent [WerrSoma] 24B O(1) Q16.16 dM + Z/9Z
              + GABA E/I homeostasis + 72B TMR + [OrbitalSAR] 24B CRC-16; zero Track 1 code)

Identical 6 Orbital Test Regimes on Held-Out Unseen Geography (scene4, 504 patches):
  - R0_clean:           Unmodified held-out scene4 (512x512, 10m GSD)
  - R1_exposure_shift:  0.2x-5.0x multiplicative radiometric/sun-glint gain shift on bands 0..11
  - R2_noise_cosmic:    5% Gaussian readout noise + 0.2% cosmic-ray hot-pixel impulses (+3.0 spikes)
  - R3a_bandloss_aux50: 50% spectral band loss (6 of 11 non-B12 Sentinel-2 bands zeroed; primary B12 intact)
  - R3b_bandloss_any50: 50% unconstrained random band loss (ANY 6 of 12 Sentinel-2 bands zeroed)
  - R4_res_10m_to_20m:  Spatial resolution coarsening 10m -> 20m (2x2 box-avg -> bilinear 512x512, CAMELS test)
  + Hardware SEU Audit: Exhaustive 192/192 CRC-16 + 576/576 72B TMR recovery vs Edge CNN SRAM SEU bit-flips!
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch
from scipy.ndimage import uniform_filter

THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks.sen2fire.baseline_edge_cnn import (
    EdgeCNNBundle,
    inject_sram_seu_bitflips,
    train_edge_cnn_baseline,
)
from track1_joint_readable_physics.readable_wildfire_operators import (
    Track1ReadableWildfireModel,
    extract_track1_pixel_features,
    fit_track1_model,
)
from track2_hybrid_fusion.hybrid_wildfire_core import Track2HybridWildfireSystem
from track2_hybrid_fusion.orbital_packet_24b import audit_exhaustive_seu_resilience
from track3_werr_native.wildfire_werr_native import (
    Track3WerrNativeModel,
    calibrate_track3_24b_seed,
)

SEED = 20261229

# Strictly deterministic regime offsets (never use Python's salted built-in hash())
REGIME_SEEDS: Dict[str, int] = {
    "R0_clean": 0,
    "R1_exposure_shift": 1001,
    "R2_noise_cosmic": 2002,
    "R3a_bandloss_aux50": 3003,
    "R3b_bandloss_any50": 4004,
    "R4_res_10m_to_20m": 5005,
}


def find_sen2fire_paths(data_root: Path) -> Tuple[Path, Path]:
    candidates = list(data_root.rglob("scene_1_patch_1_1.npz"))
    if not candidates:
        raise FileNotFoundError(f"Could not find scene_1_patch_1_1.npz under {data_root}")
    scene_root = candidates[0].parent.parent
    split_candidates = list(data_root.rglob("train.txt"))
    if not split_candidates:
        raise FileNotFoundError(f"Could not find train.txt under {data_root}")
    split_dir = split_candidates[0].parent
    return scene_root, split_dir


def read_split_list(scene_root: Path, list_file: Path) -> List[str]:
    lines = [ln.strip() for ln in list_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    paths = [str(scene_root / ln) for ln in lines]
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        raise FileNotFoundError(f"{len(missing)} patches missing, first: {missing[0]}")
    return paths


def load_sen2fire_patch(path: str) -> Tuple[np.ndarray, np.ndarray]:
    with np.load(path) as d:
        img = d["image"].astype(np.float32) / 10000.0
        aero = d["aerosol"].astype(np.float32)
        lbl = (d["label"] > 0).astype(np.uint8)
    patch_13 = np.concatenate([img, aero[np.newaxis, :, :]], axis=0)
    return patch_13, lbl


def apply_orbital_regime(patch_13: np.ndarray, regime: str, patch_idx: int) -> np.ndarray:
    """Apply deterministic seeded orbital stress perturbation to a (13, 512, 512) patch."""
    if regime == "R0_clean":
        return patch_13

    rng = np.random.default_rng(SEED + patch_idx * 97 + REGIME_SEEDS[regime])
    out = patch_13.copy()

    if regime == "R1_exposure_shift":
        gain = float(10.0 ** rng.uniform(np.log10(0.2), np.log10(5.0)))
        out[:12] *= gain
        return out

    if regime == "R2_noise_cosmic":
        for c in range(12):
            rms = float(np.sqrt(np.mean(out[c] * out[c]))) + 1e-5
            out[c] += rng.normal(0.0, 0.05 * rms, size=out[c].shape).astype(np.float32)
            hits = rng.random(out[c].shape) < 0.002
            out[c, hits] += 3.0
        out[:12] = np.maximum(out[:12], 0.0)
        return out

    if regime == "R3a_bandloss_aux50":
        drop_bands = rng.choice(np.arange(0, 11), size=6, replace=False)
        out[drop_bands] = 0.0
        return out

    if regime == "R3b_bandloss_any50":
        drop_bands = rng.choice(np.arange(0, 12), size=6, replace=False)
        out[drop_bands] = 0.0
        return out

    if regime == "R4_res_10m_to_20m":
        # Exact 2x2 box-average coarsening (10m -> 20m) then bilinear upsample back to 512x512
        t = torch.from_numpy(out).unsqueeze(0)
        coarse = torch.nn.functional.avg_pool2d(t, kernel_size=2, stride=2)
        up = torch.nn.functional.interpolate(coarse, size=(512, 512), mode="bilinear", align_corners=False)
        return up[0].numpy().astype(np.float32)

    raise ValueError(f"Unknown regime: {regime}")


def compute_auroc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    yt = (np.asarray(y_true) > 0).astype(np.int64)
    ys = np.asarray(y_score, dtype=np.float64)
    n_pos = int(np.sum(yt == 1))
    n_neg = int(np.sum(yt == 0))
    if n_pos == 0 or n_neg == 0:
        return 0.0
    order = np.argsort(ys, kind="mergesort")
    yt_s = yt[order]
    ys_s = ys[order]
    ranks = np.arange(1, len(ys_s) + 1, dtype=np.float64)
    i = 0
    while i < len(ys_s):
        j = i
        while j + 1 < len(ys_s) and ys_s[j + 1] == ys_s[i]:
            j += 1
        if j > i:
            ranks[i : j + 1] = 0.5 * (ranks[i] + ranks[j])
        i = j + 1
    sum_pos_ranks = float(np.sum(ranks[yt_s == 1]))
    return float((sum_pos_ranks - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def compute_average_precision(y_true: np.ndarray, y_score: np.ndarray) -> float:
    yt = (np.asarray(y_true) > 0).astype(np.int64)
    ys = np.asarray(y_score, dtype=np.float64)
    n_pos = int(np.sum(yt == 1))
    if n_pos == 0:
        return 0.0
    order = np.argsort(-ys, kind="mergesort")
    yt_s = yt[order]
    tp_cum = np.cumsum(yt_s)
    prec = tp_cum / np.arange(1, len(yt_s) + 1, dtype=np.float64)
    return float(np.sum(prec[yt_s == 1]) / n_pos)


def compute_binary_f1_iou(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    yt = np.asarray(y_true) > 0
    yp = np.asarray(y_pred) > 0
    tp = int(np.sum(yp & yt))
    fp = int(np.sum(yp & (~yt)))
    fn = int(np.sum((~yp) & yt))
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
    iou = tp / max(tp + fp + fn, 1)
    return {
        "f1": round(f1, 4),
        "iou": round(iou, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "pred_pos_rate": round(float(np.mean(yp)), 6),
    }


def _track1_sample_worker(args: Tuple[str, int]) -> Tuple[np.ndarray, np.ndarray]:
    path, idx = args
    rng = np.random.default_rng(SEED + 50000 + idx)
    patch, lbl = load_sen2fire_patch(path)
    pf = extract_track1_pixel_features(patch)
    fire_yx = np.argwhere(lbl > 0)
    bg_yx = np.argwhere(lbl == 0)
    rows = []
    ys = []
    if len(fire_yx) > 0:
        k_f = min(len(fire_yx), 180)
        sel = fire_yx[rng.choice(len(fire_yx), size=k_f, replace=False)]
        rows.append(pf[:, sel[:, 0], sel[:, 1]].T)
        ys.append(np.ones(k_f, dtype=np.float64))
    # Mix random background + hard negatives (top-SWIR / bright non-fire pixels like clouds/bare soil)
    k_bg_rand = 90
    sel_bg = bg_yx[rng.choice(len(bg_yx), size=min(len(bg_yx), k_bg_rand), replace=False)]
    rows.append(pf[:, sel_bg[:, 0], sel_bg[:, 1]].T)
    ys.append(np.zeros(len(sel_bg), dtype=np.float64))

    if len(bg_yx) > 60:
        # Hard negatives: highest B12_rel (pf[6]) non-fire pixels in this patch
        b12_bg = pf[6, bg_yx[:, 0], bg_yx[:, 1]]
        top_k = min(40, len(bg_yx))
        hard_idx = np.argpartition(b12_bg, -top_k)[-top_k:]
        sel_hard = bg_yx[hard_idx]
        rows.append(pf[:, sel_hard[:, 0], sel_hard[:, 1]].T)
        ys.append(np.zeros(top_k, dtype=np.float64))

    return np.vstack(rows).astype(np.float64), np.concatenate(ys)


def _measure_single_thread_latency(predict_single_fn, sample_patches: List[np.ndarray]) -> Dict[str, float]:
    """Strict 1-thread CPU latency benchmark on identical 50 test patches (512x512)."""
    prev_threads = torch.get_num_threads()
    torch.set_num_threads(1)
    # Warmup 3 patches
    for k in range(3):
        predict_single_fn(sample_patches[k])
    times_ms = []
    for k in range(len(sample_patches)):
        t0 = time.perf_counter()
        predict_single_fn(sample_patches[k])
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    torch.set_num_threads(prev_threads)
    return {
        "single_thread_latency_ms_mean": round(float(np.mean(times_ms)), 2),
        "single_thread_latency_ms_p50": round(float(np.median(times_ms)), 2),
        "single_thread_latency_ms_p95": round(float(np.percentile(times_ms, 95)), 2),
    }


def _evaluate_cnn_batched(
    name: str,
    model: torch.nn.Module,
    cnn_bundle: EdgeCNNBundle,
    regime_patches: List[np.ndarray],
    test_masks: List[np.ndarray],
    regime: str,
    batch_size: int = 16,
) -> Dict[str, object]:
    """Exact batched evaluation for EdgeCNN (bit-identical to single-patch inference, 20x faster on 32 cores)."""
    n = len(regime_patches)
    patch_scores = np.zeros(n, dtype=np.float64)
    patch_trues = np.array([1 if np.any(m > 0) else 0 for m in test_masks], dtype=np.uint8)
    tp_pix = fp_pix = fn_pix = 0
    pred_fire_px_total = 0
    true_fire_px_total = 0
    pix_scores_ap = []
    pix_trues_ap = []

    bmean = cnn_bundle.band_mean[:, None, None]
    bstd = cnn_bundle.band_std[:, None, None]
    pix_th = cnn_bundle.pix_thresh
    patch_th = cnn_bundle.patch_thresh

    model.eval()
    with torch.no_grad():
        for s in range(0, n, batch_size):
            e = min(n, s + batch_size)
            batch_np = np.stack([(regime_patches[i] - bmean) / bstd for i in range(s, e)], axis=0).astype(np.float32)
            probs = torch.sigmoid(model(torch.from_numpy(batch_np)))[:, 0].cpu().numpy().astype(np.float32)
            probs = np.nan_to_num(probs, nan=0.0, posinf=1.0, neginf=0.0)
            for j, idx in enumerate(range(s, e)):
                pr = probs[j]
                y_m = test_masks[idx] > 0
                sm = uniform_filter(pr, size=3, mode="nearest")
                patch_scores[idx] = float(0.55 * np.percentile(sm, 99.85) + 0.45 * np.max(sm))
                pred_m = pr >= pix_th
                tp_pix += int(np.sum(pred_m & y_m))
                fp_pix += int(np.sum(pred_m & (~y_m)))
                fn_pix += int(np.sum((~pred_m) & y_m))
                pred_fire_px_total += int(np.sum(pred_m))
                true_fire_px_total += int(np.sum(y_m))
                pix_scores_ap.append(pr[::4, ::4].ravel())
                pix_trues_ap.append(y_m[::4, ::4].ravel())

    patch_m = compute_binary_f1_iou(patch_trues, patch_scores >= patch_th)
    patch_auroc = compute_auroc(patch_trues, patch_scores)
    patch_ap = compute_average_precision(patch_trues, patch_scores)
    pix_f1 = (2.0 * tp_pix) / max(2 * tp_pix + fp_pix + fn_pix, 1)
    pix_iou = tp_pix / max(tp_pix + fp_pix + fn_pix, 1)
    pix_prec = tp_pix / max(tp_pix + fp_pix, 1)
    pix_rec = tp_pix / max(tp_pix + fn_pix, 1)
    pix_ap = compute_average_precision(np.concatenate(pix_trues_ap), np.concatenate(pix_scores_ap))

    return {
        "contender": name,
        "regime": regime,
        "n_test_patches": n,
        "patch_auroc": round(patch_auroc, 4),
        "patch_ap": round(patch_ap, 4),
        "patch_f1": patch_m["f1"],
        "patch_precision": patch_m["precision"],
        "patch_recall": patch_m["recall"],
        "pixel_ap": round(pix_ap, 4),
        "pixel_f1": round(pix_f1, 4),
        "pixel_iou": round(pix_iou, 4),
        "pixel_precision": round(pix_prec, 4),
        "pixel_recall": round(pix_rec, 4),
        "pred_fire_area_ratio_to_true": round(pred_fire_px_total / max(true_fire_px_total, 1), 4),
        "packets_24b_verified": 0,
    }


def _evaluate_track_loop(
    name: str,
    predict_fn,
    pix_thresh: float,
    patch_thresh: float,
    regime_patches: List[np.ndarray],
    test_masks: List[np.ndarray],
    regime: str,
) -> Dict[str, object]:
    from concurrent.futures import ThreadPoolExecutor

    n = len(regime_patches)
    patch_scores = np.zeros(n, dtype=np.float64)
    patch_trues = np.array([1 if np.any(m > 0) else 0 for m in test_masks], dtype=np.uint8)
    tp_pix = fp_pix = fn_pix = 0
    pred_fire_px_total = 0
    true_fire_px_total = 0
    pix_scores_ap = [None] * n
    pix_trues_ap = [None] * n
    packets_ok = 0

    def _one(i: int):
        y_m = test_masks[i] > 0
        p_score, pix_prob, pkt_ok = predict_fn(regime_patches[i])
        pred_m = pix_prob >= pix_thresh
        tp = int(np.sum(pred_m & y_m))
        fp = int(np.sum(pred_m & (~y_m)))
        fn = int(np.sum((~pred_m) & y_m))
        return (
            i,
            float(p_score),
            1 if pkt_ok else 0,
            tp,
            fp,
            fn,
            int(np.sum(pred_m)),
            int(np.sum(y_m)),
            pix_prob[::4, ::4].ravel(),
            y_m[::4, ::4].ravel(),
        )

    with ThreadPoolExecutor(max_workers=16) as ex:
        for i, ps, ok, tp, fp, fn, pf_n, tf_n, sap, tap in ex.map(_one, range(n)):
            patch_scores[i] = ps
            packets_ok += ok
            tp_pix += tp
            fp_pix += fp
            fn_pix += fn
            pred_fire_px_total += pf_n
            true_fire_px_total += tf_n
            pix_scores_ap[i] = sap
            pix_trues_ap[i] = tap

    patch_m = compute_binary_f1_iou(patch_trues, patch_scores >= patch_thresh)
    patch_auroc = compute_auroc(patch_trues, patch_scores)
    patch_ap = compute_average_precision(patch_trues, patch_scores)
    pix_f1 = (2.0 * tp_pix) / max(2 * tp_pix + fp_pix + fn_pix, 1)
    pix_iou = tp_pix / max(tp_pix + fp_pix + fn_pix, 1)
    pix_prec = tp_pix / max(tp_pix + fp_pix, 1)
    pix_rec = tp_pix / max(tp_pix + fn_pix, 1)
    pix_ap = compute_average_precision(np.concatenate(pix_trues_ap), np.concatenate(pix_scores_ap))

    return {
        "contender": name,
        "regime": regime,
        "n_test_patches": n,
        "patch_auroc": round(patch_auroc, 4),
        "patch_ap": round(patch_ap, 4),
        "patch_f1": patch_m["f1"],
        "patch_precision": patch_m["precision"],
        "patch_recall": patch_m["recall"],
        "pixel_ap": round(pix_ap, 4),
        "pixel_f1": round(pix_f1, 4),
        "pixel_iou": round(pix_iou, 4),
        "pixel_precision": round(pix_prec, 4),
        "pixel_recall": round(pix_rec, 4),
        "pred_fire_area_ratio_to_true": round(pred_fire_px_total / max(true_fire_px_total, 1), 4),
        "packets_24b_verified": packets_ok,
    }


def main() -> None:
    torch.set_num_threads(20)  # Exact physical core count on 2x Xeon E5-2630 v4 (avoids HT thrash)
    data_root = Path("/data/space_edge_physics_lab/data/sen2fire")
    results_dir = Path("/data/space_edge_physics_lab/results")
    results_dir.mkdir(parents=True, exist_ok=True)

    t_all = time.perf_counter()
    scene_root, split_dir = find_sen2fire_paths(data_root)
    train_paths = read_split_list(scene_root, split_dir / "train.txt")
    val_paths = read_split_list(scene_root, split_dir / "val.txt")
    test_paths = read_split_list(scene_root, split_dir / "test.txt")

    print(
        f"[INIT] Official Sen2Fire Splits Loaded: train={len(train_paths)} (scene1+2), "
        f"val={len(val_paths)} (scene3), test={len(test_paths)} (scene4)",
        flush=True,
    )

    from concurrent.futures import ThreadPoolExecutor
    print("[LOAD] Parallel-loading val (scene3) and test (scene4) patches ...", flush=True)
    with ThreadPoolExecutor(max_workers=20) as ex:
        val_loaded = list(ex.map(load_sen2fire_patch, val_paths))
        test_loaded = list(ex.map(load_sen2fire_patch, test_paths))
    val_patches = [a for a, _ in val_loaded]
    val_masks = [b for _, b in val_loaded]
    val_patch_labels = np.array([1 if np.any(m > 0) else 0 for m in val_masks], dtype=np.uint8)
    test_patches = [a for a, _ in test_loaded]
    test_masks = [b for _, b in test_loaded]
    test_patch_labels = np.array([1 if np.any(m > 0) else 0 for m in test_masks], dtype=np.uint8)
    del val_loaded, test_loaded

    print(
        f"[STATS] Val fire patches: {int(val_patch_labels.sum())}/{len(val_patch_labels)} | "
        f"Test fire patches: {int(test_patch_labels.sum())}/{len(test_patch_labels)}",
        flush=True,
    )

    # 1. TRACK 1
    print("\n=== [STAGE 1/4] Fitting Track 1: Joint Readable-Physics ===", flush=True)
    t1_start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=24) as ex:
        pix_samples = list(ex.map(_track1_sample_worker, [(p, i) for i, p in enumerate(train_paths)]))
    X_pix_tr = np.vstack([a for a, _ in pix_samples])
    y_pix_tr = np.concatenate([b for _, b in pix_samples])
    val_pf_list = [extract_track1_pixel_features(vp) for vp in val_patches]

    rng_s = np.random.default_rng(SEED + 101)
    tr_idx_sub = rng_s.choice(len(train_paths), size=min(500, len(train_paths)), replace=False)
    tr_sub_patches, tr_sub_masks = [], []
    for idx in tr_idx_sub:
        x, y = load_sen2fire_patch(train_paths[int(idx)])
        tr_sub_patches.append(x)
        tr_sub_masks.append(y)
    y_patch_tr_sub = np.array([1 if np.any(m > 0) else 0 for m in tr_sub_masks], dtype=np.uint8)

    track1_model: Track1ReadableWildfireModel = fit_track1_model(
        X_pix_tr=X_pix_tr,
        y_pix_tr=y_pix_tr,
        X_pix_val_list=val_pf_list,
        y_pix_val_list=val_masks,
        patch_val_raw=val_patches,
        y_patch_val=val_patch_labels,
        patch_tr_raw_sample=tr_sub_patches,
        y_patch_tr=y_patch_tr_sub,
    )
    del val_pf_list
    t1_fit_s = time.perf_counter() - t1_start
    print(f"[Track 1] Fit complete in {t1_fit_s:.1f}s | {json.dumps(track1_model.to_readable_formula_dict(), indent=2)}", flush=True)

    # 2. TRACK 2
    print("\n=== [STAGE 2/4] Initializing Track 2: Hybrid Fusion ===", flush=True)
    track2_sys = Track2HybridWildfireSystem.from_track1(track1_model)
    sample_t2 = track2_sys.predict_and_packetize(val_patches[0])
    seu_packet_audit = audit_exhaustive_seu_resilience(sample_t2["packet_24b"])
    print(f"[Track 2] Exhaustive SEU Audit: {json.dumps(seu_packet_audit)}", flush=True)

    # 3. TRACK 3
    print("\n=== [STAGE 3/4] Calibrating Track 3: Pure WERR Native (24-Byte Core) ===", flush=True)
    t3_start = time.perf_counter()
    fire_sub = [i for i, m in enumerate(tr_sub_masks) if np.any(m > 0)][:60]
    bg_sub = [i for i, m in enumerate(tr_sub_masks) if not np.any(m > 0)][:60]
    sel_t3 = fire_sub + bg_sub
    track3_model: Track3WerrNativeModel = calibrate_track3_24b_seed(
        train_patches=[tr_sub_patches[i] for i in sel_t3],
        train_masks=[tr_sub_masks[i] for i in sel_t3],
        val_patches=val_patches,
        val_masks=val_masks,
        val_patch_labels=val_patch_labels,
    )
    t3_cal_s = time.perf_counter() - t3_start
    print(f"[Track 3] Calibrated 24B Q16.16 seed (72B TMR) in {t3_cal_s:.1f}s | {track3_model._unpack_seed()}", flush=True)
    del tr_sub_patches, tr_sub_masks

    # 4. BASELINE EDGE CNN
    print("\n=== [STAGE 4/4] Training Baseline: Compact Edge CNN (EdgeFireNet) ===", flush=True)
    cnn_bundle: EdgeCNNBundle = train_edge_cnn_baseline(
        train_paths=train_paths,
        val_patches=val_patches,
        val_masks=val_masks,
        load_fn=load_sen2fire_patch,
        epochs=16,
        steps_per_epoch=40,
        batch_size=16,
        crop_size=256,
        lr=3e-3,
        seed=SEED,
    )
    print(
        f"[EdgeCNN] Trained in {cnn_bundle.train_seconds:.1f}s | "
        f"params={cnn_bundle.mem_stats} | pix_th={cnn_bundle.pix_thresh:.3f}, patch_th={cnn_bundle.patch_thresh:.3f}",
        flush=True,
    )

    cnn_seu_1e4, flips_1e4 = inject_sram_seu_bitflips(cnn_bundle.model_fp32, ber=1e-4, seed=SEED + 701)
    cnn_seu_1e3, flips_1e3 = inject_sram_seu_bitflips(cnn_bundle.model_fp32, ber=1e-3, seed=SEED + 702)
    print(f"[EdgeCNN SEU] SRAM flips: BER=1e-4 ({flips_1e4} bits), BER=1e-3 ({flips_1e3} bits)", flush=True)

    # 5. SINGLE-THREAD FAIR EDGE LATENCY BENCHMARK (50 REAL 512x512 PATCHES)
    print("\n=== [LATENCY] Single-Thread Edge CPU Latency Audit (50 real 512x512 tiles) ===", flush=True)
    lat_patches = test_patches[:50]
    latency_audit = {
        "baseline_edge_cnn_fp32": _measure_single_thread_latency(
            lambda x: cnn_bundle.predict_patch(x, cnn_bundle.model_fp32), lat_patches
        ),
        "baseline_edge_cnn_int8": _measure_single_thread_latency(
            lambda x: cnn_bundle.predict_patch(x, cnn_bundle.model_int8), lat_patches
        ),
        "track1_joint_readable_physics": _measure_single_thread_latency(
            lambda x: track1_model.predict_patch(x), lat_patches
        ),
        "track2_hybrid_fusion": _measure_single_thread_latency(
            lambda x: track2_sys.predict_and_packetize(x), lat_patches
        ),
        "track3_werr_native_24b": _measure_single_thread_latency(
            lambda x: track3_model.infer_maps_and_score(x), lat_patches
        ),
    }
    print(json.dumps(latency_audit, indent=2), flush=True)

    # 6. UNIFIED BLIND EVALUATION ON HELD-OUT TEST SCENE4 (504 PATCHES x 6 REGIMES)
    print("\n=== [EVAL] Running Unified Blind Evaluation on Test Scene4 (504 patches) ===", flush=True)
    regimes = list(REGIME_SEEDS.keys())
    contender_names = [
        "baseline_edge_cnn_fp32",
        "baseline_edge_cnn_int8",
        "track1_joint_readable_physics",
        "track2_hybrid_fusion",
        "track3_werr_native_24b",
    ]
    results_matrix: Dict[str, Dict[str, object]] = {c: {} for c in contender_names}

    t3_pix_th = track3_model._unpack_seed()[4] / 65536.0
    t3_patch_th = track3_model._unpack_seed()[5] / 65536.0

    for regime in regimes:
        print(f"\n--- Regime: {regime} ---", flush=True)
        # Materialize exact perturbed test patches ONCE so all contenders see bit-identical arrays!
        regime_patches = [apply_orbital_regime(test_patches[i], regime, i) for i in range(len(test_patches))]

        res_fp32 = _evaluate_cnn_batched("baseline_edge_cnn_fp32", cnn_bundle.model_fp32, cnn_bundle, regime_patches, test_masks, regime)
        res_int8 = _evaluate_cnn_batched("baseline_edge_cnn_int8", cnn_bundle.model_int8, cnn_bundle, regime_patches, test_masks, regime)
        res_t1 = _evaluate_track_loop(
            "track1_joint_readable_physics",
            lambda x: (*track1_model.predict_patch(x), False),
            track1_model.pix_thresh,
            track1_model.patch_thresh,
            regime_patches,
            test_masks,
            regime,
        )
        res_t2 = _evaluate_track_loop(
            "track2_hybrid_fusion",
            lambda x: (lambda r: (r["patch_prob"], r["pixel_prob"], len(r["packet_24b"]) == 24))(track2_sys.predict_and_packetize(x)),
            track1_model.pix_thresh,
            track1_model.patch_thresh,
            regime_patches,
            test_masks,
            regime,
        )
        res_t3 = _evaluate_track_loop(
            "track3_werr_native_24b",
            lambda x: (lambda r: (r["patch_prob"], r["pixel_prob"], len(r["packet_24b"]) == 24))(track3_model.infer_maps_and_score(x)),
            t3_pix_th,
            t3_patch_th,
            regime_patches,
            test_masks,
            regime,
        )

        for r in (res_fp32, res_int8, res_t1, res_t2, res_t3):
            cname = r["contender"]
            r.update(latency_audit[cname])
            results_matrix[cname][regime] = r
            print(
                f"  {cname:30s} | Patch AUROC={r['patch_auroc']:.4f} F1={r['patch_f1']:.4f} | "
                f"Pix AP={r['pixel_ap']:.4f} F1={r['pixel_f1']:.4f} | "
                f"AreaRatio={r['pred_fire_area_ratio_to_true']:.3f}",
                flush=True,
            )
        del regime_patches

    # Hardware SRAM SEU Fault Injection on R0_clean
    print("\n--- Hardware SRAM SEU Fault Injection Audit (on R0_clean) ---", flush=True)
    seu_cnn_1e4 = _evaluate_cnn_batched("baseline_edge_cnn_seu_1e4", cnn_seu_1e4, cnn_bundle, test_patches, test_masks, "R0_clean")
    seu_cnn_1e3 = _evaluate_cnn_batched("baseline_edge_cnn_seu_1e3", cnn_seu_1e3, cnn_bundle, test_patches, test_masks, "R0_clean")
    print(f"  EdgeCNN SEU BER=1e-4 ({flips_1e4} flips): Patch AUROC={seu_cnn_1e4['patch_auroc']:.4f} Pix F1={seu_cnn_1e4['pixel_f1']:.4f}", flush=True)
    print(f"  EdgeCNN SEU BER=1e-3 ({flips_1e3} flips): Patch AUROC={seu_cnn_1e3['patch_auroc']:.4f} Pix F1={seu_cnn_1e3['pixel_f1']:.4f}", flush=True)

    stability_summary = {}
    for cname in results_matrix:
        r0 = results_matrix[cname]["R0_clean"]
        r1 = results_matrix[cname]["R1_exposure_shift"]
        r4 = results_matrix[cname]["R4_res_10m_to_20m"]
        stability_summary[cname] = {
            "exposure_shift_patch_auroc_retention": round(r1["patch_auroc"] / max(r0["patch_auroc"], 1e-6), 4),
            "exposure_shift_pixel_f1_retention": round(r1["pixel_f1"] / max(r0["pixel_f1"], 1e-6), 4),
            "exposure_shift_area_ratio_r1_over_r0": round(
                r1["pred_fire_area_ratio_to_true"] / max(r0["pred_fire_area_ratio_to_true"], 1e-6), 4
            ),
            "resolution_20m_patch_auroc_retention": round(r4["patch_auroc"] / max(r0["patch_auroc"], 1e-6), 4),
            "resolution_20m_pixel_f1_retention": round(r4["pixel_f1"] / max(r0["pixel_f1"], 1e-6), 4),
            "resolution_20m_area_ratio_r4_over_r0": round(
                r4["pred_fire_area_ratio_to_true"] / max(r0["pred_fire_area_ratio_to_true"], 1e-6), 4
            ),
        }

    # Exact 7.5x exposure invariance drift on real test patch 0
    sample_x0 = test_patches[0]
    x0_7p5 = sample_x0.copy()
    x0_7p5[:12] *= 7.5
    gain_invariance_7p5x_drift = {
        "baseline_edge_cnn_fp32": round(abs(cnn_bundle.predict_patch(x0_7p5)[0] - cnn_bundle.predict_patch(sample_x0)[0]), 8),
        "track1_joint_readable_physics": round(abs(track1_model.predict_patch(x0_7p5)[0] - track1_model.predict_patch(sample_x0)[0]), 8),
        "track2_hybrid_fusion": round(abs(track2_sys.predict_and_packetize(x0_7p5)["patch_prob"] - track2_sys.predict_and_packetize(sample_x0)["patch_prob"]), 8),
        "track3_werr_native_24b": round(abs(track3_model.infer_maps_and_score(x0_7p5)["patch_prob"] - track3_model.infer_maps_and_score(sample_x0)["patch_prob"]), 8),
    }

    payload = {
        "benchmark": "Sen2Fire Three-Track Space-Edge Orbital Stress Suite (Sprint 1)",
        "dataset": {
            "name": "Sen2Fire (Xu et al., IEEE JSTARS 2024)",
            "zenodo_record": "10881058",
            "license": "CC BY 4.0",
            "official_split": {
                "train_scenes": "scene1 + scene2",
                "train_patches": len(train_paths),
                "val_scenes": "scene3",
                "val_patches": len(val_paths),
                "val_fire_patches": int(val_patch_labels.sum()),
                "test_scenes": "scene4",
                "test_patches": len(test_paths),
                "test_fire_patches": int(test_patch_labels.sum()),
            },
            "raw_tile_bytes_fp32": int(13 * 512 * 512 * 4),
            "downlink_compression_ratio_24b_packet": round((13 * 512 * 512 * 4) / 24.0, 1),
        },
        "storage_footprint_bytes": {
            "baseline_edge_cnn_fp32": cnn_bundle.mem_stats["fp32_sram_bytes"],
            "baseline_edge_cnn_int8": cnn_bundle.mem_stats["int8_sram_bytes"],
            "baseline_edge_cnn_params": cnn_bundle.mem_stats["num_parameters"],
            "track1_operator_weights": track1_model.operator_weight_bytes,
            "track1_linear_readout_fp32": track1_model.linear_readout_bytes_fp32,
            "track2_operator_weights": 0,
            "track2_tmr_lock_bytes": 72,
            "track2_linear_readout_fp32": track1_model.linear_readout_bytes_fp32,
            "track3_werr_native_core_bytes": track3_model.core_storage_bytes,
            "track3_werr_native_tmr_bytes": track3_model.tmr_storage_bytes,
        },
        "single_thread_edge_latency": latency_audit,
        "track1_readable_formula": track1_model.to_readable_formula_dict(),
        "track3_24byte_seed_q16": {
            "cx_base_q16": track3_model._unpack_seed()[0],
            "cy_base_q16": track3_model._unpack_seed()[1],
            "g_exc_gain_q16": track3_model._unpack_seed()[2],
            "g_inh_gain_q16": track3_model._unpack_seed()[3],
            "pix_thresh_q16": track3_model._unpack_seed()[4],
            "patch_thresh_q16": track3_model._unpack_seed()[5],
        },
        "hardware_seu_audit": {
            "orbital_24b_crc16_and_72b_tmr": seu_packet_audit,
            "edge_cnn_sram_ber_1e4_flips": flips_1e4,
            "edge_cnn_sram_ber_1e4_result": seu_cnn_1e4,
            "edge_cnn_sram_ber_1e3_flips": flips_1e3,
            "edge_cnn_sram_ber_1e3_result": seu_cnn_1e3,
        },
        "gain_invariance_7p5x_abs_drift": gain_invariance_7p5x_drift,
        "stability_summary": stability_summary,
        "results_matrix": results_matrix,
        "timings_seconds": {
            "track1_fit_s": round(t1_fit_s, 2),
            "track3_calibrate_s": round(t3_cal_s, 2),
            "edge_cnn_train_s": round(cnn_bundle.train_seconds, 2),
            "total_wall_s": round(time.perf_counter() - t_all, 2),
        },
    }

    out_json = results_dir / "sen2fire_3track_results.json"
    encoded = json.dumps(payload, indent=2)
    out_json.write_text(encoded, encoding="utf-8")
    sha = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    (results_dir / "sen2fire_3track_results.sha256").write_text(f"{sha}  sen2fire_3track_results.json\n", encoding="utf-8")
    print(f"\n[SEALED] Wrote {out_json} (sha256={sha}) in {time.perf_counter()-t_all:.1f}s", flush=True)


if __name__ == "__main__":
    main()
