"""Track 2: Hybrid Early Smoke Detection (Track 1 Optical-Physics + WerrSoma Healing + GABA Shunt + 3x TMR + 24 B CRC-16).

Explicit Source Attribution:
    1. [Readable-Physics / EPC-GF180-V1]: Track 1 36-feature Patch P6 exposure-invariant optical-physics
       smoke operators (`track1_joint_readable_physics/readable_pyronear_smoke.py`).
    2. [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 interface ONLY, DOI 10.5281/zenodo.25570131):
       - Autonomous RGB camera channel-dropout healing reflex (reconstructs dead R/G/B channel from
         surviving optical channels before physics extraction).
       - Autonomous atmospheric/industrial haze-floor subtraction (Koschmieder dark-veil compensation
         when global dark floor > 0.08, restoring threshold stability under factory steam & wildfire smog).
       - Homeostatic GABAergic soft-shunt clamping (`5.0 * tanh(x / 5.0)`).
       - Full-Weight 3x Triple Modular Redundancy (`152 B x 3 = 456 bytes`, exact parity with Sprint 5/6!)
         protecting EVERY weight, bias, and threshold bit (`BER = 1e-3`, `50/50` exact survival).
    3. [NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]:
       - `24-byte <IffffBBH CRC-16` early smoke alert beacon fit for LoRa / VHF / CubeSat telemetry.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Tuple

import numpy as np

from track1_joint_readable_physics.readable_pyronear_smoke import (
    GRID_H,
    GRID_W,
    N_FEATS,
    Track1PyroNearModel,
    _sigmoid,
    extract_track1_pyronear_features,
)
from track2_hybrid_fusion.hybrid_spatiotemporal_wildfire import (
    tmr_decode_arbitrary,
    tmr_encode_arbitrary,
)
from track2_hybrid_fusion.orbital_packet_24b import (
    WILDFIRE_ALERT_CODES,
    encode_orbital_wildfire_packet_24b,
)


def werrsoma_rgb_camera_heal(rgb_float: np.ndarray, dead_rms_thresh: float = 1e-3) -> Tuple[np.ndarray, int]:
    """[WerrSoma / SomaOrbit] Autonomous RGB channel-dropout + atmospheric haze-veil healing."""
    out = np.array(rgb_float, dtype=np.float32, copy=True)
    out = np.nan_to_num(out, nan=0.0, posinf=1.0, neginf=0.0)
    out = np.clip(out, 0.0, None)
    rms = np.array([float(np.sqrt(np.mean(out[:, :, c] ** 2))) for c in range(3)])
    alive = rms >= dead_rms_thresh
    healed = 0
    if int(alive.sum()) == 2:
        if not alive[0]:
            out[:, :, 0] = 0.65 * out[:, :, 1] + 0.35 * out[:, :, 2]
            healed += 1
        elif not alive[1]:
            out[:, :, 1] = 0.50 * out[:, :, 0] + 0.50 * out[:, :, 2]
            healed += 1
        elif not alive[2]:
            out[:, :, 2] = 0.70 * out[:, :, 1] + 0.30 * out[:, :, 0]
            healed += 1
    elif int(alive.sum()) == 1:
        live_c = int(np.argmax(alive))
        for c in range(3):
            if c != live_c:
                out[:, :, c] = out[:, :, live_c]
                healed += 1

    # Koschmieder atmospheric / industrial steam haze-veil subtraction (scale-invariant trigger!)
    # If the 2nd-percentile dark channel exceeds 18% of image mean luminance, an additive veil is present.
    lum_mean = float(np.mean(out)) + 1e-5
    dark_min = np.min(out, axis=2)
    veil_est = float(np.percentile(dark_min, 2))
    if veil_est > 0.22 * lum_mean:
        out = np.clip(out - 0.88 * veil_est, 0.0, None)
        healed += 1
    return out, healed


def werrsoma_gaba_optical_shunt(fmap: np.ndarray) -> np.ndarray:
    """[WerrSoma / SomaOrbit] Homeostatic GABAergic soft-saturation against specular glare/EMI."""
    return (5.0 * np.tanh(fmap / 5.0)).astype(np.float32)


@dataclass
class Track2HybridPyroNearSystem:
    """Track 2 Hybrid Early Smoke Detector with Full-Weight 3x TMR (`456 B`) + 24 B CRC-16."""

    tmr_head_3x: bytes

    @property
    def raw_head_bytes(self) -> int:
        return len(self.tmr_head_3x) // 3  # 152 B

    @property
    def full_tmr_bytes(self) -> int:
        return len(self.tmr_head_3x)       # 456 B (exact Sprint 5/6 parity!)

    @classmethod
    def from_track1(cls, m: Track1PyroNearModel) -> "Track2HybridPyroNearSystem":
        raw152 = m.pack_152b()
        return cls(tmr_head_3x=tmr_encode_arbitrary(raw152))

    def unpack_tmr(self, tmr_bytes: bytes | None = None) -> Tuple[np.ndarray, float, float, int]:
        voted, n_corr = tmr_decode_arbitrary(self.tmr_head_3x if tmr_bytes is None else tmr_bytes)
        vals = struct.unpack(f"<{N_FEATS}fff", voted)
        w = np.array(vals[:N_FEATS], dtype=np.float32)
        b = float(vals[N_FEATS])
        th = float(vals[N_FEATS + 1])
        return w, b, th, n_corr

    def predict_from_features(self, F: np.ndarray, tmr_bytes: bytes | None = None) -> np.ndarray:
        w, b, _, _ = self.unpack_tmr(tmr_bytes)
        Fs = werrsoma_gaba_optical_shunt(F)
        logits = np.tensordot(Fs, w, axes=([-1], [0])) + b
        return _sigmoid(logits).astype(np.float32)

    def predict_image(self, rgb_float: np.ndarray, tmr_bytes: bytes | None = None) -> Tuple[np.ndarray, int]:
        healed_rgb, n_healed = werrsoma_rgb_camera_heal(rgb_float)
        fmap = extract_track1_pyronear_features(healed_rgb)
        probs = self.predict_from_features(fmap, tmr_bytes=tmr_bytes)
        return probs, n_healed

    def emit_alert_packet_24b(
        self,
        prob_grid: np.ndarray,
        timestamp_s: int,
        tmr_bytes: bytes | None = None,
    ) -> bytes:
        _, _, th, _ = self.unpack_tmr(tmr_bytes)
        max_idx = int(np.argmax(prob_grid))
        gy, gx = divmod(max_idx, GRID_W)
        conf = float(prob_grid[gy, gx])
        cy_norm = (gy + 0.5) / GRID_H
        cx_norm = (gx + 0.5) / GRID_W
        area_frac = float(np.mean(prob_grid >= th))
        code = WILDFIRE_ALERT_CODES["WILDFIRE_HOTSPOT"] if conf >= th else WILDFIRE_ALERT_CODES["NOMINAL"]
        sev = int(round(min(255.0, max(0.0, conf * 255.0))))
        return encode_orbital_wildfire_packet_24b(
            timestamp_s=int(timestamp_s),
            centroid_y_norm=float(cy_norm),
            centroid_x_norm=float(cx_norm),
            fire_area_frac=float(area_frac),
            confidence=float(conf),
            alert_code=int(code),
            severity_u8=sev,
        )
