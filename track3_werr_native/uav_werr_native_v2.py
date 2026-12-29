"""Track 3 v2: Per-Group Scale-Normalized Pure WERR Native (24B Core / 72B TMR) UAV Reflex.

Explicit Source Attribution:
    - [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 algorithmic core ONLY,
      DOI: 10.5281/zenodo.25570131; zero confidential TR 2026/016633 hardware details):
        * Constant-Storage (O(1) / 24-Byte) Procedural Neural Synthesis (6 x int32 seed; 72 B TMR)
        * Bit-exact Q16.16 Complex Quadratic Boundary Dynamics (dM) + Z/9Z Modular Residue Ring
        * Biophysical Conductance-Based E/I GABAergic Homeostasis + 3-tap Refractory Consensus
        * Sprint 3 Upgrade: Per-Group Surviving-Channel RMS Normalization (prevents heterogeneous
          sensor units such as 16-bit PWM counts vs 1g IMU accel from distorting bus scale under
          unconstrained 50% channel dropout, while keeping ZERO Track 1 imports and exact 24B size!)
    - [NASA Space Apps 2026: OrbitalSAR Reflex]:
        * Standalone 24-byte <IffffBBH CRC-16 SEU-verified telemetry framing.

Strict Independence Guarantee:
    ZERO imports from `track1_joint_readable_physics` or `track2_hybrid_fusion`.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

FP_ONE = 65536
ESCAPE_LIMIT = 262144
BOUND_TWO = 131072
SEED_FORMAT = "<iiiiii"
SEED_SIZE_BYTES = struct.calcsize(SEED_FORMAT)  # 24 bytes
TMR_SEED_BYTES = SEED_SIZE_BYTES * 3            # 72 bytes


def q16_escape_quad_scalar(cx_q16: int, cy_q16: int, max_iter: int = 9) -> Tuple[int, bool]:
    """Bit-exact scalar match to Lean 4 `WerrSomaV2.escapeQuad`."""
    cx = max(-BOUND_TWO, min(BOUND_TWO, int(cx_q16)))
    cy = max(-BOUND_TWO, min(BOUND_TWO, int(cy_q16)))
    zx = 0
    zy = 0
    for step in range(max_iter):
        zx2 = (zx * zx) >> 16
        zy2 = (zy * zy) >> 16
        if zx2 + zy2 > ESCAPE_LIMIT:
            return step, ((step % 9) % 3) != 0
        nzx = zx2 - zy2 + cx
        nzy = ((zx * zy) >> 15) + cy
        zx, zy = nzx, nzy
    return max_iter, ((max_iter % 9) % 3) != 0


def encode_seed_24b(a: int, b: int, c: int, d: int, e: int, f: int) -> bytes:
    return struct.pack(SEED_FORMAT, int(a), int(b), int(c), int(d), int(e), int(f))


def tmr_encode_72b(seed_24b: bytes) -> bytes:
    return seed_24b + seed_24b + seed_24b


def tmr_decode_72b(tmr_72b: bytes) -> Tuple[int, int, int, int, int, int]:
    a, b, c = tmr_72b[:24], tmr_72b[24:48], tmr_72b[48:72]
    restored = bytes((x & y) | (y & z) | (x & z) for x, y, z in zip(a, b, c))
    return struct.unpack(SEED_FORMAT, restored)


def encode_packet_24b(
    timestamp_s: int, dead_frac: float, v_mem: float, b_e: float, conf: float, code: int, sev: int
) -> bytes:
    body = struct.pack(
        "<IffffBB",
        int(timestamp_s) & 0xFFFFFFFF,
        float(dead_frac),
        float(v_mem),
        float(b_e),
        float(conf),
        int(code),
        max(0, min(255, int(sev))),
    )
    crc16 = zlib.crc32(body) & 0xFFFF
    return body + struct.pack("<H", crc16)


def _refractory_median_3(x: np.ndarray) -> np.ndarray:
    prev = np.roll(x, 1, axis=-1)
    nxt = np.roll(x, -1, axis=-1)
    prev[:, 0] = x[:, 0]
    nxt[:, -1] = x[:, -1]
    mn = np.minimum(np.minimum(prev, x), nxt)
    mx = np.maximum(np.maximum(prev, x), nxt)
    return prev + x + nxt - mn - mx


def werrsoma_uav_v2_pergroup_ei(
    win: np.ndarray,
    group_slices: Dict[str, List[int]],
    eps: float = 1e-6,
) -> Tuple[float, float, float, int]:
    """[WerrSoma-Core v2] Per-group unit-agnostic E/I conductance encoding.

    Each physical sensor group (gyro, accel, vel, est_acc, ctrl, innov) is normalized
    strictly within its own surviving channels, eliminating heterogeneous unit distortion
    (e.g., 16-bit PWM vs 1g IMU) under unconstrained 50% channel dropout while maintaining
    exact 0.2x-5.0x multiplicative scale invariance.
    """
    x_raw = np.asarray(win, dtype=np.float64)
    C, W = x_raw.shape
    x = _refractory_median_3(x_raw)

    rms = np.sqrt(np.mean(x * x, axis=-1))
    alive = rms >= 1e-6
    n_dead = int(np.sum(~alive))
    if not np.any(alive):
        return 0.0, 0.0, 1.0, n_dead

    half = W // 2
    grp_rough = []
    grp_burst = []
    grp_crest = []
    grp_drift = []
    grp_smooth = []
    grp_rms_means: Dict[str, float] = {}
    grp_rms_max: Dict[str, float] = {}
    grp_crest_map: Dict[str, float] = {}
    grp_drift_map: Dict[str, float] = {}

    for gname, idxs in group_slices.items():
        g_alive = [i for i in idxs if i < C and alive[i]]
        if not g_alive:
            continue
        xg = x[g_alive]
        rg = rms[g_alive]
        grp_rms_means[gname] = float(np.mean(rg))
        grp_rms_max[gname] = float(np.max(rg))

        # Per-channel dimensionless normalized trajectory (cancels both per-unit scale and global gain g!)
        xn = xg / (rg[:, None] + eps)
        dx = np.diff(xn, axis=-1)
        # Refractory derivative persistence (multi-step anomalies survive; noise cancels)
        dx_p = float(np.mean(np.sqrt(np.maximum(dx[:, :-1] * dx[:, 1:], 0.0))))
        # Tail burst fraction above 2.2x channel RMS + smooth dimensionless crest factor
        max_abs_ch = np.max(np.abs(xn), axis=-1)
        t_b = float(np.mean(max_abs_ch > 2.2))
        c_f = float(np.mean(np.maximum(0.0, max_abs_ch - 1.2)))
        # Per-channel temporal energy drift (dimensionless log ratio of 2nd half vs 1st half RMS!)
        e1 = np.sqrt(np.mean(xg[:, :half] ** 2, axis=-1)) + eps
        e2 = np.sqrt(np.mean(xg[:, half:] ** 2, axis=-1)) + eps
        h_d = float(np.mean(np.abs(np.log(e2 / e1))))
        # Smooth lag-1 autocorrelation (steady flight coherence -> GABAergic inhibition)
        xz = xn - np.mean(xn, axis=-1, keepdims=True)
        vz = np.mean(xz * xz, axis=-1) + eps
        ac1 = float(np.mean(np.clip(np.mean(xz[:, :-1] * xz[:, 1:], axis=-1) / vz, 0.0, 1.0)))

        grp_rough.append(dx_p)
        grp_burst.append(t_b)
        grp_crest.append(c_f)
        grp_drift.append(h_d)
        grp_smooth.append(ac1)
        grp_crest_map[gname] = c_f
        grp_drift_map[gname] = h_d

    if not grp_rough:
        return 0.0, 0.0, 1.0, n_dead

    # Physically matched angular-to-inertial agitation ratio (gyro/accel, strictly gain-invariant!)
    if "gyro" in grp_rms_means and "accel" in grp_rms_means:
        ga_ag = float(np.log1p(grp_rms_means["gyro"] / (grp_rms_means["accel"] + eps)))
    else:
        ga_ag = 0.0

    # Excitatory Pathway A: Estimator/Innovation drive without mixed-unit intra-group distortion
    if "innov" in grp_rms_max and "accel" in grp_rms_means:
        in_acc_ratio = float(grp_rms_max["innov"] / (grp_rms_means["accel"] + eps))
        e_innov = float(0.65 * np.log1p(in_acc_ratio) + 0.35 * (grp_crest_map["innov"] + grp_drift_map["innov"]))
    elif "innov" in grp_crest_map:
        e_innov = float(grp_crest_map["innov"] + grp_drift_map["innov"])
    else:
        # Innovation group wiped out -> smooth dimensionless fallback via gyro agitation + crest/drift
        e_innov = float(0.65 * ga_ag + 0.35 * (float(np.mean(grp_crest)) + float(np.mean(grp_drift))))

    # Excitatory Pathway B: Per-group unit-agnostic kinematic roughness + burst + temporal drift + gyro/accel agitation
    e_kin = float(
        1.4 * float(np.mean(grp_rough))
        + 0.8 * float(np.mean(grp_burst))
        + 1.0 * float(np.mean(grp_drift))
        + 0.4 * float(np.max(grp_rough))
        + 0.6 * ga_ag
    )

    # GABAergic Inhibitory Shunt: Per-group smooth temporal coherence
    g_inh = float(0.45 + 0.85 * float(np.mean(grp_smooth)) + 0.35 * float(np.min(grp_smooth)))
    return e_innov, e_kin, g_inh, n_dead


@dataclass
class Track3WerrNativeUAVv2Model:
    """Track 3 v2: 100% Independent Per-Group WerrSoma-Core (24B Core / 72B TMR)."""

    tmr_seed_72b: bytes
    group_slices: Dict[str, List[int]]

    @property
    def core_storage_bytes(self) -> int:
        return SEED_SIZE_BYTES  # 24 bytes

    @property
    def tmr_storage_bytes(self) -> int:
        return TMR_SEED_BYTES   # 72 bytes

    def _unpack_seed(self) -> Tuple[int, int, int, int, int, int]:
        return tmr_decode_72b(self.tmr_seed_72b)

    def predict_and_packetize(self, win: np.ndarray, timestamp_s: int = 1766966400) -> Dict[str, object]:
        cx_b, cy_b, wi_q, wk_q, gi_q, th_q = self._unpack_seed()
        e_in, e_kin, g_inh, n_dead = werrsoma_uav_v2_pergroup_ei(win, self.group_slices)

        w_i = wi_q / float(FP_ONE)
        w_k = wk_q / float(FP_ONE)
        g_i = gi_q / float(FP_ONE)
        g_exc = max(0.0, w_i * e_in + w_k * e_kin)
        v_mem = g_exc / (0.30 + g_exc + g_i * g_inh)

        cx_q = cx_b + int(round(v_mem * FP_ONE * 1.90))
        cy_q = cy_b + int(round((e_in - e_kin) * FP_ONE * 0.25))
        esc_step, in_unit = q16_escape_quad_scalar(cx_q, cy_q, max_iter=9)

        boundary_e = (9.0 - float(esc_step)) / 9.0
        score = float(min(1.0, max(0.0, 0.70 * v_mem + 0.30 * boundary_e * (1.0 if in_unit else 0.85))))

        th = th_q / float(FP_ONE)
        is_alert = score >= th
        code = 0 if not is_alert else (6 if n_dead > 0 else 4)
        sev = 0 if not is_alert else max(1, min(255, int(round(score * 255.0))))
        pkt = encode_packet_24b(timestamp_s, float(n_dead / max(win.shape[0], 1)), v_mem, boundary_e, score, code, sev)
        return {
            "prob": score,
            "is_alert": is_alert,
            "n_dead_channels": n_dead,
            "esc_step": esc_step,
            "z9_in_unit_group": in_unit,
            "packet_24b": pkt,
        }


def calibrate_track3_uav_v2_seed(
    train_wins: np.ndarray,
    y_tr: np.ndarray,
    val_wins: np.ndarray,
    y_val: np.ndarray,
    group_slices: Dict[str, List[int]],
) -> Track3WerrNativeUAVv2Model:
    """Calibrate 6 Q16.16 integers (24 B total!) strictly on train/val flights."""
    ei_tr = np.array([werrsoma_uav_v2_pergroup_ei(w, group_slices)[:3] for w in train_wins], dtype=np.float64)
    ei_val = np.array([werrsoma_uav_v2_pergroup_ei(w, group_slices)[:3] for w in val_wins], dtype=np.float64)
    y_tr_b = y_tr > 0.5
    y_val_b = y_val > 0.5

    def _fast_auc(yt: np.ndarray, ys: np.ndarray) -> float:
        np_c = int(np.sum(yt))
        nn_c = len(yt) - np_c
        if np_c == 0 or nn_c == 0:
            return 0.5
        order = np.argsort(ys, kind="mergesort")
        ranks = np.arange(1, len(ys) + 1, dtype=np.float64)
        return float((np.sum(ranks[yt[order]]) - np_c * (np_c + 1) / 2.0) / (np_c * nn_c))

    cx_grid = (-int(0.45 * FP_ONE), -int(0.25 * FP_ONE), -int(0.10 * FP_ONE))
    wi_grid = (int(0.10 * FP_ONE), int(0.50 * FP_ONE), int(1.20 * FP_ONE), int(2.20 * FP_ONE))
    wk_grid = (int(0.20 * FP_ONE), int(0.80 * FP_ONE), int(1.60 * FP_ONE), int(2.60 * FP_ONE))
    gi_grid = (int(0.40 * FP_ONE), int(1.10 * FP_ONE), int(2.00 * FP_ONE))
    cy_base = int(0.06 * FP_ONE)

    best_auc = -1.0
    best_p = (wi_grid[1], wk_grid[1], gi_grid[1])
    for wi_q in wi_grid:
        for wk_q in wk_grid:
            for gi_q in gi_grid:
                w_i, w_k, g_i = wi_q / float(FP_ONE), wk_q / float(FP_ONE), gi_q / float(FP_ONE)
                g_exc = np.maximum(0.0, w_i * ei_tr[:, 0] + w_k * ei_tr[:, 1])
                v_mem = g_exc / (0.30 + g_exc + g_i * ei_tr[:, 2])
                auc = _fast_auc(y_tr_b, v_mem)
                if auc > best_auc:
                    best_auc = auc
                    best_p = (wi_q, wk_q, gi_q)

    wi_q, wk_q, gi_q = best_p
    w_i, w_k, g_i = wi_q / float(FP_ONE), wk_q / float(FP_ONE), gi_q / float(FP_ONE)
    best_val_f1 = -1.0
    best_seed = None
    for cx_b in cx_grid:
        sc = np.zeros(len(val_wins), dtype=np.float64)
        for i in range(len(val_wins)):
            e_in, e_kin, g_inh = ei_val[i]
            g_exc = max(0.0, w_i * e_in + w_k * e_kin)
            v_mem = g_exc / (0.30 + g_exc + g_i * g_inh)
            cx_q = cx_b + int(round(v_mem * FP_ONE * 1.90))
            cy_q = cy_base + int(round((e_in - e_kin) * FP_ONE * 0.25))
            esc_s, in_u = q16_escape_quad_scalar(cx_q, cy_q, max_iter=9)
            b_e = (9.0 - float(esc_s)) / 9.0
            sc[i] = min(1.0, max(0.0, 0.70 * v_mem + 0.30 * b_e * (1.0 if in_u else 0.85)))
        # Calibrate threshold strictly over empirical validation quantiles (prevents zero-alert collapse)
        cand_ths = np.unique(np.concatenate([
            np.linspace(0.20, 0.92, 37),
            np.quantile(sc, np.linspace(0.50, 0.98, 49)),
        ]))
        for th in cand_ths:
            pred = sc >= th
            tp = int(np.sum(pred & y_val_b))
            fp = int(np.sum(pred & (~y_val_b)))
            fn = int(np.sum((~pred) & y_val_b))
            f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
            if f1 > best_val_f1:
                best_val_f1 = f1
                best_seed = encode_seed_24b(cx_b, cy_base, wi_q, wk_q, gi_q, int(round(float(th) * FP_ONE)))

    return Track3WerrNativeUAVv2Model(tmr_seed_72b=tmr_encode_72b(best_seed), group_slices=group_slices)
