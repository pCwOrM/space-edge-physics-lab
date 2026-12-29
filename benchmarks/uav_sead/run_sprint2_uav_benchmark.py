#!/usr/bin/env python3
"""Unified Sprint 2 Benchmark: Real UAV Flight Anomaly & Nano-Quadrotor EKF Reflex Suite.

Runs ALL FOUR contenders apples-to-apples across TWO real 2026 UAV flight benchmarks:
  - Sprint 2A: `UAV-SEAD` (arXiv:2602.13900, CC BY 4.0) - 1,255 real PX4 UAV flights across
    140 distinct flight dates (strictly date-grouped zero-leakage train/val/test split;
    20 100%-coverage continuous sensor/kinematic/actuator/EKF channels; W=32 causal windows).
  - Sprint 2B: `NanoBench` (arXiv:2603.09908, BSD-3-Clause) - 107 real 27g Crazyflie 2.1
    nano-quadrotor flights (435,394 100 Hz rows; strictly flight-grouped split; 27 onboard
    sensors ONLY, predicting real Vicon-verified onboard EKF divergence > 0.20 m; W=64).

Contenders:
  0. Baseline: Compact Edge 1D-CNN / Dilated TCN (`EdgeFlightTCN`, FP32, INT8-sim, SRAM SEU)
  1. Track 1: Joint 1D Readable Flight Physics (`0 B` ops + Patch P6 + Lag-1 + linear head)
  2. Track 2: Hybrid Fusion (Track 1 + `[WerrSoma]` 50% sensor-loss healing + `72 B` TMR
              + `[NASA Space Apps 2026: OrbitalSAR Reflex]` `24 B CRC-16` alert frame)
  3. Track 3: Pure WERR Native (100% independent `[WerrSoma]` `24 B` O(1) Q16.16 dM + Z/9Z
              + GABA E/I homeostasis + `72 B` TMR + `24 B CRC-16`; zero Track 1 code)
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch

THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks.uav_sead.baseline_edge_tcn import (
    EdgeTCNBundle,
    inject_tcn_sram_seu,
    train_edge_tcn_baseline,
)
from track1_joint_readable_physics.readable_uav_operators import (
    Track1ReadableUAVModel,
    extract_track1_uav_features,
    fit_track1_uav_model,
)
from track2_hybrid_fusion.hybrid_uav_core import Track2HybridUAVSystem
from track2_hybrid_fusion.orbital_packet_24b import audit_exhaustive_seu_resilience
from track3_werr_native.uav_werr_native import (
    Track3WerrNativeUAVModel,
    calibrate_track3_uav_24b_seed,
)

SEED = 20261229

REGIME_SEEDS: Dict[str, int] = {
    "R0_clean": 0,
    "R1_sensor_scale_drift": 1101,
    "R2_vibration_emi_spikes": 2202,
    "R3a_channel_loss_50_aux": 3303,
    "R3b_channel_loss_50_any": 4404,
    "R4_rate_halving_2x": 5505,
}

UAV_SEAD_20_COLS = [
    "sensor_combined.gyro_rad[0]", "sensor_combined.gyro_rad[1]", "sensor_combined.gyro_rad[2]",
    "sensor_combined.accelerometer_m_s2[0]", "sensor_combined.accelerometer_m_s2[1]", "sensor_combined.accelerometer_m_s2[2]",
    "vehicle_local_position.vx", "vehicle_local_position.vy", "vehicle_local_position.vz",
    "vehicle_local_position.ax", "vehicle_local_position.ay", "vehicle_local_position.az",
    "actuator_controls_0.control[0]", "actuator_controls_0.control[1]", "actuator_controls_0.control[2]", "actuator_controls_0.control[3]",
    "estimator_status.vel_test_ratio", "estimator_status.pos_test_ratio", "estimator_status.hgt_test_ratio", "estimator_status.mag_test_ratio",
]
UAV_SEAD_GROUPS: Dict[str, List[int]] = {
    "gyro": [0, 1, 2],
    "accel": [3, 4, 5],
    "vel": [6, 7, 8],
    "est_acc": [9, 10, 11],
    "ctrl": [12, 13, 14, 15],
    "innov": [16, 17, 18, 19],
}

NANOBENCH_27_COLS = [
    "imu_gyro_x", "imu_gyro_y", "imu_gyro_z",
    "imu_acc_x", "imu_acc_y", "imu_acc_z",
    "est_stateEstimate_vx", "est_stateEstimate_vy", "est_stateEstimate_vz",
    "est_stateEstimate_ax", "est_stateEstimate_ay", "est_stateEstimate_az",
    "pid_controller_roll", "pid_controller_pitch", "pid_controller_yaw", "pid_controller_cmd_thrust",
    "motor_motor_m1", "motor_motor_m2", "motor_motor_m3", "motor_motor_m4",
    "est_stateEstimate_x", "est_stateEstimate_y", "est_stateEstimate_z",
    "att_stateEstimate_roll", "att_stateEstimate_pitch", "att_stateEstimate_yaw",
    "pwr_pm_vbat",
]
# Note: On NanoBench there are no explicit PX4 EKF innovation ratio cols; motor PWMs + attitude + vbat
# act as the onboard actuator/estimator monitoring channels while Vicon stays strictly ground truth!
NANOBENCH_GROUPS: Dict[str, List[int]] = {
    "gyro": [0, 1, 2],
    "accel": [3, 4, 5],
    "vel": [6, 7, 8],
    "est_acc": [9, 10, 11],
    "ctrl": [12, 13, 14, 15, 16, 17, 18, 19],
    "innov": [20, 21, 22, 23, 24, 25, 26],
}


# =============================================================================
# Exact Ranking & Classification Metrics (Pure NumPy)
# =============================================================================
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
    return float((np.sum(ranks[yt_s == 1]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def compute_ap(y_true: np.ndarray, y_score: np.ndarray) -> float:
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


def compute_f1_prec_rec(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    yt = np.asarray(y_true) > 0
    yp = np.asarray(y_pred) > 0
    tp = int(np.sum(yp & yt))
    fp = int(np.sum(yp & (~yt)))
    fn = int(np.sum((~yp) & yt))
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
    return {"f1": round(f1, 4), "precision": round(prec, 4), "recall": round(rec, 4)}


# =============================================================================
# Data Loaders (Zero Flight / Date Leakage!)
# =============================================================================
def _load_one_uav_sead_flight(args: Tuple[str, Path, list, int, int]) -> Tuple[str, str, np.ndarray, np.ndarray]:
    fk, csv_path, intervals, win_len, stride = args
    dkey = fk.split("/")[0] if "/" in fk else "0000_nodate"
    with csv_path.open("r", encoding="utf-8", errors="replace") as f:
        r = csv.reader(f)
        hdr = next(r)
        idx_map = {c: i for i, c in enumerate(hdr)}
        ts_i = idx_map["timestamp"]
        col_i = [idx_map[c] for c in UAV_SEAD_20_COLS]
        rows = []
        ts_list = []
        for row in r:
            if not row or len(row) <= max(col_i):
                continue
            try:
                t_val = float(row[ts_i])
                vals = [float(row[j]) if row[j] != "" else np.nan for j in col_i]
                ts_list.append(t_val)
                rows.append(vals)
            except ValueError:
                continue

    if len(rows) < win_len:
        return fk, dkey, np.zeros((0, 20, win_len), dtype=np.float32), np.zeros((0,), dtype=np.uint8)

    arr = np.array(rows, dtype=np.float32)  # (T, 20)
    # Forward-fill NaNs cleanly (standard real-time ZOH sensor hold on flight controller!)
    for c in range(arr.shape[1]):
        col = arr[:, c]
        nans = ~np.isfinite(col)
        if np.all(nans):
            col[:] = 0.0
        elif np.any(nans):
            good = np.where(~nans)[0]
            col[: good[0]] = col[good[0]]
            for k in range(good[0] + 1, len(col)):
                if not np.isfinite(col[k]):
                    col[k] = col[k - 1]
    arr = np.clip(arr, -1e4, 1e4)

    ts_arr = np.array(ts_list, dtype=np.float64)
    row_anom = np.zeros(len(ts_arr), dtype=bool)
    for lo, hi in intervals:
        row_anom |= (ts_arr >= lo) & (ts_arr <= hi)

    wins = []
    lbls = []
    # Cap windows per flight at 40 to prevent 1 huge flight dominating the benchmark
    starts = list(range(0, len(arr) - win_len + 1, stride))
    if len(starts) > 40:
        # Preserve anomalous windows + evenly spaced normal windows
        anom_s = [s for s in starts if np.sum(row_anom[s : s + win_len]) >= 3]
        norm_s = [s for s in starts if not np.any(row_anom[s : s + win_len])]
        sel_a = anom_s[:20] if len(anom_s) <= 20 else [anom_s[int(i)] for i in np.linspace(0, len(anom_s) - 1, 20)]
        sel_n = norm_s[:20] if len(norm_s) <= 20 else [norm_s[int(i)] for i in np.linspace(0, len(norm_s) - 1, 20)]
        starts = sorted(set(sel_a + sel_n))

    for s in starts:
        seg_a = row_anom[s : s + win_len]
        # Skip ambiguous boundary windows with 1-2 rows; keep crisp >=3 anomaly rows vs 0 anomaly rows
        n_a = int(np.sum(seg_a))
        if n_a == 0:
            wins.append(arr[s : s + win_len].T)
            lbls.append(0)
        elif n_a >= 3:
            wins.append(arr[s : s + win_len].T)
            lbls.append(1)

    if not wins:
        return fk, dkey, np.zeros((0, 20, win_len), dtype=np.float32), np.zeros((0,), dtype=np.uint8)
    return fk, dkey, np.stack(wins, axis=0).astype(np.float32), np.array(lbls, dtype=np.uint8)


def load_uav_sead_dataset(win_len: int = 32, stride: int = 16) -> Dict[str, object]:
    """Load all 1,255 categorized UAV-SEAD flights into strictly date-grouped train/val/test splits."""
    uav_dir = Path("/data/space_edge_physics_lab/data/uav/uav_sead/csv_files_annotated")
    mapping = json.loads(Path("/data/space_edge_physics_lab/data/uav/uav_sead_mapping.json").read_text())

    tasks = []
    for fk, entry in sorted(mapping.items()):
        anns = entry.get("annotations", [])
        classes = {a.get("class", "UNKNOWN") for a in anns}
        if classes == {"Uncategorized"} or not classes:
            continue
        p = uav_dir / f"{fk}.csv"
        if not p.exists():
            continue
        intervals = []
        for a in anns:
            if a.get("class") not in ("Normal", "Uncategorized"):
                for rng_item in a.get("ranges", []):
                    for lo, hi in rng_item[1]:
                        intervals.append((float(lo), float(hi)))
        tasks.append((fk, p, intervals, win_len, stride))

    print(f"[UAV-SEAD] Parsing {len(tasks)} real PX4 flight CSVs across 20 workers ...", flush=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=20) as ex:
        parsed = list(ex.map(_load_one_uav_sead_flight, tasks))

    # Group strictly by flight date (zero same-day flight leakage!)
    by_date: Dict[str, List[Tuple[str, np.ndarray, np.ndarray]]] = {}
    for fk, dkey, W_arr, y_arr in parsed:
        if len(y_arr) > 0:
            by_date.setdefault(dkey, []).append((fk, W_arr, y_arr))

    # Stratified date assignment (sort dates by anomaly count, assign round-robin 3:1:1 to train/val/test)
    date_order = sorted(
        by_date.keys(),
        key=lambda dk: (sum(int(y.sum()) for _, _, y in by_date[dk]), len(by_date[dk]), dk),
        reverse=True,
    )
    split_dates: Dict[str, List[str]] = {"train": [], "val": [], "test": []}
    # Pattern of 5: 0,1,2 -> train (60%), 3 -> val (20%), 4 -> test (20%)
    for i, dk in enumerate(date_order):
        m = i % 5
        if m in (0, 1, 2):
            split_dates["train"].append(dk)
        elif m == 3:
            split_dates["val"].append(dk)
        else:
            split_dates["test"].append(dk)

    out = {"splits": {}, "meta": {"n_flights_loaded": sum(len(v) for v in by_date.values()), "n_dates": len(by_date), "load_s": round(time.perf_counter() - t0, 2)}}
    for sp in ("train", "val", "test"):
        Xs, ys, f_cnt = [], [], 0
        for dk in split_dates[sp]:
            for _, wa, ya in by_date[dk]:
                Xs.append(wa)
                ys.append(ya)
                f_cnt += 1
        X_sp = np.concatenate(Xs, axis=0)
        y_sp = np.concatenate(ys, axis=0)
        out["splits"][sp] = (X_sp, y_sp)
        out["meta"][f"{sp}_dates"] = len(split_dates[sp])
        out["meta"][f"{sp}_flights"] = f_cnt
        out["meta"][f"{sp}_windows"] = int(len(y_sp))
        out["meta"][f"{sp}_anom_windows"] = int(y_sp.sum())
    print(f"[UAV-SEAD] Ready: {json.dumps(out['meta'])}", flush=True)
    return out


def load_nanobench_dataset(win_len: int = 64, stride: int = 32, ekf_thresh_m: float = 0.20) -> Dict[str, object]:
    """Load all 107 real Crazyflie 2.1 NanoBench flights into strictly flight-grouped splits.

    Input: 27 onboard sensors ONLY (ZERO Vicon inputs).
    Ground-truth label: genuine Vicon-verified onboard EKF 3D divergence > 0.20 m.
    """
    nb_ds = Path("/data/space_edge_physics_lab/data/uav/nanobench/datasets/dataset")
    csvs = sorted(nb_ds.glob("*.csv"))
    t0 = time.perf_counter()
    flights_data = []

    for f in csvs:
        hdr = f.open("r", encoding="utf-8").readline().strip().split(",")
        idx = {c: i for i, c in enumerate(hdr)}
        gt_cols = ["px", "py", "pz", "est_stateEstimate_x", "est_stateEstimate_y", "est_stateEstimate_z"]
        use_cols = [idx[c] for c in NANOBENCH_27_COLS] + [idx[c] for c in gt_cols]
        arr = np.loadtxt(f, delimiter=",", skiprows=1, usecols=use_cols, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[0] < win_len:
            continue
        X_raw = np.nan_to_num(arr[:, :27], nan=0.0, posinf=0.0, neginf=0.0)
        gt = arr[:, 27:]
        pe = np.sqrt(np.sum((gt[:, :3] - gt[:, 3:]) ** 2, axis=1))
        row_div = pe > ekf_thresh_m

        wins, lbls = [], []
        starts = list(range(0, len(X_raw) - win_len + 1, stride))
        if len(starts) > 80:
            div_s = [s for s in starts if np.mean(row_div[s : s + win_len]) >= 0.25]
            nom_s = [s for s in starts if np.mean(row_div[s : s + win_len]) == 0.0]
            sel_d = div_s[:40] if len(div_s) <= 40 else [div_s[int(i)] for i in np.linspace(0, len(div_s) - 1, 40)]
            sel_n = nom_s[:40] if len(nom_s) <= 40 else [nom_s[int(i)] for i in np.linspace(0, len(nom_s) - 1, 40)]
            starts = sorted(set(sel_d + sel_n))

        for s in starts:
            frac = float(np.mean(row_div[s : s + win_len]))
            if frac == 0.0:
                wins.append(X_raw[s : s + win_len].T)
                lbls.append(0)
            elif frac >= 0.25:
                wins.append(X_raw[s : s + win_len].T)
                lbls.append(1)
        if wins:
            flights_data.append((f.name, np.stack(wins, axis=0).astype(np.float32), np.array(lbls, dtype=np.uint8)))

    # Strictly flight-grouped stratified assignment (sort by anomaly count, 3:1:1 round-robin)
    flights_data.sort(key=lambda t: (int(t[2].sum()), len(t[2]), t[0]), reverse=True)
    split_flights: Dict[str, list] = {"train": [], "val": [], "test": []}
    for i, item in enumerate(flights_data):
        m = i % 5
        if m in (0, 1, 2):
            split_flights["train"].append(item)
        elif m == 3:
            split_flights["val"].append(item)
        else:
            split_flights["test"].append(item)

    out = {"splits": {}, "meta": {"n_flights_loaded": len(flights_data), "ekf_divergence_thresh_m": ekf_thresh_m, "load_s": round(time.perf_counter() - t0, 2)}}
    for sp in ("train", "val", "test"):
        X_sp = np.concatenate([t[1] for t in split_flights[sp]], axis=0)
        y_sp = np.concatenate([t[2] for t in split_flights[sp]], axis=0)
        out["splits"][sp] = (X_sp, y_sp)
        out["meta"][f"{sp}_flights"] = len(split_flights[sp])
        out["meta"][f"{sp}_windows"] = int(len(y_sp))
        out["meta"][f"{sp}_anom_windows"] = int(y_sp.sum())
    print(f"[NanoBench] Ready: {json.dumps(out['meta'])}", flush=True)
    return out


# =============================================================================
# Deterministic 6 UAV Edge / Space-Edge Stress Regimes (Bit-Identical Across All 4 Contenders!)
# =============================================================================
def apply_uav_regime(
    X_test: np.ndarray,
    regime: str,
    group_slices: Dict[str, List[int]],
    seed_offset: int = 0,
) -> np.ndarray:
    if regime == "R0_clean":
        return X_test

    N, C, W = X_test.shape
    out = X_test.copy()
    rng = np.random.default_rng(SEED + seed_offset + REGIME_SEEDS[regime])

    if regime == "R1_sensor_scale_drift":
        gains = (10.0 ** rng.uniform(np.log10(0.2), np.log10(5.0), size=(N, 1, 1))).astype(np.float32)
        return out * gains

    if regime == "R2_vibration_emi_spikes":
        for i in range(N):
            rms = np.sqrt(np.mean(out[i] * out[i], axis=-1, keepdims=True)) + 1e-4
            out[i] += rng.normal(0.0, 0.05 * rms, size=(C, W)).astype(np.float32)
            # 1.5% single-sample impulsive EMI glitches (+/- 6 sigma)
            hits = rng.random((C, W)) < 0.015
            signs = rng.choice([-1.0, 1.0], size=(C, W)).astype(np.float32)
            out[i] = np.where(hits, out[i] + signs * 6.0 * rms, out[i])
        return out

    if regime == "R3a_channel_loss_50_aux":
        # Drop 50% of channels per window while preserving at least 1 survivor in each physical group
        n_drop = C // 2
        for i in range(N):
            protected = set()
            for idxs in group_slices.values():
                if idxs:
                    protected.add(int(rng.choice(idxs)))
            candidates = [c for c in range(C) if c not in protected]
            drop = rng.choice(candidates, size=min(n_drop, len(candidates)), replace=False)
            out[i, drop, :] = 0.0
        return out

    if regime == "R3b_channel_loss_50_any":
        # Unconstrained random 50% channel loss across entire sensor bus!
        n_drop = C // 2
        for i in range(N):
            drop = rng.choice(np.arange(C), size=n_drop, replace=False)
            out[i, drop, :] = 0.0
        return out

    if regime == "R4_rate_halving_2x":
        # 2x sampling-rate coarsening (decimate by 2, linearly interpolate back to W)
        x_dec = out[:, :, ::2]  # (N, C, W//2)
        t_old = np.linspace(0.0, 1.0, x_dec.shape[2], dtype=np.float32)
        t_new = np.linspace(0.0, 1.0, W, dtype=np.float32)
        out_interp = np.empty_like(out)
        # Vectorized linear interpolation along time axis
        idx_hi = np.searchsorted(t_old, t_new, side="right")
        idx_hi = np.clip(idx_hi, 1, len(t_old) - 1)
        idx_lo = idx_hi - 1
        w_hi = ((t_new - t_old[idx_lo]) / (t_old[idx_hi] - t_old[idx_lo])).astype(np.float32)
        w_lo = 1.0 - w_hi
        out_interp = x_dec[:, :, idx_lo] * w_lo[None, None, :] + x_dec[:, :, idx_hi] * w_hi[None, None, :]
        return out_interp

    raise ValueError(f"Unknown regime: {regime}")


def _measure_single_thread_us(fn, sample_wins: np.ndarray) -> Dict[str, float]:
    prev = torch.get_num_threads()
    torch.set_num_threads(1)
    for k in range(min(10, len(sample_wins))):
        fn(sample_wins[k])
    times_us = []
    for k in range(len(sample_wins)):
        t0 = time.perf_counter()
        fn(sample_wins[k])
        times_us.append((time.perf_counter() - t0) * 1e6)
    torch.set_num_threads(prev)
    p50 = float(np.median(times_us))
    return {
        "latency_us_mean": round(float(np.mean(times_us)), 1),
        "latency_us_p50": round(p50, 1),
        "latency_us_p95": round(float(np.percentile(times_us, 95)), 1),
        "max_realtime_hz_1thread": round(1e6 / max(p50, 1.0), 1),
    }


def run_benchmark_suite(
    suite_name: str,
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    X_te: np.ndarray,
    y_te: np.ndarray,
    group_slices: Dict[str, List[int]],
    seed_offset: int,
) -> Dict[str, object]:
    print(f"\n============================================================", flush=True)
    print(f"RUNNING SUITE: {suite_name} | tr={X_tr.shape} val={X_val.shape} te={X_te.shape}", flush=True)
    print(f"============================================================", flush=True)

    # 1. Fit Track 1
    t1_t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=16) as ex:
        F_tr = np.vstack(list(ex.map(lambda w: extract_track1_uav_features(w, group_slices), X_tr)))
        F_val = np.vstack(list(ex.map(lambda w: extract_track1_uav_features(w, group_slices), X_val)))
    t1_model: Track1ReadableUAVModel = fit_track1_uav_model(F_tr, y_tr, F_val, y_val, group_slices)
    t1_fit_s = time.perf_counter() - t1_t0
    print(f"[{suite_name} | Track 1] Fit in {t1_fit_s:.1f}s | readout={t1_model.linear_readout_bytes_fp32} B | th={t1_model.thresh:.3f}", flush=True)

    # 2. Build Track 2 Hybrid (with val-calibrated TMR threshold)
    t2_sys = Track2HybridUAVSystem.from_track1(t1_model, val_wins=X_val, y_val=y_val)
    t2_th = t2_sys._read_tmr_thresh()
    s2 = t2_sys.predict_and_packetize(X_val[0])
    seu_audit = audit_exhaustive_seu_resilience(s2["packet_24b"])
    print(f"[{suite_name} | Track 2] Val-calibrated TMR th={t2_th:.3f} | SEU={seu_audit['tmr_single_bit_seu_recovered']}/576 TMR, {seu_audit['crc16_single_bit_seu_caught']}/192 CRC", flush=True)

    # 3. Calibrate Track 3 Pure WERR Native (24B / 72B TMR)
    t3_t0 = time.perf_counter()
    t3_model: Track3WerrNativeUAVModel = calibrate_track3_uav_24b_seed(X_tr, y_tr, X_val, y_val, group_slices)
    t3_cal_s = time.perf_counter() - t3_t0
    print(f"[{suite_name} | Track 3] Calibrated 24B Q16.16 seed (72B TMR) in {t3_cal_s:.1f}s | {t3_model._unpack_seed()}", flush=True)

    # 4. Train Edge 1D-TCN Baseline
    tcn_bundle: EdgeTCNBundle = train_edge_tcn_baseline(
        X_tr, y_tr, X_val, y_val, epochs=22, batch_size=128, lr=2.5e-3, seed=SEED + seed_offset
    )
    print(f"[{suite_name} | EdgeTCN] Trained in {tcn_bundle.train_seconds:.1f}s | {tcn_bundle.mem_stats} | th={tcn_bundle.thresh:.3f}", flush=True)

    tcn_seu_1e4, flips_1e4 = inject_tcn_sram_seu(tcn_bundle.model_fp32, ber=1e-4, seed=SEED + seed_offset + 701)
    tcn_seu_1e3, flips_1e3 = inject_tcn_sram_seu(tcn_bundle.model_fp32, ber=1e-3, seed=SEED + seed_offset + 702)

    # 5. Fair 1-thread microsecond latency benchmark on 200 real test windows
    lat_sample = X_te[: min(200, len(X_te))]
    latency_audit = {
        "baseline_edge_tcn_fp32": _measure_single_thread_us(lambda w: tcn_bundle.predict_single(w, tcn_bundle.model_fp32), lat_sample),
        "baseline_edge_tcn_int8": _measure_single_thread_us(lambda w: tcn_bundle.predict_single(w, tcn_bundle.model_int8), lat_sample),
        "track1_joint_readable_physics": _measure_single_thread_us(lambda w: t1_model.predict_window(w), lat_sample),
        "track2_hybrid_fusion": _measure_single_thread_us(lambda w: t2_sys.predict_and_packetize(w), lat_sample),
        "track3_werr_native_24b": _measure_single_thread_us(lambda w: t3_model.predict_and_packetize(w), lat_sample),
    }

    # 6. Unified Blind Evaluation across all 6 stress regimes
    contenders = [
        "baseline_edge_tcn_fp32",
        "baseline_edge_tcn_int8",
        "track1_joint_readable_physics",
        "track2_hybrid_fusion",
        "track3_werr_native_24b",
    ]
    results_matrix: Dict[str, Dict[str, object]] = {c: {} for c in contenders}
    t3_th = t3_model._unpack_seed()[5] / 65536.0

    def _score_metrics(cname: str, regime: str, scores: np.ndarray, th: float, pkts: int) -> Dict[str, object]:
        m = compute_f1_prec_rec(y_te, scores >= th)
        res = {
            "contender": cname,
            "regime": regime,
            "n_test_windows": int(len(y_te)),
            "n_anom_windows": int(y_te.sum()),
            "auroc": round(compute_auroc(y_te, scores), 4),
            "ap": round(compute_ap(y_te, scores), 4),
            "f1": m["f1"],
            "precision": m["precision"],
            "recall": m["recall"],
            "packets_24b_verified": pkts,
        }
        res.update(latency_audit[cname])
        return res

    for regime in REGIME_SEEDS:
        X_reg = apply_uav_regime(X_te, regime, group_slices, seed_offset=seed_offset)
        s_fp32 = tcn_bundle.predict_batch(X_reg, tcn_bundle.model_fp32)
        s_int8 = tcn_bundle.predict_batch(X_reg, tcn_bundle.model_int8)
        with ThreadPoolExecutor(max_workers=16) as ex:
            s_t1 = np.array(list(ex.map(t1_model.predict_window, X_reg)), dtype=np.float64)
            r_t2 = list(ex.map(t2_sys.predict_and_packetize, X_reg))
            r_t3 = list(ex.map(t3_model.predict_and_packetize, X_reg))
        s_t2 = np.array([r["prob"] for r in r_t2], dtype=np.float64)
        p_t2 = sum(1 for r in r_t2 if len(r["packet_24b"]) == 24)
        s_t3 = np.array([r["prob"] for r in r_t3], dtype=np.float64)
        p_t3 = sum(1 for r in r_t3 if len(r["packet_24b"]) == 24)

        rows = [
            _score_metrics("baseline_edge_tcn_fp32", regime, s_fp32, tcn_bundle.thresh, 0),
            _score_metrics("baseline_edge_tcn_int8", regime, s_int8, tcn_bundle.thresh, 0),
            _score_metrics("track1_joint_readable_physics", regime, s_t1, t1_model.thresh, 0),
            _score_metrics("track2_hybrid_fusion", regime, s_t2, t2_th, p_t2),
            _score_metrics("track3_werr_native_24b", regime, s_t3, t3_th, p_t3),
        ]
        print(f"  --- {suite_name} | {regime} ---", flush=True)
        for r in rows:
            results_matrix[r["contender"]][regime] = r
            print(
                f"    {r['contender']:30s} | AUROC={r['auroc']:.4f} AP={r['ap']:.4f} F1={r['f1']:.4f} "
                f"(P={r['precision']:.3f} R={r['recall']:.3f}) | {r['latency_us_p50']:.0f} us ({r['max_realtime_hz_1thread']:.0f} Hz)",
                flush=True,
            )

    # Hardware SRAM SEU Audit on R0_clean
    s_seu4 = tcn_bundle.predict_batch(X_te, tcn_seu_1e4)
    s_seu3 = tcn_bundle.predict_batch(X_te, tcn_seu_1e3)
    m4 = compute_f1_prec_rec(y_te, s_seu4 >= tcn_bundle.thresh)
    m3 = compute_f1_prec_rec(y_te, s_seu3 >= tcn_bundle.thresh)
    seu_res4 = {"auroc": round(compute_auroc(y_te, s_seu4), 4), "ap": round(compute_ap(y_te, s_seu4), 4), **m4}
    seu_res3 = {"auroc": round(compute_auroc(y_te, s_seu3), 4), "ap": round(compute_ap(y_te, s_seu3), 4), **m3}
    print(f"  [SEU {suite_name}] TCN BER=1e-4 ({flips_1e4} flips): {seu_res4} | BER=1e-3 ({flips_1e3} flips): {seu_res3}", flush=True)

    # Exact 7.5x scale-drift invariance check on test window 0
    w0 = X_te[0]
    w0_7p5 = w0 * 7.5
    drift_7p5 = {
        "baseline_edge_tcn_fp32": round(abs(tcn_bundle.predict_single(w0_7p5) - tcn_bundle.predict_single(w0)), 8),
        "track1_joint_readable_physics": round(abs(t1_model.predict_window(w0_7p5) - t1_model.predict_window(w0)), 8),
        "track2_hybrid_fusion": round(abs(t2_sys.predict_and_packetize(w0_7p5)["prob"] - t2_sys.predict_and_packetize(w0)["prob"]), 8),
        "track3_werr_native_24b": round(abs(t3_model.predict_and_packetize(w0_7p5)["prob"] - t3_model.predict_and_packetize(w0)["prob"]), 8),
    }

    raw_win_bytes = int(X_te.shape[1] * X_te.shape[2] * 4)
    return {
        "suite": suite_name,
        "window_shape": [int(X_te.shape[1]), int(X_te.shape[2])],
        "raw_window_bytes_fp32": raw_win_bytes,
        "downlink_compression_ratio_24b": round(raw_win_bytes / 24.0, 1),
        "storage_footprint_bytes": {
            "baseline_edge_tcn_fp32": tcn_bundle.mem_stats["fp32_sram_bytes"],
            "baseline_edge_tcn_int8": tcn_bundle.mem_stats["int8_sram_bytes"],
            "baseline_edge_tcn_params": tcn_bundle.mem_stats["num_parameters"],
            "track1_operator_weights": 0,
            "track1_linear_readout_fp32": t1_model.linear_readout_bytes_fp32,
            "track2_operator_weights": 0,
            "track2_tmr_lock_bytes": 72,
            "track2_linear_readout_fp32": t1_model.linear_readout_bytes_fp32,
            "track3_werr_native_core_bytes": t3_model.core_storage_bytes,
            "track3_werr_native_tmr_bytes": t3_model.tmr_storage_bytes,
        },
        "single_thread_latency": latency_audit,
        "track3_24byte_seed_q16": list(t3_model._unpack_seed()),
        "hardware_seu_audit": {
            "orbital_24b_crc16_and_72b_tmr": seu_audit,
            "edge_tcn_sram_ber_1e4_flips": flips_1e4,
            "edge_tcn_sram_ber_1e4_result": seu_res4,
            "edge_tcn_sram_ber_1e3_flips": flips_1e3,
            "edge_tcn_sram_ber_1e3_result": seu_res3,
        },
        "scale_drift_7p5x_abs_drift": drift_7p5,
        "results_matrix": results_matrix,
        "timings_seconds": {
            "track1_fit_s": round(t1_fit_s, 2),
            "track3_cal_s": round(t3_cal_s, 2),
            "edge_tcn_train_s": round(tcn_bundle.train_seconds, 2),
        },
    }


def main() -> None:
    torch.set_num_threads(16)
    t_all = time.perf_counter()
    results_dir = Path("/data/space_edge_physics_lab/results")
    results_dir.mkdir(parents=True, exist_ok=True)

    # Benchmark 2A: UAV-SEAD
    uav_sead = load_uav_sead_dataset(win_len=32, stride=16)
    X_tr_u, y_tr_u = uav_sead["splits"]["train"]
    X_va_u, y_va_u = uav_sead["splits"]["val"]
    X_te_u, y_te_u = uav_sead["splits"]["test"]
    res_uav_sead = run_benchmark_suite(
        "UAV-SEAD", X_tr_u, y_tr_u, X_va_u, y_va_u, X_te_u, y_te_u, UAV_SEAD_GROUPS, seed_offset=0
    )
    res_uav_sead["dataset_meta"] = uav_sead["meta"]

    # Benchmark 2B: NanoBench (Crazyflie 2.1)
    nanobench = load_nanobench_dataset(win_len=64, stride=32, ekf_thresh_m=0.20)
    X_tr_n, y_tr_n = nanobench["splits"]["train"]
    X_va_n, y_va_n = nanobench["splits"]["val"]
    X_te_n, y_te_n = nanobench["splits"]["test"]
    res_nanobench = run_benchmark_suite(
        "NanoBench", X_tr_n, y_tr_n, X_va_n, y_va_n, X_te_n, y_te_n, NANOBENCH_GROUPS, seed_offset=10000
    )
    res_nanobench["dataset_meta"] = nanobench["meta"]

    payload = {
        "benchmark": "Sprint 2: Three-Track UAV State-Estimation & Nano-Quadrotor Edge Reflex Suite",
        "benchmarks": {
            "uav_sead": res_uav_sead,
            "nanobench": res_nanobench,
        },
        "total_wall_seconds": round(time.perf_counter() - t_all, 2),
    }
    out_json = results_dir / "sprint2_uav_3track_results.json"
    encoded = json.dumps(payload, indent=2)
    out_json.write_text(encoded, encoding="utf-8")
    sha = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    (results_dir / "sprint2_uav_3track_results.sha256").write_text(
        f"{sha}  sprint2_uav_3track_results.json\n", encoding="utf-8"
    )
    print(f"\n[SEALED] Wrote {out_json} (sha256={sha}) in {time.perf_counter()-t_all:.1f}s", flush=True)


if __name__ == "__main__":
    main()
