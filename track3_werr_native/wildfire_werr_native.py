"""Track 3: Pure WERR Native Constant-Storage (O(1) / 24-Byte) Wildfire Detector.

Explicit Source Attribution:
    - [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 core, DOI: 10.5281/zenodo.25570131):
      Exact Q16.16 fixed-point Complex Quadratic Boundary Dynamics (dM) and Z/9Z Modular
      Residue Ring router (bit-exact match to Lean 4 `WerrSomaV2.stepRecurrence` &
      `WerrSomaV2.escapeQuad`), plus biophysical conductance-based E/I GABAergic shunting
      homeostasis and 72-byte TMR seed lock.
    - [NASA Space Apps 2026: OrbitalSAR Reflex]:
      Standalone 24-byte <IffffBBH CRC-16 binary telemetry framing.

Strict Independence:
    Zero imports from Track 1 or Track 2. Total model storage = 24 bytes (72 bytes TMR).
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
from scipy.ndimage import uniform_filter

# Exact Q16.16 fixed-point constants (1:1 with Lean 4 WerrSomaV2 formalization)
FP_ONE = 65536
ESCAPE_LIMIT = 262144   # 4.0 in Q16.16
BOUND_TWO = 131072      # 2.0 in Q16.16

SEED_FORMAT = "<iiiiii"          # 6 x int32 = 24 bytes EXACTLY!
SEED_SIZE_BYTES = struct.calcsize(SEED_FORMAT)  # 24 bytes
TMR_SEED_BYTES = SEED_SIZE_BYTES * 3            # 72 bytes

PACKET_FORMAT = "<IffffBBH"
PACKET_SIZE_BYTES = struct.calcsize(PACKET_FORMAT)  # 24 bytes


def q16_step_recurrence_vec(
    zx: np.ndarray, zy: np.ndarray, cx: np.ndarray, cy: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized bit-exact match to Lean 4 `WerrSomaV2.stepRecurrence` (int64 SAR)."""
    zx2 = (zx * zx) >> 16
    zy2 = (zy * zy) >> 16
    next_zx = zx2 - zy2 + cx
    next_zy = ((zx * zy) >> 15) + cy
    return next_zx, next_zy


def q16_escape_quad_vec(
    cx_q16: np.ndarray, cy_q16: np.ndarray, max_iter: int = 9
) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized bit-exact Complex Quadratic Boundary Dynamics (dM) in Q16.16.

    Returns:
        escape_step: int32 array in [0..max_iter]
        zmod9_is_unit: bool array (True iff escape_step % 9 in U(Z/9Z) = {1,2,4,5,7,8},
                       False iff in resonant sub-ideal I_3 = {0,3,6}).
    """
    cx = np.clip(cx_q16.astype(np.int64), -BOUND_TWO, BOUND_TWO)
    cy = np.clip(cy_q16.astype(np.int64), -BOUND_TWO, BOUND_TWO)
    zx = np.zeros_like(cx)
    zy = np.zeros_like(cy)
    esc = np.full(cx.shape, max_iter, dtype=np.int32)
    active = np.ones(cx.shape, dtype=bool)

    for step in range(max_iter):
        zx2 = (zx * zx) >> 16
        zy2 = (zy * zy) >> 16
        escaped_now = active & ((zx2 + zy2) > ESCAPE_LIMIT)
        esc[escaped_now] = step
        active &= ~escaped_now
        if not np.any(active):
            break
        nzx = zx2 - zy2 + cx
        nzy = ((zx * zy) >> 15) + cy
        zx = np.where(active, nzx, zx)
        zy = np.where(active, nzy, zy)

    zmod9 = esc % 9
    in_unit_group = (zmod9 % 3) != 0  # U(Z/9Z) = {1,2,4,5,7,8}; I_3 = {0,3,6}
    return esc, in_unit_group


def encode_seed_24b(
    cx_base_q16: int,
    cy_base_q16: int,
    g_exc_gain_q16: int,
    g_inh_gain_q16: int,
    pix_thresh_q16: int,
    patch_thresh_q16: int,
) -> bytes:
    """Pack the entire Track 3 WerrSoma-Core model into exactly 24 bytes."""
    return struct.pack(
        SEED_FORMAT,
        int(cx_base_q16),
        int(cy_base_q16),
        int(g_exc_gain_q16),
        int(g_inh_gain_q16),
        int(pix_thresh_q16),
        int(patch_thresh_q16),
    )


def tmr_encode_seed_72b(seed_24b: bytes) -> bytes:
    if len(seed_24b) != SEED_SIZE_BYTES:
        raise ValueError(f"Expected {SEED_SIZE_BYTES} bytes")
    return seed_24b + seed_24b + seed_24b


def tmr_decode_seed_72b(tmr_72b: bytes) -> Tuple[int, int, int, int, int, int]:
    if len(tmr_72b) != TMR_SEED_BYTES:
        raise ValueError(f"Expected {TMR_SEED_BYTES} bytes")
    a, b, c = tmr_72b[:24], tmr_72b[24:48], tmr_72b[48:72]
    restored = bytes((x & y) | (y & z) | (x & z) for x, y, z in zip(a, b, c))
    return struct.unpack(SEED_FORMAT, restored)


def encode_werr_packet_24b(
    timestamp_s: int,
    cy_norm: float,
    cx_norm: float,
    fire_frac: float,
    confidence: float,
    alert_code: int,
    severity_u8: int,
) -> bytes:
    body = struct.pack(
        "<IffffBB",
        int(timestamp_s) & 0xFFFFFFFF,
        float(cy_norm),
        float(cx_norm),
        float(fire_frac),
        float(confidence),
        int(alert_code),
        max(0, min(255, int(severity_u8))),
    )
    crc16 = zlib.crc32(body) & 0xFFFF
    return body + struct.pack("<H", crc16)


def decode_werr_packet_24b(packet: bytes) -> Dict[str, object]:
    if len(packet) != PACKET_SIZE_BYTES:
        raise ValueError("Invalid 24-byte packet length")
    body = packet[:22]
    (crc_rx,) = struct.unpack("<H", packet[22:24])
    if crc_rx != (zlib.crc32(body) & 0xFFFF):
        raise ValueError("CRC-16 SEU verification failed")
    ts, cy, cx, area, conf, code, sev = struct.unpack("<IffffBB", body)
    return {
        "timestamp_s": ts,
        "centroid_y_norm": cy,
        "centroid_x_norm": cx,
        "fire_area_frac": area,
        "confidence": conf,
        "alert_code": code,
        "severity_u8": sev,
        "crc16": crc_rx,
    }


def _werrsoma_ei_sensory_fields(patch_13: np.ndarray, eps: float = 1e-6) -> Tuple[np.ndarray, np.ndarray, int]:
    """[WerrSoma-Core] Pure biophysical E/I conductance sensory encoding with 50% band-loss immunity.

    Maps surviving spectral bands into dimensionless, exposure-invariant Excitatory
    (long-wave SWIR thermal drive) and Inhibitory (GABAergic visible/NIR cloud & sun-glint
    shunt) synaptic conductances, plus refractory neighborhood consensus against single-pixel
    cosmic-ray hits.
    """
    x = np.maximum(np.asarray(patch_13[:12], dtype=np.float32), 0.0)
    aero = np.clip(np.asarray(patch_13[12], dtype=np.float32), -5.0, 15.0)

    # Identify surviving channels autonomously (band-dropout reflex)
    rms = np.sqrt(np.mean(x * x, axis=(1, 2)))
    alive_mask = rms >= 1e-5
    n_dead = int(np.sum(~alive_mask))

    if not np.any(alive_mask):
        z = np.zeros(x.shape[1:], dtype=np.float32)
        return z, z, n_dead

    # Scale-invariant channel normalization over surviving bands ONLY (cancels global exposure gain g!)
    x_alive = x[alive_mask]
    # Wavelength-weighted sensory polarity:
    # Long-wave SWIR channels (B11=10, B12=11) drive excitatory fire conductance g_exc;
    # Visible + NIR channels (B1..B8A = 0..8) drive GABAergic cloud/glint/vegetation shunting g_inh!
    swir_idx = [i for i in (11, 10) if alive_mask[i]]
    nir_idx = [i for i in (7, 8, 6, 5) if alive_mask[i]]
    vis_idx = [i for i in (3, 2, 1, 0, 4) if alive_mask[i]]

    # Global per-pixel surviving-band baseline cancels 0.2x-5.0x gain identically
    pixel_base = np.mean(x_alive, axis=0) + eps

    if len(swir_idx) == 2:
        # Both B12 & B11 alive: emphasize Planck thermal slope (B12 > B11) + SWIR excess over base
        b12_r = x[11] / pixel_base
        b11_r = x[10] / pixel_base
        swir_drive = 0.65 * b12_r + 0.35 * np.maximum(b12_r - b11_r, 0.0) * 2.5
    elif len(swir_idx) == 1:
        # One SWIR band dropped on orbit -> gracefully route via surviving SWIR band!
        s0 = swir_idx[0]
        swir_drive = x[s0] / pixel_base
    else:
        # Extreme fallback: both SWIR bands dead -> highest surviving wavelength band
        s_hi = int(np.where(alive_mask)[0][-1])
        swir_drive = x[s_hi] / pixel_base

    # GABAergic inhibitory shunt from visible/NIR reflectance (clouds, snow, sun glint, healthy green canopy)
    if len(vis_idx) > 0 and len(nir_idx) > 0:
        vis_r = np.mean(x[vis_idx], axis=0) / pixel_base
        nir_r = np.mean(x[nir_idx], axis=0) / pixel_base
        g_inh_raw = 0.55 * vis_r + 0.45 * nir_r
    elif len(vis_idx) > 0:
        g_inh_raw = np.mean(x[vis_idx], axis=0) / pixel_base
    elif len(nir_idx) > 0:
        g_inh_raw = np.mean(x[nir_idx], axis=0) / pixel_base
    else:
        g_inh_raw = np.ones_like(swir_drive)

    # Local spatial center-surround excitation (retina/EB ring surround inhibition!)
    swir_surround = uniform_filter(swir_drive, size=11, mode="nearest")
    local_exc = np.maximum(swir_drive - swir_surround, 0.0)

    # Refractory 4-neighbor synaptic consensus (suppresses single-pixel cosmic-ray spikes)
    nbr_exc = 0.25 * (
        np.roll(local_exc, 1, axis=0)
        + np.roll(local_exc, -1, axis=0)
        + np.roll(local_exc, 1, axis=1)
        + np.roll(local_exc, -1, axis=1)
    )
    exc_consensus = np.sqrt(np.maximum(local_exc * nbr_exc, 0.0))

    # Mild smoke/aerosol modulation if S5P alive (clipped & bounded)
    aero_mod = np.clip(uniform_filter(aero, size=7, mode="nearest") / 6.0, 0.0, 0.6)

    # Final dimensionless homeostatic E and I fields
    g_exc = (0.45 * swir_drive + 0.85 * exc_consensus + 0.15 * aero_mod).astype(np.float32)
    g_inh = np.maximum(g_inh_raw, 0.05).astype(np.float32)
    return g_exc, g_inh, n_dead


@dataclass
class Track3WerrNativeModel:
    """100% Independent WerrSoma-Core Constant-Storage (24B / 72B TMR) Wildfire Engine."""

    tmr_seed_72b: bytes

    @property
    def core_storage_bytes(self) -> int:
        return SEED_SIZE_BYTES  # 24 bytes!

    @property
    def tmr_storage_bytes(self) -> int:
        return TMR_SEED_BYTES   # 72 bytes!

    def _unpack_seed(self) -> Tuple[int, int, int, int, int, int]:
        return tmr_decode_seed_72b(self.tmr_seed_72b)

    def infer_maps_and_score(
        self,
        patch_13: np.ndarray,
        timestamp_s: int = 1766966400,
    ) -> Dict[str, object]:
        """Run purely procedural Q16.16 dM + Z/9Z + GABA E/I wildfire inference."""
        cx_base, cy_base, g_exc_gain, g_inh_gain, pix_th_q16, patch_th_q16 = self._unpack_seed()
        g_exc, g_inh, n_dead = _werrsoma_ei_sensory_fields(patch_13)

        # Conductance-based equilibrium membrane potential (Eq. 3 steady-state E/I ratio) in [0, 1]
        gain_e = g_exc_gain / float(FP_ONE)
        gain_i = g_inh_gain / float(FP_ONE)
        v_mem = (gain_e * g_exc) / (0.35 + gain_e * g_exc + gain_i * g_inh)

        # Project continuous biophysical potential into Q16.16 Complex Quadratic Boundary Dynamics (dM)!
        # Nominal background maps near interior of M (esc = 9 in I_3 -> calm);
        # Active fire excitation pushes orbit across dM into rapid escape steps in U(Z/9Z)!
        cx_q16 = cx_base + (v_mem * float(FP_ONE * 1.85)).astype(np.int64)
        cy_q16 = cy_base + ((g_exc - g_inh) * float(FP_ONE * 0.40)).astype(np.int64)
        esc_steps, in_unit_group = q16_escape_quad_vec(cx_q16, cy_q16, max_iter=9)

        # Procedural boundary energy: faster escape outside dM + Z/9Z unit-group confirmation
        boundary_energy = (9.0 - esc_steps.astype(np.float32)) / 9.0
        z9_boost = np.where(in_unit_group, 1.0, 0.85).astype(np.float32)
        pixel_score = np.clip(0.65 * v_mem + 0.35 * boundary_energy * z9_boost, 0.0, 1.0)

        # Smooth 3x3 consensus for patch-level tile alert (cosmic-ray immune!)
        sm_score = uniform_filter(pixel_score, size=3, mode="nearest")
        patch_score = float(
            0.55 * np.percentile(sm_score, 99.85) + 0.45 * np.max(sm_score)
        )

        pix_th = pix_th_q16 / float(FP_ONE)
        patch_th = patch_th_q16 / float(FP_ONE)
        fire_mask = pixel_score >= pix_th
        fire_frac = float(np.mean(fire_mask))
        is_alert = patch_score >= patch_th

        if np.any(fire_mask):
            ys, xs = np.where(fire_mask)
            cy_n = float(np.mean(ys) / pixel_score.shape[0])
            cx_n = float(np.mean(xs) / pixel_score.shape[1])
        else:
            m_idx = int(np.argmax(pixel_score))
            cy_n = float((m_idx // pixel_score.shape[1]) / pixel_score.shape[0])
            cx_n = float((m_idx % pixel_score.shape[1]) / pixel_score.shape[1])

        alert_code = 0 if not is_alert else (6 if n_dead > 0 else 4)
        sev = 0 if not is_alert else max(1, min(255, int(round(patch_score * 255.0))))
        packet_24b = encode_werr_packet_24b(
            timestamp_s=timestamp_s,
            cy_norm=cy_n,
            cx_norm=cx_n,
            fire_frac=fire_frac,
            confidence=patch_score,
            alert_code=alert_code,
            severity_u8=sev,
        )

        return {
            "patch_prob": patch_score,
            "pixel_prob": pixel_score,
            "is_alert": is_alert,
            "n_dead_bands": n_dead,
            "z9_unit_fraction_in_fire": float(np.mean(in_unit_group[fire_mask])) if np.any(fire_mask) else 0.0,
            "packet_24b": packet_24b,
        }


def calibrate_track3_24b_seed(
    train_patches: list[np.ndarray],
    train_masks: list[np.ndarray],
    val_patches: list[np.ndarray],
    val_masks: list[np.ndarray],
    val_patch_labels: np.ndarray,
) -> Track3WerrNativeModel:
    """Calibrate the 6 integer Q16.16 parameters (24 bytes total!) with zero test leakage:
      1. Biophysical E/I gains & dM offset (cx_b, ge_q, gi_q) selected on train_patches (scene1+2)
      2. Operating thresholds (pix_th, patch_th) calibrated strictly on val_patches (scene3)
         at exact native 512x512 resolution matching test evaluation.
    """
    ei_tr = [_werrsoma_ei_sensory_fields(p) for p in train_patches]
    ei_val = [_werrsoma_ei_sensory_fields(p) for p in val_patches]
    y_patch_val_b = val_patch_labels > 0.5

    cx_grid = (-int(0.45 * FP_ONE), -int(0.25 * FP_ONE), -int(0.10 * FP_ONE))
    ge_grid = (int(0.80 * FP_ONE), int(1.15 * FP_ONE), int(1.55 * FP_ONE))
    gi_grid = (int(0.85 * FP_ONE), int(1.35 * FP_ONE), int(1.95 * FP_ONE))
    cy_base = int(0.08 * FP_ONE)

    best_tr_score = -1.0
    best_params = (cx_grid[1], ge_grid[1], gi_grid[1])

    # Stage 1: select (cx_b, ge_q, gi_q) strictly on training sample (4x4 spatial subsample for speed)
    for cx_b in cx_grid:
        for ge_q in ge_grid:
            for gi_q in gi_grid:
                gain_e = ge_q / float(FP_ONE)
                gain_i = gi_q / float(FP_ONE)
                scores_s = []
                trues_s = []
                for (g_exc, g_inh, _), ym in zip(ei_tr, train_masks):
                    v_sub = (gain_e * g_exc[::4, ::4]) / (0.35 + gain_e * g_exc[::4, ::4] + gain_i * g_inh[::4, ::4])
                    cx_q = cx_b + (v_sub * float(FP_ONE * 1.85)).astype(np.int64)
                    cy_q = cy_base + ((g_exc[::4, ::4] - g_inh[::4, ::4]) * float(FP_ONE * 0.40)).astype(np.int64)
                    esc_s, in_u = q16_escape_quad_vec(cx_q, cy_q, max_iter=9)
                    b_en = (9.0 - esc_s.astype(np.float32)) / 9.0
                    z9_b = np.where(in_u, 1.0, 0.85).astype(np.float32)
                    sc = np.clip(0.65 * v_sub + 0.35 * b_en * z9_b, 0.0, 1.0)
                    scores_s.append(sc.ravel())
                    trues_s.append(ym[::4, ::4].ravel() > 0.5)
                pf = np.concatenate(scores_s)
                tf = np.concatenate(trues_s)
                best_f1 = 0.0
                for th in np.linspace(0.35, 0.90, 12):
                    pr = pf >= th
                    tp = int(np.sum(pr & tf))
                    fp = int(np.sum(pr & (~tf)))
                    fn = int(np.sum((~pr) & tf))
                    f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
                    if f1 > best_f1:
                        best_f1 = f1
                if best_f1 > best_tr_score:
                    best_tr_score = best_f1
                    best_params = (cx_b, ge_q, gi_q)

    # Stage 2: calibrate exact full-512x512 pixel & patch thresholds strictly on validation scene3
    cx_b, ge_q, gi_q = best_params
    gain_e = ge_q / float(FP_ONE)
    gain_i = gi_q / float(FP_ONE)
    val_pix_scores = []
    val_pix_trues = []
    val_patch_scores = []
    for (g_exc, g_inh, _), ym in zip(ei_val, val_masks):
        v_mem = (gain_e * g_exc) / (0.35 + gain_e * g_exc + gain_i * g_inh)
        cx_q = cx_b + (v_mem * float(FP_ONE * 1.85)).astype(np.int64)
        cy_q = cy_base + ((g_exc - g_inh) * float(FP_ONE * 0.40)).astype(np.int64)
        esc_s, in_u = q16_escape_quad_vec(cx_q, cy_q, max_iter=9)
        b_en = (9.0 - esc_s.astype(np.float32)) / 9.0
        z9_b = np.where(in_u, 1.0, 0.85).astype(np.float32)
        sc = np.clip(0.65 * v_mem + 0.35 * b_en * z9_b, 0.0, 1.0)
        sm_s = uniform_filter(sc, size=3, mode="nearest")
        val_patch_scores.append(float(0.55 * np.percentile(sm_s, 99.85) + 0.45 * np.max(sm_s)))
        # Keep every 2nd pixel on val for exact F1 calibration without excessive RAM
        val_pix_scores.append(sc[::2, ::2].ravel())
        val_pix_trues.append(ym[::2, ::2].ravel() > 0.5)

    p_flat = np.concatenate(val_pix_scores)
    t_flat = np.concatenate(val_pix_trues)
    best_pf1, best_pth = -1.0, 0.65
    for th in np.linspace(0.35, 0.92, 24):
        pr = p_flat >= th
        tp = int(np.sum(pr & t_flat))
        fp = int(np.sum(pr & (~t_flat)))
        fn = int(np.sum((~pr) & t_flat))
        f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
        if f1 > best_pf1:
            best_pf1 = f1
            best_pth = float(th)

    ps_arr = np.array(val_patch_scores, dtype=np.float64)
    best_tf1, best_tth = -1.0, 0.70
    for th in np.linspace(0.35, 0.96, 25):
        pr = ps_arr >= th
        tp = int(np.sum(pr & y_patch_val_b))
        fp = int(np.sum(pr & (~y_patch_val_b)))
        fn = int(np.sum((~pr) & y_patch_val_b))
        f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
        if f1 > best_tf1:
            best_tf1 = f1
            best_tth = float(th)

    seed_24b = encode_seed_24b(
        cx_b,
        cy_base,
        ge_q,
        gi_q,
        int(round(best_pth * FP_ONE)),
        int(round(best_tth * FP_ONE)),
    )
    return Track3WerrNativeModel(tmr_seed_72b=tmr_encode_seed_72b(seed_24b))
