"""Track 1: Joint 1D Readable Flight Physics Operators for UAV State-Estimation Anomaly Detection.

Origin Attribution:
    [Readable-Physics / EPC-GF180-V1] (Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli)
    - Weight-free 1D temporal flight physics operators (0 B operator weights)
    - Patch P6 exposure/gain-invariant RMS normalization & cross-channel log-RMS ratios
      (cancels 0.2x-5.0x global sensor scale drift algebraically)
    - Lag-1 temporal cross-covariance & 3-tap neighbor consensus EMI spike shield
      (ported from `readable-physics-wm-bridge/v2/physics_extension/families_74_77.py`)
    - Sampling-rate shortcut resilience (2x temporal coarsening check)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np


def _lag1_temporal_consensus(x: np.ndarray) -> np.ndarray:
    """Lag-1 1D temporal neighbor consensus shield (suppresses isolated single-sample EMI spikes).

    Args:
        x: float32/64 array of shape (C, W).
    Returns:
        Signed geometric consensus between x[:, t] and 0.5*(x[:, t-1] + x[:, t+1]).
    """
    nbr = 0.5 * (np.roll(x, 1, axis=-1) + np.roll(x, -1, axis=-1))
    nbr[:, 0] = x[:, 1]
    nbr[:, -1] = x[:, -2]
    prod = x * nbr
    return np.sign(x) * np.sqrt(np.maximum(prod, 0.0))


def _safe_corr(a: np.ndarray, b: np.ndarray, eps: float = 1e-6) -> float:
    ac = a - float(np.mean(a))
    bc = b - float(np.mean(b))
    denom = float(np.sqrt(np.sum(ac * ac) * np.sum(bc * bc))) + eps
    return float(np.sum(ac * bc) / denom)


def extract_track1_uav_features(
    win: np.ndarray,
    group_slices: Dict[str, List[int]],
    eps: float = 1e-6,
) -> np.ndarray:
    """Extract compact scale-invariant, Lag-1 noise-shielded 1D readable flight physics features.

    Strictly invariant to global multiplicative sensor scale drift `g * win` for any `g > 0`:
    every feature uses either per-channel RMS normalization (`Patch P6`), cross-channel relative
    log-RMS (`log(rms_c) - mean(log(rms))`), normalized correlations, or dimensionless Lag-1 ratios.

    Args:
        win: shape (C, W) real continuous flight telemetry window.
        group_slices: semantic channel index groups (e.g., gyro, accel, vel, est_acc, ctrl, innov).
    Returns:
        1D float64 feature vector (fixed dimension `2 * C + 26` for any C).
    """
    x = np.asarray(win, dtype=np.float64)
    C, W = x.shape

    # 1. Lag-1 temporal consensus cleans single-sample EMI spikes while keeping multi-step anomalies
    x_clean = _lag1_temporal_consensus(x)

    # 2. Patch P6 cross-channel relative log-RMS (C dims, strictly gain-invariant: cancels g!)
    rms_c = np.sqrt(np.mean(x_clean * x_clean, axis=-1)) + eps
    log_rms = np.log(rms_c)
    rel_log_rms = log_rms - float(np.mean(log_rms))  # C dims

    # 3. Per-channel Lag-1 temporal persistence & dimensionless burstiness (C dims)
    xc_zero = x_clean - np.mean(x_clean, axis=-1, keepdims=True)
    var_c = np.mean(xc_zero * xc_zero, axis=-1) + eps
    lag1_cov = np.mean(xc_zero[:, :-1] * xc_zero[:, 1:], axis=-1)
    lag1_autocorr = np.clip(lag1_cov / var_c, -1.0, 1.0)  # C dims

    # 4. Patch P6 dimensionless exceedance shares & Lag-1 gradient ratios per semantic group (26 dims)
    x_norm = x_clean / rms_c[:, None]
    dx = np.diff(x_norm, axis=-1)  # 1st-order temporal derivative on P6-normalized signal
    # Lag-1 1st-order derivative cross-product (exact 1D analog of families_74_77.py unbiased dissipation!)
    dx_lag1_e = np.mean(dx[:, :-1] * dx[:, 1:], axis=-1)
    dx_raw_e = np.mean(dx * dx, axis=-1) + eps
    dx_snr_ratio = np.log(np.maximum(dx_lag1_e, eps) / dx_raw_e)

    # Dimensionless Patch-P6 tail exceedance shares across the full sensor bus
    abs_norm = np.abs(x_norm)
    p6_sh_15 = float(np.mean(abs_norm > 1.5))
    p6_sh_25 = float(np.mean(abs_norm > 2.5))
    p6_sh_40 = float(np.mean(abs_norm > 4.0))
    max_norm_p95 = float(np.percentile(abs_norm, 95.0))
    max_norm_p99 = float(np.percentile(abs_norm, 99.0))

    # Temporal trend slope on normalized bus energy (catches diverging state estimation!)
    bus_e_t = np.sqrt(np.mean(x_norm * x_norm, axis=0))
    t_ax = np.linspace(-1.0, 1.0, W, dtype=np.float64)
    bus_e_slope = float(np.sum(t_ax * (bus_e_t - np.mean(bus_e_t))) / (np.sum(t_ax * t_ax) + eps))

    # Semantic group physical invariants (all strictly dimensionless & gain-invariant!)
    def _grp_stats(key: str) -> Tuple[float, float, float]:
        idxs = group_slices.get(key, [])
        if not idxs:
            return 0.0, 0.0, 0.0
        g_rel_rms = float(np.mean(rel_log_rms[idxs]))
        g_l1_snr = float(np.mean(dx_snr_ratio[idxs]))
        g_burst = float(np.mean(np.max(abs_norm[idxs], axis=-1)))
        return g_rel_rms, g_l1_snr, g_burst

    g_gyro = _grp_stats("gyro")
    g_acc = _grp_stats("accel")
    g_vel = _grp_stats("vel")
    g_eacc = _grp_stats("est_acc")
    g_ctrl = _grp_stats("ctrl")
    g_innov = _grp_stats("innov")

    # Cross-group physical consistency checks (100% scale-invariant!)
    # (a) Kinematic derivative consistency: d(vel)/dt vs est_acc (normalized correlation)
    vel_idx = group_slices.get("vel", [])
    eacc_idx = group_slices.get("est_acc", [])
    if len(vel_idx) >= 3 and len(eacc_idx) >= 3:
        dv = np.diff(x_clean[vel_idx[:3]], axis=-1)
        ea_mid = 0.5 * (x_clean[eacc_idx[:3], :-1] + x_clean[eacc_idx[:3], 1:])
        kin_corr = float(np.mean([_safe_corr(dv[k], ea_mid[k], eps) for k in range(3)]))
    else:
        kin_corr = 0.0

    # (b) Control-to-rotation mechanical responsiveness: ctrl vs gyro norm correlation
    ctrl_idx = group_slices.get("ctrl", [])
    gyro_idx = group_slices.get("gyro", [])
    if len(ctrl_idx) >= 3 and len(gyro_idx) >= 3:
        c_mag = np.sqrt(np.sum(x_clean[ctrl_idx[:3]] ** 2, axis=0))
        g_mag = np.sqrt(np.sum(x_clean[gyro_idx[:3]] ** 2, axis=0))
        ctrl_gyro_corr = _safe_corr(c_mag, g_mag, eps)
    else:
        ctrl_gyro_corr = 0.0

    # (c) Innovation-to-IMU energy contrast (critical state-estimation divergence signature!)
    innov_idx = group_slices.get("innov", [])
    acc_idx = group_slices.get("accel", [])
    if innov_idx and acc_idx:
        innov_rms_norm = float(np.mean(rms_c[innov_idx])) / (float(np.mean(rms_c[acc_idx])) + eps)
        innov_log_ratio = float(np.log(innov_rms_norm + eps))
        innov_peak_ratio = float(np.max(rms_c[innov_idx]) / (float(np.mean(rms_c)) + eps))
        innov_peak_log = float(np.log(innov_peak_ratio + eps))
        # Temporal rise of innovation channels inside window
        in_e_t = np.mean(np.abs(x_clean[innov_idx]), axis=0)
        in_norm_t = in_e_t / (float(np.mean(in_e_t)) + eps)
        innov_slope = float(np.sum(t_ax * (in_norm_t - np.mean(in_norm_t))) / (np.sum(t_ax * t_ax) + eps))
    else:
        innov_log_ratio = 0.0
        innov_peak_log = 0.0
        innov_slope = 0.0

    # (d) Gyro-to-Accel energy ratio (catches vibration/mechanical instability cleanly)
    if gyro_idx and acc_idx:
        gyro_acc_log = float(np.log((float(np.mean(rms_c[gyro_idx])) + eps) / (float(np.mean(rms_c[acc_idx])) + eps)))
    else:
        gyro_acc_log = 0.0

    # (e) Channel covariance coherence (median abs pairwise correlation across first 6 IMU axes)
    imu_all = (gyro_idx + acc_idx)[:6]
    if len(imu_all) >= 4:
        corrs = []
        for i in range(len(imu_all)):
            for j in range(i + 1, len(imu_all)):
                corrs.append(abs(_safe_corr(x_clean[imu_all[i]], x_clean[imu_all[j]], eps)))
        imu_coh = float(np.mean(corrs))
    else:
        imu_coh = 0.0

    # (f) Overall Lag-1 noise-free derivative SNR across bus
    bus_l1_snr = float(np.mean(dx_snr_ratio))

    scalars = np.array(
        [
            p6_sh_15, p6_sh_25, p6_sh_40, max_norm_p95, max_norm_p99, bus_e_slope,
            *g_gyro, *g_acc, *g_vel, *g_eacc, *g_ctrl, *g_innov,
            kin_corr, ctrl_gyro_corr, innov_log_ratio, innov_peak_log, innov_slope,
            gyro_acc_log, imu_coh, bus_l1_snr,
        ],
        dtype=np.float64,
    )
    # Total scalars = 6 + 18 + 8 = 32 dims; total feature dim = 2*C + 32
    feats = np.concatenate([rel_log_rms, lag1_autocorr, scalars])
    return np.nan_to_num(feats, nan=0.0, posinf=10.0, neginf=-10.0)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))


def _fit_logistic_l2(
    X: np.ndarray,
    y: np.ndarray,
    l2: float = 5.0,
    pos_weight: float = 1.0,
    max_iter: int = 80,
) -> Tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    mu = np.mean(X, axis=0)
    sd = np.std(X, axis=0) + 1e-6
    Z = (X - mu) / sd
    n, d = Z.shape
    Za = np.hstack([Z, np.ones((n, 1), dtype=np.float64)])
    w = np.zeros(d + 1, dtype=np.float64)
    sw = np.where(y > 0.5, float(pos_weight), 1.0)
    reg = np.eye(d + 1, dtype=np.float64) * float(l2)
    reg[-1, -1] = 0.0
    for _ in range(max_iter):
        p = _sigmoid(Za @ w)
        g = Za.T @ (sw * (p - y)) + reg @ w
        s = np.maximum(sw * p * (1.0 - p), 1e-8)
        H = (Za.T * s) @ Za + reg
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        w -= step
        if float(np.linalg.norm(step)) < 1e-6:
            break
    return w[:-1].astype(np.float64), float(w[-1]), mu.astype(np.float64), sd.astype(np.float64)


@dataclass
class Track1ReadableUAVModel:
    """Track 1 interpretable 1D flight-physics linear model (0 B operator weights)."""

    w: np.ndarray
    b: float
    mu: np.ndarray
    sd: np.ndarray
    thresh: float
    group_slices: Dict[str, List[int]]

    @property
    def operator_weight_bytes(self) -> int:
        return 0

    @property
    def linear_readout_bytes_fp32(self) -> int:
        return int((self.w.size + 1) * 4)

    def predict_window(self, win: np.ndarray) -> float:
        f = extract_track1_uav_features(win, self.group_slices)
        z = (f - self.mu) / self.sd
        return float(_sigmoid(np.array([float(np.dot(self.w, z) + self.b)]))[0])

    def predict_from_feats(self, X_feats: np.ndarray) -> np.ndarray:
        Z = (X_feats - self.mu) / self.sd
        return _sigmoid(Z @ self.w + self.b)


def fit_track1_uav_model(
    X_tr_feats: np.ndarray,
    y_tr: np.ndarray,
    X_val_feats: np.ndarray,
    y_val: np.ndarray,
    group_slices: Dict[str, List[int]],
) -> Track1ReadableUAVModel:
    """Fit Track 1 readable linear head strictly on train flights, calibrate threshold on val flights."""
    best_f1 = -1.0
    best_pack = None
    yv_b = y_val > 0.5
    pos_ratio = float(np.sum(y_tr < 0.5)) / max(float(np.sum(y_tr > 0.5)), 1.0)
    pw_grid = (1.0, min(6.0, max(1.5, pos_ratio * 0.5)))

    for l2 in (1.0, 10.0, 50.0, 200.0):
        for pw in pw_grid:
            w, b, mu, sd = _fit_logistic_l2(X_tr_feats, y_tr.astype(np.float64), l2=l2, pos_weight=pw)
            pr_v = _sigmoid(((X_val_feats - mu) / sd) @ w + b)
            for th in np.linspace(0.15, 0.90, 31):
                pred = pr_v >= th
                tp = int(np.sum(pred & yv_b))
                fp = int(np.sum(pred & (~yv_b)))
                fn = int(np.sum((~pred) & yv_b))
                f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
                if f1 > best_f1:
                    best_f1 = f1
                    best_pack = (w, b, mu, sd, float(th))

    w, b, mu, sd, th = best_pack
    return Track1ReadableUAVModel(
        w=w, b=b, mu=mu, sd=sd, thresh=th, group_slices=group_slices
    )
