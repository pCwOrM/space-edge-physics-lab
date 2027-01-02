"""Track 1: Joint Readable Optical-Physics Early Smoke Detector (PyroNear / Industrial Cameras).

Explicit Source Attribution:
    - [Readable-Physics / EPC-GF180-V1] (K. A. Yuksel, V. Dagli, D. Dagli):
        * Zero-weight, algebraically exposure/gain-invariant (Patch P6) optical-physics operators
          mapping a single 16:9 camera frame (320x180 RGB) onto a 16x9 azimuth-elevation sector grid
          (144 sectors/frame; 20x20 pixels per sector = 80x80 pixels at native 1280x720).
        * 36 human-readable physical channels grouped into 4 physical families (9 channels each),
          including sub-cell micro-plume peak detectors (p90/p10) that catch tiny 8x5 px smoke wisps
          without averaging them away:
            G0: Mie/Rayleigh Chromaticity & Dark Channel Prior (exposure-invariant RGB ratios)
            G1: Multi-Scale Center-Surround, Same-Horizon & Sub-Cell Micro-Plume Anomalies
            G2: Plume Softness, Texture Veiling & Vertical Buoyancy Gradients
            G3: Parameter-Free Horizon Geometry, Sky/Ground Contrasts & Frame-Relative Z-Peaks
        * Closed-form Ridge + IRLS linear head (36 FP32 weights + 1 FP32 bias = 148 bytes; 0 B ops).
          Exact memory parity with Sprint 5/6 wildfire Track 1 (148 B) and Track 2 (456 B TMR).

Strict Single-Frame Protocol (Zero Temporal-Length Shortcut):
    Every frame is scored independently from a single RGB snapshot, guaranteeing zero dataset-length
    leakage between multi-frame smoke sequences and single-frame hard false positives.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import List, Tuple

import numpy as np
from scipy.ndimage import uniform_filter

GRID_W = 16
GRID_H = 9
CELL_SZ = 20
IMG_W = GRID_W * CELL_SZ   # 320
IMG_H = GRID_H * CELL_SZ   # 180
N_FEATS = 36               # 4 groups x 9 optical-physics features -> 148 B Track 1 / 456 B Track 2 TMR

FEATURE_NAMES: List[str] = [
    # Group 0: Mie/Rayleigh Chromaticity & Dark Channel Prior (exposure-invariant)
    "g0_r_chrom",
    "g0_g_chrom",
    "g0_b_chrom",
    "g0_hsv_sat",
    "g0_mie_blue_red",
    "g0_veg_exg",
    "g0_dark_channel_ratio",
    "g0_gray_purity",
    "g0_subcell_p90_dcp",
    # Group 1: Multi-Scale Center-Surround & Same-Horizon Plume Anomalies
    "g1_lum_ratio_3x3",
    "g1_lum_ratio_horiz",
    "g1_sat_drop_3x3",
    "g1_sat_drop_horiz",
    "g1_dcp_anom_3x3",
    "g1_dcp_anom_horiz",
    "g1_exg_drop_horiz",
    "g1_mie_anom_horiz",
    "g1_subcell_p10_sat_drop",
    # Group 2: Plume Texture, Veiling & Vertical Buoyancy
    "g2_rel_std_lum",
    "g2_rel_grad_mag",
    "g2_grad_anisotropy",
    "g2_vert_buoyancy_lum",
    "g2_vert_buoyancy_dcp",
    "g2_vert_buoyancy_sat",
    "g2_laplacian_horiz_z",
    "g2_intra_p90_p10_ratio",
    "g2_subcell_max_lum_spike",
    # Group 3: Parameter-Free Horizon Geometry, Column Contrasts & Frame Z-Peaks
    "g3_y_norm",
    "g3_horizon_dist",
    "g3_horizon_gauss",
    "g3_below_horizon",
    "g3_nbr3_max_dcp_anom",
    "g3_nbr3_mean_sat_drop",
    "g3_col_sky_contrast",
    "g3_col_ground_contrast",
    "g3_horizon_x_dcp_z",
]


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _block_mean(img2d: np.ndarray) -> np.ndarray:
    return img2d.reshape(GRID_H, CELL_SZ, GRID_W, CELL_SZ).mean(axis=(1, 3))


def _block_std(img2d: np.ndarray) -> np.ndarray:
    return img2d.reshape(GRID_H, CELL_SZ, GRID_W, CELL_SZ).std(axis=(1, 3))


def _block_q(img2d: np.ndarray, q: float) -> np.ndarray:
    blocks = img2d.reshape(GRID_H, CELL_SZ, GRID_W, CELL_SZ).transpose(0, 2, 1, 3).reshape(GRID_H, GRID_W, CELL_SZ * CELL_SZ)
    return np.percentile(blocks, q, axis=2).astype(np.float32)


def extract_track1_pyronear_features(rgb_float: np.ndarray) -> np.ndarray:
    """Extract 36 exposure-invariant (Patch P6) optical-physics features on a 9x16 grid."""
    eps = 1e-5
    img = np.clip(np.nan_to_num(rgb_float.astype(np.float32), nan=0.0, posinf=1.0, neginf=0.0), 0.0, None)
    r = img[:, :, 0]
    g = img[:, :, 1]
    b = img[:, :, 2]

    rgb_sum = r + g + b + eps
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)

    # Pixel-level exposure-invariant physical fields (multiplicative gain k cancels identically!)
    r_c = r / rgb_sum
    g_c = g / rgb_sum
    b_c = b / rgb_sum
    sat = (cmax - cmin) / (cmax + eps)
    mie_br = (b - r) / rgb_sum
    exg = (2.0 * g - r - b) / rgb_sum
    dcp = cmin / (lum + eps)
    gray_pur = 1.0 - (np.abs(r - g) + np.abs(g - b) + np.abs(b - r)) / rgb_sum

    # Spatial gradients (exposure-normalized)
    gx = np.abs(np.roll(lum, -1, axis=1) - np.roll(lum, 1, axis=1)) * 0.5
    gy = np.abs(np.roll(lum, -1, axis=0) - np.roll(lum, 1, axis=0)) * 0.5
    gmag = (gx + gy) / (lum + eps)
    ganiso = (gx - gy) / (gx + gy + eps)

    # Sector aggregations -> (9, 16)
    L_m = _block_mean(lum)
    L_s = _block_std(lum)
    L_p90 = _block_q(lum, 90)
    L_p10 = _block_q(lum, 10)

    f_rc = _block_mean(r_c)
    f_gc = _block_mean(g_c)
    f_bc = _block_mean(b_c)
    f_sat = _block_mean(sat)
    f_mie = _block_mean(mie_br)
    f_exg = _block_mean(exg)
    f_dcp = _block_mean(dcp)
    f_gp = _block_mean(gray_pur)
    f_dcp_p90 = _block_q(dcp, 90)
    f_sat_p10 = _block_q(sat, 10)

    # Group 1: Multi-scale center-surround & same-horizon band anomalies (all scale-invariant!)
    L_3 = uniform_filter(L_m, size=3, mode="nearest")
    L_row = L_m.mean(axis=1, keepdims=True)
    L_row_std = L_m.std(axis=1, keepdims=True) + 1e-4

    sat_3 = uniform_filter(f_sat, size=3, mode="nearest")
    sat_row = f_sat.mean(axis=1, keepdims=True)
    dcp_3 = uniform_filter(f_dcp, size=3, mode="nearest")
    dcp_row = f_dcp.mean(axis=1, keepdims=True)
    dcp_row_std = f_dcp.std(axis=1, keepdims=True) + 1e-4
    exg_row = f_exg.mean(axis=1, keepdims=True)
    mie_row = f_mie.mean(axis=1, keepdims=True)

    f_lum_r3 = np.clip(L_m / (L_3 + eps) - 1.0, -3.0, 3.0)
    f_lum_rh = np.clip(L_m / (L_row + eps) - 1.0, -3.0, 3.0)
    f_sat_d3 = f_sat - sat_3
    f_sat_dh = f_sat - sat_row
    f_dcp_a3 = f_dcp - dcp_3
    f_dcp_ah = f_dcp - dcp_row
    f_exg_dh = f_exg - exg_row
    f_mie_ah = f_mie - mie_row
    f_sub_sat_drop = f_sat_p10 - sat_row

    # Group 2: Texture, softness, vertical buoyancy & sub-cell micro-plume peak
    f_rel_std = np.clip(L_s / (L_m + eps), 0.0, 3.0)
    f_rel_gmag = np.clip(_block_mean(gmag), 0.0, 3.0)
    f_aniso = _block_mean(ganiso)

    L_up = np.vstack([L_m[:1, :], L_m[:-1, :]])
    L_dn = np.vstack([L_m[1:, :], L_m[-1:, :]])
    dcp_up = np.vstack([f_dcp[:1, :], f_dcp[:-1, :]])
    dcp_dn = np.vstack([f_dcp[1:, :], f_dcp[-1:, :]])
    sat_up = np.vstack([f_sat[:1, :], f_sat[:-1, :]])
    sat_dn = np.vstack([f_sat[1:, :], f_sat[-1:, :]])

    f_vbuoy_L = (L_up - L_dn) / (L_up + L_dn + eps)
    f_vbuoy_dcp = dcp_up - dcp_dn
    f_vbuoy_sat = sat_dn - sat_up
    f_lap_z = np.clip((L_m - L_3) / L_row_std, -4.0, 4.0)
    f_p90_p10 = np.clip((L_p90 - L_p10) / (L_m + eps), 0.0, 4.0)
    f_sub_lum_spike = np.clip(L_p90 / (L_row + eps) - 1.0, -2.0, 4.0)

    # Group 3: Parameter-free horizon geometry & column contrasts
    y_coords = ((np.arange(GRID_H, dtype=np.float32) + 0.5) / GRID_H)[:, None]
    y_grid = np.broadcast_to(y_coords, (GRID_H, GRID_W))

    col_diff = L_m[:-1, :] - L_m[1:, :]
    col_norm = col_diff / (L_m[:-1, :] + L_m[1:, :] + eps)
    hor_idx = np.argmax(col_norm[:6, :], axis=0) + 1
    hor_y = ((hor_idx.astype(np.float32) + 0.5) / GRID_H)[None, :]
    f_hor_dist = y_grid - hor_y
    f_hor_gauss = np.exp(-((f_hor_dist / 0.22) ** 2))
    f_below_hor = _sigmoid(f_hor_dist * 8.0)

    padded = np.pad(f_dcp_a3, 1, mode="edge")
    nbr_max_dcp = np.maximum.reduce([
        padded[dy : dy + GRID_H, dx : dx + GRID_W]
        for dy in range(3)
        for dx in range(3)
    ])
    nbr_mean_sat = uniform_filter(f_sat_dh, size=3, mode="nearest")

    sky_top = np.mean(L_m[:2, :], axis=0, keepdims=True)
    gnd_bot = np.mean(L_m[-2:, :], axis=0, keepdims=True)
    f_col_sky = np.clip((L_m - sky_top) / (sky_top + eps), -2.0, 3.0)
    f_col_gnd = np.clip((L_m - gnd_bot) / (gnd_bot + eps), -2.0, 3.0)
    f_hor_dcp_z = np.clip(f_hor_gauss * ((f_dcp_p90 - dcp_row) / dcp_row_std), -4.0, 4.0)

    feats = np.stack([
        f_rc, f_gc, f_bc, f_sat, f_mie, f_exg, f_dcp, f_gp, f_dcp_p90,
        f_lum_r3, f_lum_rh, f_sat_d3, f_sat_dh, f_dcp_a3, f_dcp_ah, f_exg_dh, f_mie_ah, f_sub_sat_drop,
        f_rel_std, f_rel_gmag, f_aniso, f_vbuoy_L, f_vbuoy_dcp, f_vbuoy_sat, f_lap_z, f_p90_p10, f_sub_lum_spike,
        y_grid, f_hor_dist, f_hor_gauss, f_below_hor, nbr_max_dcp, nbr_mean_sat, f_col_sky, f_col_gnd, f_hor_dcp_z,
    ], axis=-1).astype(np.float32)
    return np.nan_to_num(feats, nan=0.0, posinf=0.0, neginf=0.0)


@dataclass
class Track1PyroNearModel:
    """Compact 148-byte closed-form Ridge optical-physics smoke detector (36 weights + 1 bias)."""

    weights: np.ndarray  # (36,) float32
    bias: float
    thresh: float
    feat_mean: np.ndarray
    feat_std: np.ndarray

    @property
    def raw_head_bytes(self) -> int:
        # 36 FP32 weights + 1 FP32 bias = 148 bytes (exact Sprint 5/6 Track 1 parity!)
        return (int(self.weights.size) + 1) * 4

    def absorbed_weights_bias(self) -> Tuple[np.ndarray, float]:
        w_eff = (self.weights / self.feat_std).astype(np.float32)
        b_eff = float(self.bias - np.dot(w_eff, self.feat_mean))
        return w_eff, b_eff

    def pack_152b(self) -> bytes:
        """Pack absorbed (36 weights + 1 bias + 1 threshold) = 152 bytes -> 3x TMR = 456 bytes!"""
        w_eff, b_eff = self.absorbed_weights_bias()
        return struct.pack(f"<{N_FEATS}fff", *w_eff.tolist(), float(b_eff), float(self.thresh))

    def predict_from_features(self, F: np.ndarray) -> np.ndarray:
        w_eff, b_eff = self.absorbed_weights_bias()
        logits = np.tensordot(F, w_eff, axes=([-1], [0])) + b_eff
        return _sigmoid(logits).astype(np.float32)


def fit_track1_pyronear_model(
    F_tr: np.ndarray,
    Y_tr: np.ndarray,
    ridge_lambda: float = 250.0,
) -> Track1PyroNearModel:
    """Fit Track 1 via class-balanced closed-form Ridge + IRLS logistic refinement (no backprop)."""
    X = F_tr.reshape(-1, N_FEATS).astype(np.float64)
    y = Y_tr.reshape(-1).astype(np.float64)

    mu = X.mean(axis=0)
    sd = X.std(axis=0) + 1e-5
    Xn = np.clip((X - mu) / sd, -6.0, 6.0)

    n_pos = max(1.0, float(y.sum()))
    n_neg = max(1.0, float((1.0 - y).sum()))
    pos_w = min(20.0, n_neg / n_pos)
    sw = np.where(y > 0.5, pos_w, 1.0)

    Xa = np.hstack([Xn, np.ones((len(Xn), 1), dtype=np.float64)])
    Xw = Xa * sw[:, None]
    reg = np.eye(N_FEATS + 1, dtype=np.float64) * ridge_lambda
    reg[-1, -1] = 1e-3
    theta = np.linalg.solve(Xw.T @ Xa + reg, Xw.T @ (2.0 * y - 1.0))

    reg_lr = np.eye(N_FEATS + 1, dtype=np.float64) * 50.0
    reg_lr[-1, -1] = 1e-3
    for _ in range(6):
        z = np.clip(Xa @ theta, -18.0, 18.0)
        p = 1.0 / (1.0 + np.exp(-z))
        w_irls = sw * np.maximum(p * (1.0 - p), 1e-5)
        grad = Xa.T @ (sw * (p - y)) + reg_lr @ theta
        H = (Xa * w_irls[:, None]).T @ Xa + reg_lr
        step = np.linalg.solve(H, grad)
        theta -= step
        if float(np.max(np.abs(step))) < 1e-4:
            break

    w = theta[:N_FEATS].astype(np.float32)
    b = float(theta[-1])

    probs_tr = _sigmoid((Xn @ w.astype(np.float64) + b)).astype(np.float32)
    best_th, best_f1 = 0.5, -1.0
    for th in np.linspace(0.35, 0.88, 28):
        pred = probs_tr >= th
        tp = float(np.sum(pred & (y > 0.5)))
        fp = float(np.sum(pred & (y <= 0.5)))
        fn = float(np.sum((~pred) & (y > 0.5)))
        f1 = (2.0 * tp) / max(1.0, 2.0 * tp + fp + fn)
        if f1 > best_f1:
            best_f1 = f1
            best_th = float(th)

    return Track1PyroNearModel(
        weights=w,
        bias=b,
        thresh=best_th,
        feat_mean=mu.astype(np.float32),
        feat_std=sd.astype(np.float32),
    )
