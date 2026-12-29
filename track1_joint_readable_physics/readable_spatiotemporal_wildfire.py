"""Track 1: Joint 2D+Time Spatiotemporal Readable-Physics Engine for Wildfire Spread (`WildfireSpreadTS`).

Origin Attribution:
    [Readable-Physics / EPC-GF180-V1] (Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli)
    - Authentic verbatim 2D differential geometry operators `shape(g)` (`|grad|`, `bowl`, `peak`, `shear`)
      and `along(g)` (`f_nn^+`, `f_nn^-`, geodesic front curvature `-f_tt^+`) ported directly from
      `readable-physics-wm-bridge` (`p16b.py` / Core Lean 4.21.0 verified theorems 1-15).
    - Authentic `Lag-1` cross-temporal unbiased fire-gradient consensus (`families_74_77.py`) + 4-neighbor
      glitch shield (suppresses single-day VIIRS hot-pixel & proton glitches).
    - `Patch P6` exposure/gain-invariant spatial RMS normalization on continuous radiometric & atmospheric
      fuel/weather channels (cancels 0.2x-5.0x multiplicative sensor gain drift algebraically).
    - Rothermel atmospheric wind & uphill terrain advection PDE projections (`u_wind . (-grad F_t)`,
      `u_fwind . (-grad F_t)`, `sin(slope) * u_uphill . (-grad F_t)`) using BOTH `sin` and `cos`
      (explicitly fixing the Feb 2026 official WildfireSpreadTS angle-encoding bug!).
    - Weight-free operators (`0 B` operator weights) + compact `148 B` folded FP32 linear head.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import numpy as np
from scipy.ndimage import gaussian_filter

# Official WildfireSpreadTS 23-channel indices
CH_M11 = 0
CH_I2 = 1
CH_I1 = 2
CH_NDVI = 3
CH_EVI2 = 4
CH_PRECIP = 5
CH_WINDSPD = 6
CH_WINDDIR = 7
CH_TMIN = 8
CH_TMAX = 9
CH_ERC = 10
CH_SPECHUM = 11
CH_SLOPE = 12
CH_ASPECT = 13
CH_ELEV = 14
CH_PDSI = 15
CH_LANDCOVER = 16
CH_F_PRECIP = 17
CH_F_WINDSPD = 18
CH_F_WINDDIR = 19
CH_F_TEMP = 20
CH_F_SPECHUM = 21
CH_ACTIVE_FIRE = 22

FEATURE_NAMES_WSTS = [
    # Multi-scale active fire potential, log-distance proxy & 2-day temporal fire-front velocity (8)
    "fire_t_clean", "fire_s1", "fire_s2p5", "fire_s5p5",
    "log_fire_s1", "log_fire_s2p5", "dfire_dt_s1", "dfire_dt_s2p5",
    # Verbatim shape(F_s1) and shape(F_s2p5) (8)
    "shape1_grad", "shape1_bowl", "shape1_peak", "shape1_shear",
    "shape2_grad", "shape2_bowl", "shape2_peak", "shape2_shear",
    # Verbatim along(F_s2p5) geodesic front curvature (3)
    "along2_fnn_pos", "along2_fnn_neg", "along2_geodesic_curv",
    # Lag-1 cross-temporal unbiased fire-gradient consensus & persistence (3)
    "lag1_grad_consensus", "lag1_fire_coherence", "fire_t_minus_tm1_pos",
    # Rothermel atmospheric wind & uphill terrain advection PDE terms (sin+cos fixed!) (6)
    "advect_obs_wind_push", "advect_obs_wind_cross",
    "advect_fcst_wind_push", "advect_fcst_wind_cross",
    "advect_uphill_push", "front_slope_sin",
    # Front-coupled Patch P6 gain-invariant atmospheric, fuel & SWIR spread drivers (8)
    "front_p6_m11_swir", "front_p6_ndvi_fuel", "front_p6_evi2_fuel", "front_p6_erc_dryness",
    "front_p6_tmax_heat", "front_p6_spechum_moist", "front_p6_precip_wet", "front_p6_ftemp_heat",
]  # 36 readable spatiotemporal physical maps (0 B operator weights!)


def _clean_finite(a: np.ndarray) -> np.ndarray:
    return np.nan_to_num(a.astype(np.float64), nan=0.0, posinf=0.0, neginf=0.0)


def _spatiotemporal_consensus_shield(img: np.ndarray, prev_smooth: np.ndarray) -> np.ndarray:
    """[Lag-1 + 8-Nbr Consensus Shield] Preserves real multi-pixel fire fronts & persistent ignitions,
    while cleanly rejecting isolated 1-pixel VIIRS hot-pixel / proton glitches with 0 spatial & temporal support.
    """
    nbr8 = (
        np.roll(img, -1, axis=0)
        + np.roll(img, 1, axis=0)
        + np.roll(img, -1, axis=1)
        + np.roll(img, 1, axis=1)
        + np.roll(np.roll(img, -1, axis=0), -1, axis=1)
        + np.roll(np.roll(img, -1, axis=0), 1, axis=1)
        + np.roll(np.roll(img, 1, axis=0), -1, axis=1)
        + np.roll(np.roll(img, 1, axis=0), 1, axis=1)
    ) * 0.125
    support = np.maximum(nbr8, 0.5 * prev_smooth)
    return img * np.tanh(support / 0.10)


def _shape_2d(g: np.ndarray, d: int = 1) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Verbatim `shape(g, d)` from `readable-physics-wm-bridge` (`p16b.py`, Lean 4 Thms 1-4)."""
    yy = np.roll(g, -d, axis=0) + np.roll(g, d, axis=0) - 2.0 * g
    xx = np.roll(g, -d, axis=1) + np.roll(g, d, axis=1) - 2.0 * g
    xy = (
        np.roll(np.roll(g, -d, axis=0), -d, axis=1)
        + np.roll(np.roll(g, d, axis=0), d, axis=1)
        - np.roll(np.roll(g, -d, axis=0), d, axis=1)
        - np.roll(np.roll(g, d, axis=0), -d, axis=1)
    ) * 0.25
    gy = (np.roll(g, -d, axis=0) - np.roll(g, d, axis=0)) * 0.5
    gx = (np.roll(g, -d, axis=1) - np.roll(g, d, axis=1)) * 0.5
    grad_mag = np.sqrt(gy * gy + gx * gx)
    bowl = np.maximum(yy + xx, 0.0)
    peak = np.maximum(-(yy + xx), 0.0)
    shear = np.sqrt(0.25 * (yy - xx) ** 2 + xy * xy)
    return grad_mag, bowl, peak, shear


def _along_2d(g: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Verbatim `along(g)` from `readable-physics-wm-bridge` (`p16b.py`, Lean 4 Thms 5-8, 19)."""
    yy = np.roll(g, -1, axis=0) + np.roll(g, 1, axis=0) - 2.0 * g
    xx = np.roll(g, -1, axis=1) + np.roll(g, 1, axis=1) - 2.0 * g
    xy = (
        np.roll(np.roll(g, -1, axis=0), -1, axis=1)
        + np.roll(np.roll(g, 1, axis=0), 1, axis=1)
        - np.roll(np.roll(g, -1, axis=0), 1, axis=1)
        - np.roll(np.roll(g, 1, axis=0), -1, axis=1)
    ) * 0.25
    gy = (np.roll(g, -1, axis=0) - np.roll(g, 1, axis=0)) * 0.5
    gx = (np.roll(g, -1, axis=1) - np.roll(g, 1, axis=1)) * 0.5
    r = (gy * gy * yy + 2.0 * gy * gx * xy + gx * gx * xx) / (gy * gy + gx * gx + 1e-8)
    fnn_pos = np.maximum(r, 0.0)
    fnn_neg = np.maximum(-r, 0.0)
    geodesic_curv = np.maximum(r - yy - xx, 0.0)  # -f_tt^+
    return fnn_pos, fnn_neg, geodesic_curv


def _p6_rms_norm(field: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """[Patch P6] Strictly gain-invariant spatial RMS normalization (cancels 0.2x-5.0x gain g!)."""
    f = _clean_finite(field)
    rms = float(np.sqrt(np.mean(f * f)))
    if rms < eps:
        return np.zeros_like(f)
    return np.clip(f / (rms + eps), -6.0, 6.0)


def extract_track1_wsts_maps(
    x_seq: np.ndarray,
    fire_tm1: np.ndarray,
    fire_t: np.ndarray,
) -> np.ndarray:
    """Extract 36 readable 2D+Time spatiotemporal physical feature maps `(36, H, W)` (`0 B` weights).

    Args:
        x_seq: `(2, 23, H, W)` consecutive days `(t-1, t)` raw 23-channel satellite + weather + terrain.
        fire_tm1: `(H, W)` active fire indicator at day `t-1` (float/uint8 in [0, 1]).
        fire_t: `(H, W)` active fire indicator at day `t` (float/uint8 in [0, 1]).
    Returns:
        `(36, H, W)` float32 scale-invariant readable spatiotemporal maps.
    """
    f_tm1 = np.clip(_clean_finite(fire_tm1), 0.0, 1.0)
    f_t_raw = np.clip(_clean_finite(fire_t), 0.0, 1.0)

    # 1. Spatiotemporal Lag-1 + 8-neighbor consensus shield (rejects isolated 1-px VIIRS proton glitches!)
    fm_s1_raw = gaussian_filter(f_tm1, sigma=1.2, mode="nearest")
    f_t_clean = _spatiotemporal_consensus_shield(f_t_raw, fm_s1_raw)
    f_tm1_clean = _spatiotemporal_consensus_shield(f_tm1, gaussian_filter(f_t_clean, sigma=1.2, mode="nearest"))

    f_s1 = gaussian_filter(f_t_clean, sigma=1.1, mode="nearest")
    f_s2 = gaussian_filter(f_t_clean, sigma=2.5, mode="nearest")
    f_s5 = gaussian_filter(f_t_clean, sigma=5.5, mode="nearest")

    # Saturating log-potential distance proxy (matches log-field geometry of p16b.py!)
    log_f_s1 = np.log1p(12.0 * np.maximum(f_s1, 0.0))
    log_f_s2 = np.log1p(12.0 * np.maximum(f_s2, 0.0))

    fm_s1 = gaussian_filter(f_tm1_clean, sigma=1.1, mode="nearest")
    fm_s2 = gaussian_filter(f_tm1_clean, sigma=2.5, mode="nearest")

    df_dt_s1 = f_s1 - fm_s1
    df_dt_s2 = f_s2 - fm_s2

    # 2. Verbatim shape(g) and along(g) on advancing fire-front potential
    s1_grad, s1_bowl, s1_peak, s1_shear = _shape_2d(f_s1, d=1)
    s2_grad, s2_bowl, s2_peak, s2_shear = _shape_2d(f_s2, d=1)
    a2_pos, a2_neg, a2_geod = _along_2d(f_s2)

    # 3. Lag-1 cross-temporal unbiased fire-gradient consensus (families_74_77.py!)
    gy_t = (np.roll(f_s2, -1, axis=0) - np.roll(f_s2, 1, axis=0)) * 0.5
    gx_t = (np.roll(f_s2, -1, axis=1) - np.roll(f_s2, 1, axis=1)) * 0.5
    gy_m = (np.roll(fm_s2, -1, axis=0) - np.roll(fm_s2, 1, axis=0)) * 0.5
    gx_m = (np.roll(fm_s2, -1, axis=1) - np.roll(fm_s2, 1, axis=1)) * 0.5
    lag1_grad_cons = np.sign(gy_t * gy_m + gx_t * gx_m) * np.sqrt(np.abs(gy_t * gy_m + gx_t * gx_m) + 1e-10)
    lag1_fire_coh = np.sqrt(np.maximum(f_s1 * fm_s1, 0.0))
    fire_expand_pos = np.maximum(f_s1 - fm_s1, 0.0)

    # 4. Level-Set Rothermel atmospheric wind & uphill terrain advection PDE terms (BOTH sin & cos!)
    # Day t meteorology & topography from x_seq[1]
    curr = x_seq[1]
    # Unit outward normal of fire front: -grad(F_s2) points INTO unburned fuel!
    g_norm = np.sqrt(gy_t * gy_t + gx_t * gx_t) + 1e-6
    ny_out = -gy_t / g_norm
    nx_out = -gx_t / g_norm
    # Active front envelope: restricts Rothermel fuel/weather PDE forcing strictly to the active spread zone!
    front_env = np.clip(f_s5 * 6.0, 0.0, 1.0)

    # Observed wind (ch 6 speed, ch 7 dir in deg: meteorological FROM angle -> blows TO (-sin, +cos))
    w_spd_p6 = _p6_rms_norm(curr[CH_WINDSPD])
    w_dir_rad = np.deg2rad(_clean_finite(curr[CH_WINDDIR]))
    ux_w = -np.sin(w_dir_rad)
    uy_w = np.cos(w_dir_rad)
    adv_w_push = w_spd_p6 * (ux_w * nx_out + uy_w * ny_out) * s2_grad
    adv_w_cross = w_spd_p6 * (ux_w * ny_out - uy_w * nx_out) * s2_grad

    # 24h Forecast wind (ch 18 speed, ch 19 dir in deg)
    fw_spd_p6 = _p6_rms_norm(curr[CH_F_WINDSPD])
    fw_dir_rad = np.deg2rad(_clean_finite(curr[CH_F_WINDDIR]))
    ux_fw = -np.sin(fw_dir_rad)
    uy_fw = np.cos(fw_dir_rad)
    adv_fw_push = fw_spd_p6 * (ux_fw * nx_out + uy_fw * ny_out) * s2_grad
    adv_fw_cross = fw_spd_p6 * (ux_fw * ny_out - uy_fw * nx_out) * s2_grad

    # Uphill terrain slope push (ch 12 slope deg, ch 13 aspect deg downhill -> uphill = aspect + 180)
    slope_sin = np.sin(np.deg2rad(np.clip(_clean_finite(curr[CH_SLOPE]), 0.0, 89.0)))
    asp_rad = np.deg2rad(_clean_finite(curr[CH_ASPECT]))
    ux_up = -np.sin(asp_rad)
    uy_up = np.cos(asp_rad)
    adv_uphill = slope_sin * (ux_up * nx_out + uy_up * ny_out) * s2_grad
    front_slope = front_env * slope_sin

    # 5. Front-coupled Patch P6 gain-invariant atmospheric, fuel & SWIR spread drivers (strictly cancels 0.2x-5.0x gain!)
    fp6_m11 = front_env * _p6_rms_norm(curr[CH_M11])
    fp6_ndvi = front_env * _p6_rms_norm(curr[CH_NDVI])
    fp6_evi2 = front_env * _p6_rms_norm(curr[CH_EVI2])
    fp6_erc = front_env * _p6_rms_norm(curr[CH_ERC])
    fp6_tmax = front_env * _p6_rms_norm(curr[CH_TMAX])
    fp6_hum = front_env * _p6_rms_norm(curr[CH_SPECHUM])
    fp6_prec = front_env * _p6_rms_norm(curr[CH_PRECIP])
    fp6_ftemp = front_env * _p6_rms_norm(curr[CH_F_TEMP])

    stack = np.stack([
        f_t_clean, f_s1, f_s2, f_s5, log_f_s1, log_f_s2, df_dt_s1, df_dt_s2,
        s1_grad, s1_bowl, s1_peak, s1_shear,
        s2_grad, s2_bowl, s2_peak, s2_shear,
        a2_pos, a2_neg, a2_geod,
        lag1_grad_cons, lag1_fire_coh, fire_expand_pos,
        adv_w_push, adv_w_cross, adv_fw_push, adv_fw_cross, adv_uphill, front_slope,
        fp6_m11, fp6_ndvi, fp6_evi2, fp6_erc, fp6_tmax, fp6_hum, fp6_prec, fp6_ftemp,
    ], axis=0)
    return np.nan_to_num(stack, nan=0.0, posinf=6.0, neginf=-6.0).astype(np.float32)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def _fit_logistic_l2_pixels(
    X: np.ndarray,
    y: np.ndarray,
    l2: float = 10.0,
    pos_weight: float = 3.0,
    max_iter: int = 50,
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
        if float(np.linalg.norm(step)) < 1e-5:
            break
    return w[:-1].astype(np.float64), float(w[-1]), mu.astype(np.float64), sd.astype(np.float64)


@dataclass
class Track1SpatiotemporalWildfireModel:
    """Track 1 interpretable 2D+Time spatiotemporal wildfire model (0 B operator weights + 148 B head)."""

    w_eff: np.ndarray   # Algebraically folded FP32 weights (36,)
    b_eff: float
    thresh: float

    @property
    def operator_weight_bytes(self) -> int:
        return 0

    @property
    def linear_head_bytes_fp32(self) -> int:
        return int((self.w_eff.size + 1) * 4)  # 37 * 4 = 148 bytes!

    def predict_map(self, x_seq: np.ndarray, fire_tm1: np.ndarray, fire_t: np.ndarray) -> np.ndarray:
        feats = extract_track1_wsts_maps(x_seq, fire_tm1, fire_t)  # (36, H, W)
        logit = np.tensordot(self.w_eff, feats, axes=([0], [0])) + self.b_eff
        return _sigmoid(logit).astype(np.float32)


def _val_ap(y_true: np.ndarray, y_score: np.ndarray) -> float:
    yt = (y_true > 0).ravel()
    ys = np.nan_to_num(y_score.astype(np.float64).ravel(), nan=0.0, posinf=1.0, neginf=0.0)
    n_pos = int(np.sum(yt))
    if n_pos == 0 or n_pos == len(yt):
        return 0.0
    order = np.argsort(-ys, kind="mergesort")
    yt_s = yt[order]
    tp = np.cumsum(yt_s)
    prec = tp / np.arange(1, len(yt_s) + 1, dtype=np.float64)
    return float(np.sum(prec[yt_s]) / float(n_pos))


def fit_track1_wsts_model(
    X_tr_seq: np.ndarray,
    F_tr_tm1: np.ndarray,
    F_tr_t: np.ndarray,
    Y_tr: np.ndarray,
    X_va_seq: np.ndarray,
    F_va_tm1: np.ndarray,
    F_va_t: np.ndarray,
    Y_va: np.ndarray,
    rng_seed: int = 20261230,
) -> Track1SpatiotemporalWildfireModel:
    """Fit Track 1 folded linear head strictly on 2018+2019 train pixels, select on 2020 Val AP + Frontier AP."""
    from scipy.ndimage import binary_dilation

    rng = np.random.default_rng(rng_seed)
    X_rows, y_rows = [], []

    # Sample positive pixels + realistic 1:12 hard-frontier & background negatives from 2018+2019 train fires
    for i in range(len(X_tr_seq)):
        fmap = extract_track1_wsts_maps(X_tr_seq[i], F_tr_tm1[i], F_tr_t[i])  # (36, H, W)
        ym = Y_tr[i] > 0
        pos_idx = np.where(ym.ravel())[0]
        near_front = (fmap[3].ravel() > 0.005) & (~ym.ravel())  # fire_s5p5 envelope
        hard_neg_idx = np.where(near_front)[0]
        bg_neg_idx = np.where((~ym.ravel()) & (~near_front))[0]

        n_pos_take = min(len(pos_idx), 300)
        if n_pos_take == 0:
            continue
        p_sel = rng.choice(pos_idx, size=n_pos_take, replace=False)
        hn_sel = rng.choice(hard_neg_idx, size=min(len(hard_neg_idx), n_pos_take * 8), replace=False) if len(hard_neg_idx) else np.array([], dtype=int)
        bg_sel = rng.choice(bg_neg_idx, size=min(len(bg_neg_idx), n_pos_take * 4), replace=False) if len(bg_neg_idx) else np.array([], dtype=int)
        sel = np.concatenate([p_sel, hn_sel, bg_sel])
        flat_f = fmap.reshape(fmap.shape[0], -1)[:, sel].T  # (M, 36)
        X_rows.append(flat_f)
        y_rows.append(ym.ravel()[sel].astype(np.float64))

    X_train = np.vstack(X_rows)
    y_train = np.concatenate(y_rows)

    # Precompute 2020 val feature maps & anti-tautology frontier mask for clean selection
    val_fmaps = [extract_track1_wsts_maps(X_va_seq[i], F_va_tm1[i], F_va_t[i]) for i in range(len(X_va_seq))]
    y_va_flat = (Y_va > 0).ravel()
    fr_struct = np.ones((17, 17), dtype=bool)
    va_fr_mask = np.stack([binary_dilation(F_va_t[i] > 0, structure=fr_struct) & (F_va_t[i] <= 0) for i in range(len(X_va_seq))], axis=0).ravel()

    best_obj = -1.0
    best_model = None
    for l2 in (15.0, 80.0, 300.0, 1000.0):
        for pw in (1.0, 2.0):
            w, b, mu, sd = _fit_logistic_l2_pixels(X_train, y_train, l2=l2, pos_weight=pw)
            w_eff = (w / sd).astype(np.float32)
            b_eff = float(b - float(np.dot(w, mu / sd)))
            probs_va = np.concatenate([
                _sigmoid(np.tensordot(w_eff, fm, axes=([0], [0])) + b_eff).ravel()
                for fm in val_fmaps
            ])
            ap_full = _val_ap(y_va_flat, probs_va)
            ap_fr = _val_ap(y_va_flat[va_fr_mask], probs_va[va_fr_mask])
            obj = 0.5 * ap_full + 0.5 * ap_fr
            if obj > best_obj:
                best_obj = obj
                # Calibrate operating threshold strictly on 2020 Val F1
                best_f1, best_th = -1.0, 0.5
                for th in np.linspace(0.15, 0.85, 15):
                    pred = probs_va >= th
                    tp = int(np.sum(pred & y_va_flat))
                    fp = int(np.sum(pred & (~y_va_flat)))
                    fn = int(np.sum((~pred) & y_va_flat))
                    f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
                    if f1 > best_f1:
                        best_f1, best_th = f1, float(th)
                best_model = Track1SpatiotemporalWildfireModel(w_eff=w_eff, b_eff=b_eff, thresh=best_th)

    return best_model
