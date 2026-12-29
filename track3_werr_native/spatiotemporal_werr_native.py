"""Track 3: 100% Independent Pure WERR Native Constant-Storage (24B / 72B TMR) Spatiotemporal Wildfire Reflex.

Explicit Source Attribution:
    - [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 algorithmic core ONLY,
      DOI: 10.5281/zenodo.25570131; strictly excluding confidential TR 2026/016633 hardware claims):
        * Constant-Storage (O(1) / 24-Byte) Procedural Neural Synthesis (6 x int32 seed; 72 B TMR)
        * Vectorized bit-exact Q16.16 Complex Quadratic Boundary Dynamics (dM: z_{n+1} = z_n^2 + c)
        * Z/9Z Modular Residue Ring partition (I_3 = {0,3,6} nominal vs U(Z/9Z) = {1,2,4,5,7,8} reflex)
        * Biophysical Conductance-Based E/I Spatiotemporal Fire-Wave Propagation (downwind/uphill
          excitatory drive vs moisture/precipitation/cold-barrier GABAergic inhibition + 4-nbr refractory shield)
    - [NASA Space Apps 2026: OrbitalSAR Reflex]:
        * Standalone 24-byte <IffffBBH CRC-16 SEU-verified telemetry packet.

Strict Independence Guarantee:
    ZERO imports from `track1_joint_readable_physics` or `track2_hybrid_fusion`.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
from scipy.ndimage import gaussian_filter

FP_ONE = 65536
ESCAPE_LIMIT = 262144   # 4.0 in Q16.16
BOUND_TWO = 131072      # 2.0 in Q16.16
SEED_FORMAT = "<iiiiii"  # 6 x int32 = 24 bytes EXACTLY
SEED_BYTES = struct.calcsize(SEED_FORMAT)  # 24 B
TMR_BYTES = SEED_BYTES * 3                 # 72 B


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


def encode_wsts_seed_24b(a: int, b: int, c: int, d: int, e: int, f: int) -> bytes:
    return struct.pack(SEED_FORMAT, int(a), int(b), int(c), int(d), int(e), int(f))


def tmr_encode_72b(s24: bytes) -> bytes:
    return s24 + s24 + s24


def tmr_decode_72b(tmr72: bytes) -> Tuple[int, int, int, int, int, int]:
    a, b, c = tmr72[:24], tmr72[24:48], tmr72[48:72]
    voted = bytes((x & y) | (y & z) | (x & z) for x, y, z in zip(a, b, c))
    return struct.unpack(SEED_FORMAT, voted)


def encode_packet_24b(ts: int, cy: float, cx: float, area: float, conf: float, code: int, sev: int) -> bytes:
    body = struct.pack(
        "<IffffBB",
        int(ts) & 0xFFFFFFFF,
        float(cy),
        float(cx),
        float(area),
        float(conf),
        int(code),
        max(0, min(255, int(sev))),
    )
    crc16 = zlib.crc32(body) & 0xFFFF
    return body + struct.pack("<H", crc16)


def _norm_pos(x: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    a = np.nan_to_num(x.astype(np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    r = float(np.sqrt(np.mean(a * a)))
    if r < eps:
        return np.zeros_like(a)
    return np.clip(a / (r + eps), 0.0, 4.0)


def _biophysical_spatiotemporal_ei_maps(
    x_seq: np.ndarray,
    fire_tm1: np.ndarray,
    fire_t: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """[WerrSoma-Core] Pure biophysical E/I spatiotemporal fire-spread conductances (strictly gain-invariant)."""
    ft = np.clip(np.nan_to_num(fire_t.astype(np.float64), nan=0.0), 0.0, 1.0)
    fm = np.clip(np.nan_to_num(fire_tm1.astype(np.float64), nan=0.0), 0.0, 1.0)

    # 8-neighbor + Lag-1 refractory spike filter on active fire mask (kills isolated 1-px proton glitches!)
    nbr8_t = (
        np.roll(ft, -1, 0) + np.roll(ft, 1, 0) + np.roll(ft, -1, 1) + np.roll(ft, 1, 1)
        + np.roll(np.roll(ft, -1, 0), -1, 1) + np.roll(np.roll(ft, -1, 0), 1, 1)
        + np.roll(np.roll(ft, 1, 0), -1, 1) + np.roll(np.roll(ft, 1, 0), 1, 1)
    ) * 0.125
    fm_s = gaussian_filter(fm, sigma=1.2, mode="nearest")
    ft_ref = ft * np.tanh(np.maximum(nbr8_t, 0.5 * fm_s) / 0.10)

    # Multi-scale diffusive fire-front arrival wave + temporal expansion momentum
    w_near = gaussian_filter(ft_ref, sigma=1.2, mode="nearest")
    w_mid = gaussian_filter(ft_ref, sigma=3.0, mode="nearest")
    w_prev = gaussian_filter(fm, sigma=1.8, mode="nearest")
    momentum = np.maximum(w_near - 0.5 * w_prev, 0.0)

    # Excitatory Pathway A: Spatiotemporal thermal wave arrival + downwind/uphill directional bias
    curr = x_seq[1]
    gy = (np.roll(w_mid, -1, 0) - np.roll(w_mid, 1, 0)) * 0.5
    gx = (np.roll(w_mid, -1, 1) - np.roll(w_mid, 1, 1)) * 0.5
    gn = np.sqrt(gy * gy + gx * gx) + 1e-6

    # Pick surviving wind speed/dir (autonomous failover from observed ch6/7 to forecast ch18/19!)
    wspd = _norm_pos(curr[6])
    wdir_raw = curr[7]
    if float(np.mean(wspd)) < 1e-4:
        wspd = _norm_pos(curr[18])
        wdir_raw = curr[19]
    wrad = np.deg2rad(np.nan_to_num(wdir_raw.astype(np.float64), nan=0.0))
    downwind = np.maximum((-np.sin(wrad) * (-gx / gn) + np.cos(wrad) * (-gy / gn)) * wspd, 0.0)

    slope_s = np.sin(np.deg2rad(np.clip(np.nan_to_num(curr[12].astype(np.float64), nan=0.0), 0.0, 89.0)))
    arad = np.deg2rad(np.nan_to_num(curr[13].astype(np.float64), nan=0.0))
    uphill = np.maximum((-np.sin(arad) * (-gx / gn) + np.cos(arad) * (-gy / gn)) * slope_s, 0.0)

    e_wave = 1.6 * w_near + 0.9 * w_mid + 0.5 * momentum + 0.45 * (downwind + uphill) * (w_mid > 0.01)

    # Excitatory Pathway B: Gain-invariant dry fuel / thermal energy drive (ERC + NDVI/EVI2 + Tmax/F_Temp)
    erc = _norm_pos(curr[10])
    fuel = 0.5 * (_norm_pos(curr[3]) + _norm_pos(curr[4]))
    heat = _norm_pos(curr[9])
    if float(np.mean(heat)) < 1e-4:
        heat = _norm_pos(curr[20])
    e_fuel = (0.45 * erc + 0.35 * fuel + 0.20 * heat) * np.clip(w_mid * 4.0, 0.0, 1.0)

    # GABAergic Inhibitory Shunt: Atmospheric moisture (SpecHum/F_SpecHum + Precip/F_Precip) + cold unburned distance
    hum = _norm_pos(curr[11])
    if float(np.mean(hum)) < 1e-4:
        hum = _norm_pos(curr[21])
    prec = _norm_pos(curr[5])
    if float(np.mean(prec)) < 1e-4:
        prec = _norm_pos(curr[17])
    cold_barrier = np.clip(1.0 - w_mid * 3.0, 0.0, 1.0)
    g_inh = 0.35 + 0.55 * hum + 0.45 * prec + 1.25 * cold_barrier

    return e_wave, e_fuel, g_inh


@dataclass
class Track3WerrNativeWSTSModel:
    """100% Independent Pure WERR Native 24B Core / 72B TMR Spatiotemporal Wildfire Model."""

    tmr_seed_72b: bytes

    @property
    def core_storage_bytes(self) -> int:
        return SEED_BYTES  # 24 bytes

    @property
    def tmr_storage_bytes(self) -> int:
        return TMR_BYTES   # 72 bytes

    def predict_and_packetize(
        self,
        x_seq: np.ndarray,
        fire_tm1: np.ndarray,
        fire_t: np.ndarray,
        timestamp_s: int = 1767052800,
    ) -> Dict[str, object]:
        cx_b, cy_b, ww_q, wf_q, gi_q, th_q = tmr_decode_72b(self.tmr_seed_72b)
        e_wave, e_fuel, g_inh = _biophysical_spatiotemporal_ei_maps(x_seq, fire_tm1, fire_t)

        w_w = ww_q / float(FP_ONE)
        w_f = wf_q / float(FP_ONE)
        g_i = gi_q / float(FP_ONE)
        g_exc = np.maximum(0.0, w_w * e_wave + w_f * e_fuel)
        v_mem = g_exc / (0.25 + g_exc + g_i * g_inh)

        cx_q = cx_b + np.rint(v_mem * FP_ONE * 1.85).astype(np.int64)
        cy_q = cy_b + np.rint((e_wave - e_fuel) * FP_ONE * 0.20).astype(np.int64)
        esc, in_unit = q16_escape_quad_grid(cx_q, cy_q, max_iter=9)

        boundary_e = (9.0 - esc.astype(np.float64)) / 9.0
        z9_mult = np.where(in_unit, 1.0, 0.85)
        prob_map = np.clip(0.72 * v_mem + 0.28 * boundary_e * z9_mult, 0.0, 1.0).astype(np.float32)

        th = th_q / float(FP_ONE)
        alert_mask = prob_map >= th
        H, W = prob_map.shape
        area_frac = float(np.mean(alert_mask))
        if np.any(alert_mask):
            ys, xs = np.where(alert_mask)
            cy = float(np.mean(ys) / max(H - 1, 1))
            cx = float(np.mean(xs) / max(W - 1, 1))
            conf = float(np.max(prob_map))
            code = 4
        else:
            cy, cx, conf, code = 0.5, 0.5, float(np.max(prob_map)), 0
        sev = 0 if code == 0 else max(1, min(255, int(round(conf * 255.0))))
        pkt_24b = encode_packet_24b(timestamp_s, cy, cx, area_frac, conf, code, sev)
        return {
            "prob_map": prob_map,
            "thresh": th,
            "packet_24b": pkt_24b,
        }


def calibrate_track3_wsts_24b_seed(
    X_tr_seq: np.ndarray,
    F_tr_tm1: np.ndarray,
    F_tr_t: np.ndarray,
    Y_tr: np.ndarray,
    X_va_seq: np.ndarray,
    F_va_tm1: np.ndarray,
    F_va_t: np.ndarray,
    Y_va: np.ndarray,
) -> Track3WerrNativeWSTSModel:
    """Calibrate 6 Q16.16 integers (24 bytes total!) strictly on 2018+2019 train & 2020 val fires."""
    # Sample informative pixels on 2018+2019 train fires for fast biophysical E/I gain selection
    rng = np.random.default_rng(20261230)
    ew_l, ef_l, gi_l, y_l = [], [], [], []
    for i in range(0, len(X_tr_seq), max(1, len(X_tr_seq) // 60)):
        ew, ef, gi = _biophysical_spatiotemporal_ei_maps(X_tr_seq[i], F_tr_tm1[i], F_tr_t[i])
        ym = (Y_tr[i] > 0).ravel()
        pos = np.where(ym)[0]
        neg = np.where((~ym) & (ew.ravel() > 0.02))[0]
        if len(pos) == 0 or len(neg) == 0:
            continue
        p_s = rng.choice(pos, size=min(len(pos), 150), replace=False)
        n_s = rng.choice(neg, size=min(len(neg), 450), replace=False)
        sel = np.concatenate([p_s, n_s])
        ew_l.append(ew.ravel()[sel])
        ef_l.append(ef.ravel()[sel])
        gi_l.append(gi.ravel()[sel])
        y_l.append(ym[sel])

    ew_tr = np.concatenate(ew_l)
    ef_tr = np.concatenate(ef_l)
    gi_tr = np.concatenate(gi_l)
    y_tr_b = np.concatenate(y_l)

    def _fast_auc(yt: np.ndarray, ys: np.ndarray) -> float:
        np_c = int(np.sum(yt))
        nn_c = len(yt) - np_c
        if np_c == 0 or nn_c == 0:
            return 0.5
        order = np.argsort(ys, kind="mergesort")
        ranks = np.arange(1, len(ys) + 1, dtype=np.float64)
        return float((np.sum(ranks[yt[order]]) - np_c * (np_c + 1) / 2.0) / (np_c * nn_c))

    best_auc = -1.0
    best_p = (int(1.6 * FP_ONE), int(0.6 * FP_ONE), int(1.0 * FP_ONE))
    for ww_q in (int(0.8 * FP_ONE), int(1.6 * FP_ONE), int(2.6 * FP_ONE)):
        for wf_q in (int(0.2 * FP_ONE), int(0.6 * FP_ONE), int(1.4 * FP_ONE)):
            for gi_q in (int(0.5 * FP_ONE), int(1.1 * FP_ONE), int(2.0 * FP_ONE)):
                g_exc = np.maximum(0.0, (ww_q / FP_ONE) * ew_tr + (wf_q / FP_ONE) * ef_tr)
                v_m = g_exc / (0.25 + g_exc + (gi_q / FP_ONE) * gi_tr)
                auc = _fast_auc(y_tr_b, v_m)
                if auc > best_auc:
                    best_auc = auc
                    best_p = (ww_q, wf_q, gi_q)

    ww_q, wf_q, gi_q = best_p
    cy_base = int(0.05 * FP_ONE)

    # Calibrate cx_base & threshold strictly on 2020 validation fires
    val_ei = [_biophysical_spatiotemporal_ei_maps(X_va_seq[i], F_va_tm1[i], F_va_t[i]) for i in range(len(X_va_seq))]
    y_va_flat = (Y_va > 0).ravel()

    best_f1 = -1.0
    best_seed = encode_wsts_seed_24b(-int(0.25 * FP_ONE), cy_base, ww_q, wf_q, gi_q, int(0.45 * FP_ONE))
    for cx_b in (-int(0.40 * FP_ONE), -int(0.25 * FP_ONE), -int(0.10 * FP_ONE)):
        sc_list = []
        for ew, ef, gi in val_ei:
            g_exc = np.maximum(0.0, (ww_q / FP_ONE) * ew + (wf_q / FP_ONE) * ef)
            v_m = g_exc / (0.25 + g_exc + (gi_q / FP_ONE) * gi)
            cx_q = cx_b + np.rint(v_m * FP_ONE * 1.85).astype(np.int64)
            cy_q = cy_base + np.rint((ew - ef) * FP_ONE * 0.20).astype(np.int64)
            esc, in_u = q16_escape_quad_grid(cx_q, cy_q, max_iter=9)
            be = (9.0 - esc.astype(np.float64)) / 9.0
            sc_list.append(np.clip(0.72 * v_m + 0.28 * be * np.where(in_u, 1.0, 0.85), 0.0, 1.0).ravel())
        sc_va = np.concatenate(sc_list)
        for th in np.linspace(0.22, 0.82, 16):
            pred = sc_va >= th
            tp = int(np.sum(pred & y_va_flat))
            fp = int(np.sum(pred & (~y_va_flat)))
            fn = int(np.sum((~pred) & y_va_flat))
            f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
            if f1 > best_f1:
                best_f1 = f1
                best_seed = encode_wsts_seed_24b(cx_b, cy_base, ww_q, wf_q, gi_q, int(round(float(th) * FP_ONE)))

    return Track3WerrNativeWSTSModel(tmr_seed_72b=tmr_encode_72b(best_seed))
