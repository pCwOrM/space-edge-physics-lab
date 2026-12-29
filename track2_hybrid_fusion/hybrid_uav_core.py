"""Track 2: Hybrid Fusion Core for UAV Flight Anomaly Reflex (Track 1 + WerrSoma Reflex + 24B CRC-16).

Explicit Source Attribution:
    1. [Readable-Physics / EPC-GF180-V1]: Track 1 1D readable flight physics, Patch P6 RMS
       normalization, and Lag-1 EMI spike shield (`track1_joint_readable_physics/readable_uav_operators.py`).
    2. [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 interface ONLY, DOI 10.5281/zenodo.25570131):
       - Autonomous 50% sensor-channel dropout healing reflex (detects dead/frozen telemetry channels
         on-flight and substitutes intra-group surviving axes or active-bus scaled equivalents)
       - GABAergic homeostatic soft-shunt clamping against extreme EMI outliers
       - 72-byte TMR (3x24B) bit-exact radiation/EMI parameter lock (576/576 single-bit recovery)
    3. [NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]:
       - 24-byte <IffffBBH CRC-16 binary telemetry alert packet (192/192 single-bit catch).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

from track1_joint_readable_physics.readable_uav_operators import (
    Track1ReadableUAVModel,
    extract_track1_uav_features,
)
from track2_hybrid_fusion.orbital_packet_24b import (
    WILDFIRE_ALERT_CODES,
    encode_orbital_wildfire_packet_24b,
    tmr_decode_72b,
    tmr_encode_72b,
)


def werrsoma_uav_channel_dropout_heal(
    win: np.ndarray,
    group_slices: Dict[str, List[int]],
    dead_rms_thresh: float = 1e-6,
) -> Tuple[np.ndarray, int]:
    """[WerrSoma / SomaOrbit] Autonomous UAV sensor-bus 50% channel dropout healing reflex.

    Detects dead/zeroed/frozen telemetry channels at runtime (`rms < dead_rms_thresh` or
    near-zero variance with zero mean) and heals them from surviving channels inside the same
    physical sensor group (e.g., surviving gyro/accel/velocity/innovation axes), falling back
    to the surviving active-bus energy profile if an entire sub-group is wiped out.
    """
    x = np.array(win, dtype=np.float64, copy=True)
    C, W = x.shape
    rms = np.sqrt(np.mean(x * x, axis=-1))
    alive = rms >= dead_rms_thresh
    n_dead = int(np.sum(~alive))

    if n_dead == 0 or not np.any(alive):
        return x, n_dead

    # Map each channel to its physical group
    ch_to_grp: Dict[int, List[int]] = {}
    for idxs in group_slices.values():
        for i in idxs:
            ch_to_grp[i] = idxs

    alive_all = np.where(alive)[0]
    bus_rms_med = float(np.median(rms[alive_all])) + 1e-6

    for c in range(C):
        if alive[c]:
            continue
        grp = ch_to_grp.get(c, [])
        grp_alive = [g for g in grp if g < C and alive[g]]
        if grp_alive:
            # Replace dead axis with mean of surviving sibling axes in the exact same physical group!
            x[c] = np.mean(x[grp_alive], axis=0)
        else:
            # Entire physical group dead: synthesize bounded neutral-scale proxy from bus median RMS
            # (prevents log(0) = -13.8 catastrophic feature corruption in Track 1 rel_log_rms!)
            ref_sig = np.mean(x[alive_all], axis=0)
            ref_r = float(np.sqrt(np.mean(ref_sig * ref_sig))) + 1e-6
            x[c] = ref_sig * (bus_rms_med / ref_r) * 0.5

    return x, n_dead


def werrsoma_gaba_uav_shunt(feats: np.ndarray) -> np.ndarray:
    """[WerrSoma / SomaOrbit] Homeostatic GABAergic soft-saturation on unbounded feature outliers."""
    return 8.0 * np.tanh(feats / 8.0)


@dataclass
class Track2HybridUAVSystem:
    """Track 2 Hybrid UAV Flight Reflex combining Track 1 + WerrSoma Reflex + 72B TMR + 24B CRC-16."""

    track1_model: Track1ReadableUAVModel
    tmr_config_72b: bytes

    @classmethod
    def from_track1(
        cls,
        model: Track1ReadableUAVModel,
        val_wins: np.ndarray | None = None,
        y_val: np.ndarray | None = None,
    ) -> "Track2HybridUAVSystem":
        th_use = float(model.thresh)
        if val_wins is not None and y_val is not None:
            # Calibrate Track 2's single scalar decision threshold strictly on val flights
            # after GABA soft-shunting (matching val-calibration parity of Track 1, Track 3 & TCN)
            probs_v = np.empty(len(val_wins), dtype=np.float64)
            for i in range(len(val_wins)):
                healed, _ = werrsoma_uav_channel_dropout_heal(val_wins[i], model.group_slices)
                f = werrsoma_gaba_uav_shunt(extract_track1_uav_features(healed, model.group_slices))
                z = (f - model.mu) / model.sd
                logit = float(np.dot(model.w, z) + model.b)
                probs_v[i] = float(1.0 / (1.0 + np.exp(-np.clip(logit, -40.0, 40.0))))
            yv_b = y_val > 0.5
            best_f1 = -1.0
            for th in np.linspace(0.15, 0.92, 32):
                pred = probs_v >= th
                tp = int(np.sum(pred & yv_b))
                fp = int(np.sum(pred & (~yv_b)))
                fn = int(np.sum((~pred) & yv_b))
                f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
                if f1 > best_f1:
                    best_f1 = f1
                    th_use = float(th)

        cfg_24b = struct.pack(
            "<ffffII",
            th_use,
            float(model.b),
            float(np.linalg.norm(model.w)),
            float(model.w.size),
            0x57455252,  # 'WERR'
            0x55415632,  # 'UAV2'
        )
        return cls(track1_model=model, tmr_config_72b=tmr_encode_72b(cfg_24b))

    def _read_tmr_thresh(self) -> float:
        cfg_24b = tmr_decode_72b(self.tmr_config_72b)
        th, _, _, _, _, _ = struct.unpack("<ffffII", cfg_24b)
        return float(th)

    def predict_and_packetize(
        self,
        win: np.ndarray,
        timestamp_s: int = 1766966400,
    ) -> Dict[str, object]:
        healed, n_dead = werrsoma_uav_channel_dropout_heal(win, self.track1_model.group_slices)
        f = extract_track1_uav_features(healed, self.track1_model.group_slices)
        f = werrsoma_gaba_uav_shunt(f)
        z = (f - self.track1_model.mu) / self.track1_model.sd
        logit = float(np.dot(self.track1_model.w, z) + self.track1_model.b)
        prob = float(1.0 / (1.0 + np.exp(-np.clip(logit, -40.0, 40.0))))

        th = self._read_tmr_thresh()
        is_alert = prob >= th
        code = WILDFIRE_ALERT_CODES["NOMINAL"] if not is_alert else (
            WILDFIRE_ALERT_CODES["SENSOR_DEGRADED_FIRE"] if n_dead > 0 else WILDFIRE_ALERT_CODES["WILDFIRE_HOTSPOT"]
        )
        sev = 0 if not is_alert else max(1, min(255, int(round(prob * 255.0))))
        packet_24b = encode_orbital_wildfire_packet_24b(
            timestamp_s=timestamp_s,
            centroid_y_norm=float(n_dead / max(win.shape[0], 1)),
            centroid_x_norm=float(prob),
            fire_area_frac=float(prob),
            confidence=prob,
            alert_code=code,
            severity_u8=sev,
        )
        return {
            "prob": prob,
            "is_alert": is_alert,
            "n_dead_channels_healed": n_dead,
            "packet_24b": packet_24b,
            "tmr_packet_72b": tmr_encode_72b(packet_24b),
        }
