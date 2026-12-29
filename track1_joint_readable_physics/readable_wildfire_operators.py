"""Track 1: Joint Readable-Physics Wildfire Operators & Interpretable Linear Readout.

Origin Attribution:
    [Readable-Physics / EPC-GF180-V1] (Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli)
    - Scale-invariant spectral ratios & local thermal contrast (zero operator weights)
    - Patch P6 exposure-invariant RMS normalization & dimensionless exceedance shares
      (ported from `readable-physics-wm-bridge/v2/code_audit/it98b_patch_primitives.py`)
    - Lag-1 spatial & cross-band noise/glitch shield
      (ported from `readable-physics-wm-bridge/v2/physics_extension/families_74_77.py`)
    - Resolution-shortcut invariant formulation (CAMELS Nature Astronomy audit protocol)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
from scipy.ndimage import uniform_filter

# Official Sen2Fire band layout (13 channels: 12 Sentinel-2 L2A + 1 Sentinel-5P Aerosol)
IDX_B1_COASTAL = 0
IDX_B2_BLUE = 1
IDX_B3_GREEN = 2
IDX_B4_RED = 3
IDX_B5_RE1 = 4
IDX_B6_RE2 = 5
IDX_B7_RE3 = 6
IDX_B8_NIR = 7
IDX_B8A_NNIR = 8
IDX_B9_WV = 9
IDX_B11_SWIR1 = 10
IDX_B12_SWIR2 = 11
IDX_S5P_AEROSOL = 12

PIXEL_FEATURE_NAMES = [
    "swir_thermal_ratio_b12_b11",       # (B12 - B11) / (B12 + B11): active flame Planck slope
    "neg_nbr_b12_b8",                   # (B12 - B8) / (B12 + B8): inverted NBR (burn/fire)
    "swir2_over_red_ratio",             # (B12 - B4) / (B12 + B4): fire vs bright cloud/glint
    "swir2_over_blue_ratio",            # (B12 - B2) / (B12 + B2): separates sun glint/cloud
    "swir1_over_nir_ratio",             # (B11 - B8) / (B11 + B8): mid-IR fire/smoke penetration
    "ndvi_veg_loss",                    # -(B8 - B4) / (B8 + B4): vegetation deficit
    "b12_rel_p6_rms",                   # Patch P6 RMS-normalized B12 (scale-invariant)
    "b11_rel_p6_rms",                   # Patch P6 RMS-normalized B11 (scale-invariant)
    "b12_over_opt_mean_log",            # log(B12 / mean_optical_pixel): pixel-local gain cancel
    "b11_over_opt_mean_log",            # log(B11 / mean_optical_pixel): pixel-local gain cancel
    "b12_local_contrast_5x5",           # B12_rel - 5x5 local mean (hotspot pop-out)
    "b12_local_contrast_15x15",         # B12_rel - 15x15 local mean (broad plume/front)
    "lag1_spatial_b12_anomaly",         # Lag-1 4-neighbor product on B12 excess (cosmic-ray shield!)
    "lag1_crossband_swir_coherence",    # Lag-1 cross-band product of B12 & B11 local excess
    "lag1_spatial_thermal_ratio",       # Spatial lag-1 consensus of (B12-B11)/(B12+B11)
    "grad_mag_b12_rel",                 # 1st-order readable gradient magnitude on B12_rel
    "vis_cloud_suppressor",             # (B2 + B3 + B4) / (3 * (B12 + eps)): high on clouds/glint
    "aerosol_smoke_index",              # Sentinel-5P UVAI clipped & smoothed
]

PATCH_EXCEEDANCE_MULTS = (1.5, 2.0, 3.0, 4.0, 6.0)


def _safe_norm_diff(a: np.ndarray, b: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """Scale-invariant normalized difference (a - b) / (|a| + |b| + eps)."""
    return (a - b) / (np.abs(a) + np.abs(b) + eps)


def _lag1_spatial_consensus(field: np.ndarray) -> np.ndarray:
    """Lag-1 spatial 4-neighbor correlation shield (suppresses single-pixel cosmic-ray spikes).

    Ported from `families_74_77.py` Lag-1 cross-product principle:
    An isolated hot pixel at (y, x) has normal 4-neighbors, so the signed geometric
    mean of field(y,x) and mean_4neighbors(y,x) collapses single-pixel impulse spikes
    while preserving genuine multi-pixel fire fronts.
    """
    nbr_avg = 0.25 * (
        np.roll(field, 1, axis=-2)
        + np.roll(field, -1, axis=-2)
        + np.roll(field, 1, axis=-1)
        + np.roll(field, -1, axis=-1)
    )
    prod = field * nbr_avg
    return np.sign(field) * np.sqrt(np.maximum(prod, 0.0))


def _patch_p6_rms_norm(band: np.ndarray, eps: float = 1e-6) -> Tuple[np.ndarray, float]:
    """Patch P6 exposure-invariant RMS normalization: x / rms(x)."""
    rms = float(np.sqrt(np.mean(band * band))) + eps
    return band / rms, rms


def extract_track1_pixel_features(patch_13: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    """Extract 18 weight-free, exposure-invariant readable physics maps of shape (18, H, W).

    Args:
        patch_13: float32 array of shape (13, H, W) where 0..11 are Sentinel-2 L2A reflectance
                  and 12 is Sentinel-5P UV Aerosol Index.
    Returns:
        feats: float32 array of shape (18, H, W).
    """
    x = np.asarray(patch_13, dtype=np.float32)
    b2 = np.maximum(x[IDX_B2_BLUE], 0.0)
    b3 = np.maximum(x[IDX_B3_GREEN], 0.0)
    b4 = np.maximum(x[IDX_B4_RED], 0.0)
    b8 = np.maximum(x[IDX_B8_NIR], 0.0)
    b11 = np.maximum(x[IDX_B11_SWIR1], 0.0)
    b12 = np.maximum(x[IDX_B12_SWIR2], 0.0)
    aero = np.clip(x[IDX_S5P_AEROSOL], -5.0, 15.0)

    # Pixel-wise optical mean cancels global multiplicative exposure/gain g identically!
    opt_mean = np.mean(np.maximum(x[:12], 0.0), axis=0) + eps

    # Patch P6 RMS normalization per band (cancels global exposure gain g identically!)
    b12_p6, _ = _patch_p6_rms_norm(b12, eps=eps)
    b11_p6, _ = _patch_p6_rms_norm(b11, eps=eps)

    # Purely dimensionless scale-invariant spectral ratios
    f_swir_therm = _safe_norm_diff(b12, b11, eps)
    f_neg_nbr = _safe_norm_diff(b12, b8, eps)
    f_swir2_red = _safe_norm_diff(b12, b4, eps)
    f_swir2_blue = _safe_norm_diff(b12, b2, eps)
    f_swir1_nir = _safe_norm_diff(b11, b8, eps)
    f_neg_ndvi = -_safe_norm_diff(b8, b4, eps)

    # Log relative intensities (strictly invariant to global gain g!)
    f_b12_log_rel = np.log((b12 + eps) / opt_mean)
    f_b11_log_rel = np.log((b11 + eps) / opt_mean)

    # Multi-scale local thermal hotspot pop-out on Patch-P6 normalized B12
    b12_blur5 = uniform_filter(b12_p6, size=5, mode="nearest")
    b12_blur15 = uniform_filter(b12_p6, size=15, mode="nearest")
    b11_blur5 = uniform_filter(b11_p6, size=5, mode="nearest")
    f_c5 = b12_p6 - b12_blur5
    f_c15 = b12_p6 - b12_blur15
    c5_b11 = b11_p6 - b11_blur5

    # Lag-1 spatial & cross-band cosmic-ray / sensor-noise shield
    f_lag1_sp_b12 = _lag1_spatial_consensus(np.maximum(f_c5, 0.0))
    f_lag1_xband = np.sqrt(np.maximum(f_c5 * c5_b11, 0.0))
    f_lag1_therm = _lag1_spatial_consensus(f_swir_therm)

    # Readable 1st-order spatial gradient magnitude on smoothed P6 B12 (avoids Laplacian noise blowup)
    gx = 0.5 * (np.roll(b12_p6, -1, axis=-2) - np.roll(b12_p6, 1, axis=-2))
    gy = 0.5 * (np.roll(b12_p6, -1, axis=-1) - np.roll(b12_p6, 1, axis=-1))
    f_grad = _lag1_spatial_consensus(np.sqrt(gx * gx + gy * gy))

    # Visible bright-cloud / sun-glint suppressor (scale-invariant ratio)
    vis_mean = (b2 + b3 + b4) / 3.0
    f_cloud = _safe_norm_diff(vis_mean, b12, eps)

    # Smoothed Sentinel-5P aerosol smoke plume
    f_aero = uniform_filter(aero, size=5, mode="nearest") / 5.0

    feats = np.stack(
        [
            f_swir_therm,
            f_neg_nbr,
            f_swir2_red,
            f_swir2_blue,
            f_swir1_nir,
            f_neg_ndvi,
            np.clip(b12_p6, 0.0, 12.0),
            np.clip(b11_p6, 0.0, 12.0),
            np.clip(f_b12_log_rel, -6.0, 6.0),
            np.clip(f_b11_log_rel, -6.0, 6.0),
            np.clip(f_c5, -6.0, 12.0),
            np.clip(f_c15, -6.0, 12.0),
            np.clip(f_lag1_sp_b12, 0.0, 12.0),
            np.clip(f_lag1_xband, 0.0, 12.0),
            f_lag1_therm,
            np.clip(f_grad, 0.0, 10.0),
            f_cloud,
            f_aero,
        ],
        axis=0,
    ).astype(np.float32)
    return feats


def extract_track1_patch_summary(
    patch_13: np.ndarray,
    pixel_feats: np.ndarray | None = None,
    pixel_prob: np.ndarray | None = None,
    eps: float = 1e-6,
) -> np.ndarray:
    """Extract compact 36-D exposure-invariant patch descriptor for CubeSat tile triage.

    Combines:
      - Patch P6 relative cross-band log-RMS ratios (12 bands -> cancels global gain g!)
      - Patch P6 dimensionless exceedance shares on Lag-1 B12 anomaly (5 thresholds)
      - Lag-1 spatial hotspot quantiles (q95, q99, q99.5, q99.9, max-smoothed) on key physics maps
      - Pixel-head probability tail summaries if provided
    """
    if pixel_feats is None:
        pixel_feats = extract_track1_pixel_features(patch_13, eps=eps)

    x = np.asarray(patch_13, dtype=np.float32)
    # 1. Patch P6 cross-band relative log-RMS (12 dims, strictly gain-invariant)
    band_rms = np.array(
        [float(np.sqrt(np.mean(np.maximum(x[c], 0.0) ** 2))) + eps for c in range(12)],
        dtype=np.float64,
    )
    log_rms = np.log(band_rms)
    rel_log_rms = log_rms - float(np.mean(log_rms))  # 12 dims

    # 2. Patch P6 dimensionless exceedance shares on Lag-1 B12 spatial anomaly (5 dims)
    lag1_b12 = pixel_feats[12]
    rms_l1 = float(np.sqrt(np.mean(lag1_b12 * lag1_b12))) + eps
    l1_norm = lag1_b12 / rms_l1
    p6_shares = np.array(
        [float(np.mean(l1_norm > m)) for m in PATCH_EXCEEDANCE_MULTS],
        dtype=np.float64,
    )  # 5 dims

    # 3. High-tail quantiles on Lag-1 thermal physics maps (13 dims)
    # Use 3x3 smoothed tail to immunize patch triage against single-pixel cosmic-ray spikes!
    sm_l1_b12 = uniform_filter(pixel_feats[12], size=3, mode="nearest")
    sm_xband = uniform_filter(pixel_feats[13], size=3, mode="nearest")
    sm_therm = uniform_filter(pixel_feats[14], size=3, mode="nearest")
    sm_nbr = uniform_filter(pixel_feats[1], size=3, mode="nearest")
    sm_aero = pixel_feats[17]

    tails = np.array(
        [
            float(np.percentile(sm_l1_b12, 99.0)),
            float(np.percentile(sm_l1_b12, 99.8)),
            float(np.max(sm_l1_b12)),
            float(np.percentile(sm_xband, 99.0)),
            float(np.percentile(sm_xband, 99.8)),
            float(np.max(sm_xband)),
            float(np.percentile(sm_therm, 99.0)),
            float(np.percentile(sm_therm, 99.8)),
            float(np.percentile(sm_nbr, 99.0)),
            float(np.percentile(sm_nbr, 99.8)),
            float(np.mean(sm_aero)),
            float(np.percentile(sm_aero, 95.0)),
            float(np.mean(pixel_feats[16])),  # mean cloud/glint fraction
        ],
        dtype=np.float64,
    )  # 13 dims

    # 4. Pixel probability tail summary (6 dims)
    if pixel_prob is not None:
        sm_p = uniform_filter(pixel_prob.astype(np.float32), size=3, mode="nearest")
        prob_tails = np.array(
            [
                float(np.mean(sm_p)),
                float(np.percentile(sm_p, 98.0)),
                float(np.percentile(sm_p, 99.5)),
                float(np.percentile(sm_p, 99.9)),
                float(np.max(sm_p)),
                float(np.mean(sm_p > 0.5)),
            ],
            dtype=np.float64,
        )
    else:
        prob_tails = np.zeros(6, dtype=np.float64)

    return np.concatenate([rel_log_rms, p6_shares, tails, prob_tails]).astype(np.float64)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))


def _fit_logistic_l2(
    X: np.ndarray,
    y: np.ndarray,
    l2: float = 1.0,
    pos_weight: float = 1.0,
    max_iter: int = 80,
) -> Tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    """Deterministic L2-regularized Newton-IRLS binary logistic regression (pure NumPy)."""
    mu = np.mean(X, axis=0)
    sd = np.std(X, axis=0) + 1e-6
    Z = (X - mu) / sd
    n, d = Z.shape
    Za = np.hstack([Z, np.ones((n, 1), dtype=np.float64)])
    w = np.zeros(d + 1, dtype=np.float64)
    sample_wt = np.where(y > 0.5, float(pos_weight), 1.0)
    reg = np.eye(d + 1, dtype=np.float64) * float(l2)
    reg[-1, -1] = 0.0

    for _ in range(max_iter):
        p = _sigmoid(Za @ w)
        g = Za.T @ (sample_wt * (p - y)) + reg @ w
        s = np.maximum(sample_wt * p * (1.0 - p), 1e-8)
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
class Track1ReadableWildfireModel:
    """Track 1 interpretable linear physical model with zero neural operator weights."""

    pix_w: np.ndarray
    pix_b: float
    pix_mu: np.ndarray
    pix_sd: np.ndarray
    pix_thresh: float
    patch_w: np.ndarray
    patch_b: float
    patch_mu: np.ndarray
    patch_sd: np.ndarray
    patch_thresh: float

    @property
    def operator_weight_bytes(self) -> int:
        return 0

    @property
    def linear_readout_bytes_fp32(self) -> int:
        # 18 pixel weights + bias + 36 patch weights + bias (FP32)
        return int((self.pix_w.size + 1 + self.patch_w.size + 1) * 4)

    def predict_pixel_prob(self, pixel_feats: np.ndarray) -> np.ndarray:
        """pixel_feats: (18, H, W) -> prob: (H, W) float32."""
        w_eff = (self.pix_w / self.pix_sd).astype(np.float32)
        b_eff = float(self.pix_b - np.sum(self.pix_w * self.pix_mu / self.pix_sd))
        logits = np.tensordot(w_eff, pixel_feats, axes=([0], [0])) + b_eff
        return _sigmoid(logits).astype(np.float32)

    def predict_patch(self, patch_13: np.ndarray) -> Tuple[float, np.ndarray]:
        """Return (patch_fire_prob, pixel_fire_prob_map)."""
        pf = extract_track1_pixel_features(patch_13)
        p_map = self.predict_pixel_prob(pf)
        p_vec = extract_track1_patch_summary(patch_13, pixel_feats=pf, pixel_prob=p_map)
        z = (p_vec - self.patch_mu) / self.patch_sd
        patch_prob = float(_sigmoid(np.array([float(np.dot(self.patch_w, z) + self.patch_b)]))[0])
        return patch_prob, p_map

    def to_readable_formula_dict(self) -> Dict[str, object]:
        w_eff = self.pix_w / self.pix_sd
        b_eff = float(self.pix_b - np.sum(self.pix_w * self.pix_mu / self.pix_sd))
        ranked = sorted(
            [(PIXEL_FEATURE_NAMES[i], round(float(self.pix_w[i]), 4)) for i in range(len(PIXEL_FEATURE_NAMES))],
            key=lambda kv: abs(kv[1]),
            reverse=True,
        )
        return {
            "operator_weight_bytes": self.operator_weight_bytes,
            "readout_weight_bytes_fp32": self.linear_readout_bytes_fp32,
            "pixel_intercept_effective": round(b_eff, 4),
            "pixel_threshold": round(self.pix_thresh, 4),
            "patch_threshold": round(self.patch_thresh, 4),
            "top_standardized_pixel_terms": ranked[:10],
            "all_effective_pixel_weights": {
                PIXEL_FEATURE_NAMES[i]: round(float(w_eff[i]), 5) for i in range(len(PIXEL_FEATURE_NAMES))
            },
        }


def fit_track1_model(
    X_pix_tr: np.ndarray,
    y_pix_tr: np.ndarray,
    X_pix_val_list: list[np.ndarray],
    y_pix_val_list: list[np.ndarray],
    patch_val_raw: list[np.ndarray],
    y_patch_val: np.ndarray,
    patch_tr_raw_sample: list[np.ndarray],
    y_patch_tr: np.ndarray,
) -> Track1ReadableWildfireModel:
    """Fit Track 1 pixel & patch linear formulas strictly on train, calibrate thresholds on val."""
    # 1. Fit pixel-level readable linear formula on balanced sampled training pixels
    best_pix_f1 = -1.0
    best_pix_pack = None
    for l2 in (0.5, 5.0, 25.0):
        for pw in (1.0, 3.0):
            w, b, mu, sd = _fit_logistic_l2(X_pix_tr, y_pix_tr, l2=l2, pos_weight=pw)
            w_eff = (w / sd).astype(np.float32)
            b_eff = float(b - np.sum(w * mu / sd))
            # Evaluate val pixel F1 across thresholds
            probs_v = []
            trues_v = []
            for pf_v, ym_v in zip(X_pix_val_list, y_pix_val_list):
                pr = _sigmoid(np.tensordot(w_eff, pf_v, axes=([0], [0])) + b_eff)
                probs_v.append(pr.ravel())
                trues_v.append(ym_v.ravel())
            p_all = np.concatenate(probs_v)
            t_all = np.concatenate(trues_v) > 0.5
            for th in (0.30, 0.45, 0.55, 0.65, 0.75, 0.85, 0.90):
                pred = p_all >= th
                tp = int(np.sum(pred & t_all))
                fp = int(np.sum(pred & (~t_all)))
                fn = int(np.sum((~pred) & t_all))
                f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
                if f1 > best_pix_f1:
                    best_pix_f1 = f1
                    best_pix_pack = (w, b, mu, sd, th)

    pix_w, pix_b, pix_mu, pix_sd, pix_th = best_pix_pack
    w_eff = (pix_w / pix_sd).astype(np.float32)
    b_eff = float(pix_b - np.sum(pix_w * pix_mu / pix_sd))

    # 2. Extract patch-level summaries for train & val using fitted pixel formula
    X_patch_tr = []
    for raw in patch_tr_raw_sample:
        pf = extract_track1_pixel_features(raw)
        pm = _sigmoid(np.tensordot(w_eff, pf, axes=([0], [0])) + b_eff)
        X_patch_tr.append(extract_track1_patch_summary(raw, pixel_feats=pf, pixel_prob=pm))
    X_patch_tr = np.vstack(X_patch_tr)

    X_patch_val = []
    for raw, pf_v in zip(patch_val_raw, X_pix_val_list):
        pm = _sigmoid(np.tensordot(w_eff, pf_v, axes=([0], [0])) + b_eff)
        X_patch_val.append(extract_track1_patch_summary(raw, pixel_feats=pf_v, pixel_prob=pm))
    X_patch_val = np.vstack(X_patch_val)

    best_patch_f1 = -1.0
    best_patch_pack = None
    for l2 in (1.0, 10.0, 50.0):
        pw_w, pw_b, pw_mu, pw_sd = _fit_logistic_l2(X_patch_tr, y_patch_tr.astype(np.float64), l2=l2, pos_weight=1.0)
        z_v = (X_patch_val - pw_mu) / pw_sd
        pr_v = _sigmoid(z_v @ pw_w + pw_b)
        yv_b = y_patch_val > 0.5
        for th in np.linspace(0.20, 0.85, 14):
            pred = pr_v >= th
            tp = int(np.sum(pred & yv_b))
            fp = int(np.sum(pred & (~yv_b)))
            fn = int(np.sum((~pred) & yv_b))
            f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
            if f1 > best_patch_f1:
                best_patch_f1 = f1
                best_patch_pack = (pw_w, pw_b, pw_mu, pw_sd, float(th))

    pw_w, pw_b, pw_mu, pw_sd, pw_th = best_patch_pack
    return Track1ReadableWildfireModel(
        pix_w=pix_w,
        pix_b=pix_b,
        pix_mu=pix_mu,
        pix_sd=pix_sd,
        pix_thresh=pix_th,
        patch_w=pw_w,
        patch_b=pw_b,
        patch_mu=pw_mu,
        patch_sd=pw_sd,
        patch_thresh=pw_th,
    )
