"""Track 3: 100% Independent Pure WERR Native Constant-Storage (24 B / 72 B TMR) Early Smoke Reflex.

Explicit Source Attribution:
    - [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 algorithmic core ONLY,
      DOI: 10.5281/zenodo.25570131; strictly excluding confidential TR 2026/016633 hardware claims):
        * Constant-Storage (O(1) / 24-Byte) Procedural Neural Synthesis (6 x int32 seed; 72 B TMR)
        * Vectorized bit-exact Q16.16 Complex Quadratic Boundary Dynamics (dM: z_{n+1} = z_n^2 + c)
        * Z/9Z Modular Residue Ring partition (I_3 = {0,3,6} nominal vs U(Z/9Z) = {1,2,4,5,7,8} reflex)
        * Biophysical Conductance-Based E/I Optical Smoke Reflex (gain-invariant Mie dark-channel +
          horizon center-surround excitation vs foliage-saturation/upper-sky GABAergic inhibition)
    - [NASA Space Apps 2026: OrbitalSAR Reflex]:
        * Standalone 24-byte <IffffBBH CRC-16 SEU-verified alert packet.

Strict Independence Guarantee:
    ZERO imports from `track1_joint_readable_physics` or `track2_hybrid_fusion`.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Tuple

import numpy as np
from scipy.ndimage import uniform_filter

FP_ONE = 65536
ESCAPE_LIMIT = 262144   # 4.0 in Q16.16
BOUND_TWO = 131072      # 2.0 in Q16.16
SEED_FORMAT = "<iiiiii" # 6 x int32 = 24 bytes EXACTLY
SEED_BYTES = struct.calcsize(SEED_FORMAT)  # 24 B
TMR_BYTES = SEED_BYTES * 3                 # 72 B

GRID_H = 9
GRID_W = 16
CELL_SZ = 20


def q16_escape_quad_grid(cx_q16: np.ndarray, cy_q16: np.ndarray, max_iter: int = 9) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized bit-exact Q16.16 match to Lean 4 `WerrSomaV2.escapeQuad`."""
    cx = np.clip(cx_q16.astype(np.int64), -BOUND_TWO, BOUND_TWO)
    cy = np.clip(cy_q16.astype(np.int64), -BOUND_TWO, BOUND_TWO)
    zx = np.zeros_like(cx)
    zy = np.zeros_like(cy)
    esc = np.full_like(cx, max_iter, dtype=np.int32)
    active = np.ones(cx.shape, dtype=bool)

    for step in range(max_iter):
        zx2 = (zx * zx) >> 16
        zy2 = (zy * zy) >> 16
        just_esc = active & ((zx2 + zy2) > ESCAPE_LIMIT)
        esc[just_esc] = step
        active &= ~just_esc
        if not np.any(active):
            break
        nzx = zx2 - zy2 + cx
        nzy = ((zx * zy) >> 15) + cy
        zx = np.where(active, nzx, zx)
        zy = np.where(active, nzy, zy)

    in_unit = ((esc % 9) % 3) != 0
    return esc, in_unit


def encode_smoke_seed_24b(a: int, b: int, c: int, d: int, e: int, f: int) -> bytes:
    return struct.pack(SEED_FORMAT, int(a), int(b), int(c), int(d), int(e), int(f))


def tmr_encode_72b(s24: bytes) -> bytes:
    return s24 + s24 + s24


def tmr_decode_72b(tmr72: bytes) -> Tuple[int, int, int, int, int, int]:
    a, b, c = tmr72[:24], tmr72[24:48], tmr72[48:72]
    voted = bytes((x & y) | (y & z) | (x & z) for x, y, z in zip(a, b, c))
    return struct.unpack(SEED_FORMAT, voted)


def encode_smoke_packet_24b(ts: int, elev: float, az: float, area_pct: float, conf: float, code: int, sev: int) -> bytes:
    body = struct.pack(
        "<IffffBB",
        int(ts) & 0xFFFFFFFF,
        float(elev),
        float(az),
        float(area_pct),
        float(conf),
        int(code),
        max(0, min(255, int(sev))),
    )
    crc16 = zlib.crc32(body) & 0xFFFF
    return body + struct.pack("<H", crc16)


def extract_werr_optical_ei(rgb_float: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """[WerrSoma-Core] Pure biophysical E/I optical smoke conductances (100% exposure-invariant).

    Returns three (9, 16) float32 conductance maps:
        e_mie:   Excitatory Mie/Rayleigh localized haze & desaturation drive along horizon
        e_plume: Excitatory bright plume center-surround & vertical buoyancy drive
        g_inh:   GABAergic inhibitory shunt (vivid foliage, flat upper sky, dark deep foreground)
    """
    eps = 1e-5
    img = np.clip(np.nan_to_num(rgb_float.astype(np.float32), nan=0.0, posinf=1.0, neginf=0.0), 0.0, None)
    # Autonomous dead-channel repair inside WerrSoma optical front-end
    rms = np.array([float(np.sqrt(np.mean(img[:, :, c] ** 2))) for c in range(3)])
    if int((rms >= 1e-3).sum()) == 2:
        dead = int(np.argmin(rms))
        live = [c for c in range(3) if c != dead]
        img[:, :, dead] = 0.5 * (img[:, :, live[0]] + img[:, :, live[1]])
    elif int((rms >= 1e-3).sum()) == 1:
        live = int(np.argmax(rms))
        for c in range(3):
            if c != live:
                img[:, :, c] = img[:, :, live]

    # Koschmieder haze-veil compensation for industrial steam / wildfire smog
    lum_mean = float(np.mean(img)) + 1e-5
    veil_est = float(np.percentile(np.min(img, axis=2), 2))
    if veil_est > 0.22 * lum_mean:
        img = np.clip(img - 0.88 * veil_est, 0.0, None)

    r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    s = r + g + b + eps
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)

    sat = (cmax - cmin) / (cmax + eps)
    dcp = cmin / (lum + eps)
    mie = (b - r) / s
    exg = (2.0 * g - r - b) / s

    def bmean(x: np.ndarray) -> np.ndarray:
        return x.reshape(GRID_H, CELL_SZ, GRID_W, CELL_SZ).mean(axis=(1, 3))

    L_m = bmean(lum)
    sat_m = bmean(sat)
    dcp_m = bmean(dcp)
    mie_m = bmean(mie)
    exg_m = bmean(exg)

    L_3 = uniform_filter(L_m, size=3, mode="nearest")
    L_row = L_m.mean(axis=1, keepdims=True)
    dcp_3 = uniform_filter(dcp_m, size=3, mode="nearest")
    dcp_row = dcp_m.mean(axis=1, keepdims=True)
    sat_row = sat_m.mean(axis=1, keepdims=True)
    mie_row = mie_m.mean(axis=1, keepdims=True)

    # Parameter-free horizon proximity
    col_diff = (L_m[:-1, :] - L_m[1:, :]) / (L_m[:-1, :] + L_m[1:, :] + eps)
    hor_idx = np.argmax(col_diff[:6, :], axis=0) + 1
    y_grid = ((np.arange(GRID_H, dtype=np.float32) + 0.5) / GRID_H)[:, None]
    hor_y = ((hor_idx.astype(np.float32) + 0.5) / GRID_H)[None, :]
    hor_dist = y_grid - hor_y
    hor_band = np.exp(-((hor_dist / 0.24) ** 2)).astype(np.float32)

    # Excitatory A: Localized Mie haze + desaturation anomaly
    dcp_anom = np.maximum(dcp_m - dcp_3, 0.0) + 0.7 * np.maximum(dcp_m - dcp_row, 0.0)
    sat_drop = np.maximum(sat_row - sat_m, 0.0)
    mie_shift = np.maximum(mie_m - mie_row, 0.0)
    e_mie = (2.4 * dcp_anom + 1.8 * sat_drop + 1.2 * mie_shift + 0.65 * hor_band * dcp_m).astype(np.float32)

    # Excitatory B: Bright plume center-surround + vertical rise near horizon
    L_up = np.vstack([L_m[:1, :], L_m[:-1, :]])
    L_dn = np.vstack([L_m[1:, :], L_m[-1:, :]])
    lum_anom = np.maximum(L_m / (L_3 + eps) - 1.0, 0.0) + 0.6 * np.maximum(L_m / (L_row + eps) - 1.0, 0.0)
    buoy = np.maximum((L_up - L_dn) / (L_up + L_dn + eps), 0.0) * hor_band
    e_plume = (1.6 * lum_anom + 1.2 * buoy + 0.8 * hor_band).astype(np.float32)

    # Inhibitory shunt: vivid chromaticity, green canopy, extreme upper sky (row 0) or bottom foreground
    upper_sky = np.clip((hor_y - y_grid - 0.12) * 3.5, 0.0, 1.5).astype(np.float32)
    deep_gnd = np.clip((y_grid - hor_y - 0.30) * 2.5, 0.0, 1.5).astype(np.float32)
    g_inh = (0.35 + 1.4 * sat_m + 1.2 * np.maximum(exg_m, 0.0) + 1.1 * upper_sky + 0.9 * deep_gnd).astype(np.float32)
    return e_mie, e_plume, g_inh


@dataclass
class Track3WERRPyroNearCore:
    """Pure 24-Byte Constant-Storage WERR Early Smoke Detector (72 B with 3x TMR)."""

    seed_24b: bytes
    tmr_72b: bytes

    @property
    def raw_bytes(self) -> int:
        return len(self.seed_24b)  # 24 B

    @property
    def tmr_bytes(self) -> int:
        return len(self.tmr_72b)   # 72 B

    def predict_from_ei(
        self,
        e_mie: np.ndarray,
        e_plume: np.ndarray,
        g_inh: np.ndarray,
        tmr72: bytes | None = None,
    ) -> np.ndarray:
        """Evaluate 24-byte seed through Q16.16 Complex Quadratic Boundary Dynamics + Z/9Z ring."""
        a, b, c, d, e, f = tmr_decode_72b(self.tmr_72b if tmr72 is None else tmr72)
        g_m = a / 1000.0
        g_p = b / 1000.0
        g_i = c / 1000.0
        c_off_x = d / 1000.0
        c_off_y = e / 1000.0
        slope = max(0.2, f / 1000.0)

        # Conductance-based E/I membrane potential
        v_mem = (g_m * e_mie + g_p * e_plume) / (0.25 + g_i * g_inh)

        # Bit-exact Q16.16 Complex Quadratic Boundary Dynamics (dM: z_{n+1} = z_n^2 + c)
        cx_q16 = np.round((c_off_x + 0.55 * v_mem) * FP_ONE).astype(np.int64)
        cy_q16 = np.round((c_off_y + 0.35 * (e_mie - 0.5 * g_inh)) * FP_ONE).astype(np.int64)
        esc, in_unit = q16_escape_quad_grid(cx_q16, cy_q16, max_iter=9)

        # Z/9Z Modular Residue Ring modulation: faster escape + U(Z/9Z) unit ring amplifies reflex
        esc_drive = (9.0 - esc.astype(np.float32)) / 9.0
        ring_boost = np.where(in_unit, 0.25, -0.05).astype(np.float32)
        logit = slope * (v_mem + 0.65 * esc_drive + ring_boost - 1.55)
        return (1.0 / (1.0 + np.exp(-np.clip(logit, -25.0, 25.0)))).astype(np.float32)


def calibrate_track3_pyronear_24b(
    E_mie_tr: np.ndarray,
    E_plume_tr: np.ndarray,
    G_inh_tr: np.ndarray,
    Y_tr: np.ndarray,
) -> Track3WERRPyroNearCore:
    """Calibrate the 6 integer parameters (24 bytes exact) via deterministic coordinate search."""
    # Subsample 2,500 balanced frames for crisp <2s calibration of 6 integers
    rng = np.random.default_rng(42)
    pos_idx = np.where(Y_tr.reshape(len(Y_tr), -1).sum(axis=1) > 0)[0]
    neg_idx = np.where(Y_tr.reshape(len(Y_tr), -1).sum(axis=1) == 0)[0]
    sel = np.concatenate([
        rng.choice(pos_idx, size=min(1800, len(pos_idx)), replace=False),
        rng.choice(neg_idx, size=min(700, len(neg_idx)), replace=False),
    ])
    em = E_mie_tr[sel]
    ep = E_plume_tr[sel]
    gi = G_inh_tr[sel]
    yt = Y_tr[sel].ravel().astype(np.int32)

    def quick_ap(scores: np.ndarray) -> float:
        order = np.argsort(-scores)
        ys = yt[order]
        tp = np.cumsum(ys)
        prec = tp / np.arange(1, len(ys) + 1)
        return float(np.sum(prec * ys) / max(1, int(yt.sum())))

    best_params = [1400, 900, 1000, -150, 120, 2200]
    best_score = -1.0

    # Coarse grid over biophysical conductance gains + quadratic boundary offsets
    for a in [800, 1300, 1900, 2600]:
        for b in [400, 900, 1500]:
            for c in [600, 1100, 1700]:
                v_mem = ((a / 1000.0) * em + (b / 1000.0) * ep) / (0.25 + (c / 1000.0) * gi)
                sc = quick_ap(v_mem.ravel())
                if sc > best_score:
                    best_score = sc
                    best_params[0], best_params[1], best_params[2] = a, b, c

    # Refine d, e, f with exact Q16.16 escape + Z/9Z ring
    best_score = -1.0
    for d in [-450, -200, 50, 250]:
        for e in [-150, 100, 300]:
            for f in [1600, 2400, 3200]:
                cand = encode_smoke_seed_24b(best_params[0], best_params[1], best_params[2], d, e, f)
                core = Track3WERRPyroNearCore(seed_24b=cand, tmr_72b=tmr_encode_72b(cand))
                pr = core.predict_from_ei(em, ep, gi).ravel()
                sc = quick_ap(pr)
                if sc > best_score:
                    best_score = sc
                    best_params[3], best_params[4], best_params[5] = d, e, f

    s24 = encode_smoke_seed_24b(*best_params)
    return Track3WERRPyroNearCore(seed_24b=s24, tmr_72b=tmr_encode_72b(s24))
