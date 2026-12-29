"""Track 2: Hybrid Spatiotemporal Wildfire Spread Fusion (Track 1 + WerrSoma Healing + Full-Weight 3x TMR + 24B CRC-16).

Explicit Source Attribution:
    1. [Readable-Physics / EPC-GF180-V1]: Track 1 2D+Time `shape(g)`, `along(g)`, `Lag-1`, `Patch P6`,
       and Rothermel wind/slope advection (`track1_joint_readable_physics/readable_spatiotemporal_wildfire.py`).
    2. [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 interface ONLY, DOI 10.5281/zenodo.25570131):
       - Autonomous `50%` meteorological/atmospheric & reflectance band-dropout healing reflex
         (cross-modality physical substitution: observed wind <-> GFS forecast wind, Tmax <-> F_Temp <-> Tmin,
         SpecHum <-> F_SpecHum, Precip <-> F_Precip, NDVI <-> EVI2, M11 <-> I2 <-> I1)
       - GABAergic homeostatic soft-shunt clamping against extreme satellite/EMI outliers
       - Full-Weight 3x TMR SRAM radiation lock (`456 bytes` protecting EVERY weight, bias, and threshold bit!)
    3. [NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]:
       - `24-byte <IffffBBH CRC-16` orbital spread-front alert telemetry frame (`192/192` single-bit SEU catch).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

from track1_joint_readable_physics.readable_spatiotemporal_wildfire import (
    CH_ACTIVE_FIRE,
    CH_ASPECT,
    CH_ELEV,
    CH_ERC,
    CH_EVI2,
    CH_F_PRECIP,
    CH_F_SPECHUM,
    CH_F_TEMP,
    CH_F_WINDDIR,
    CH_F_WINDSPD,
    CH_I1,
    CH_I2,
    CH_M11,
    CH_NDVI,
    CH_PRECIP,
    CH_SLOPE,
    CH_SPECHUM,
    CH_TMAX,
    CH_TMIN,
    CH_WINDDIR,
    CH_WINDSPD,
    Track1SpatiotemporalWildfireModel,
    _sigmoid,
    extract_track1_wsts_maps,
)
from track2_hybrid_fusion.orbital_packet_24b import (
    WILDFIRE_ALERT_CODES,
    encode_orbital_wildfire_packet_24b,
)

# Physical cross-modality sibling substitution table for autonomous on-orbit outage healing
WSTS_SIBLING_MAP: Dict[int, List[int]] = {
    CH_WINDSPD:   [CH_F_WINDSPD],
    CH_F_WINDSPD: [CH_WINDSPD],
    CH_WINDDIR:   [CH_F_WINDDIR],
    CH_F_WINDDIR: [CH_WINDDIR],
    CH_TMAX:      [CH_F_TEMP, CH_TMIN],
    CH_TMIN:      [CH_F_TEMP, CH_TMAX],
    CH_F_TEMP:    [CH_TMAX, CH_TMIN],
    CH_SPECHUM:   [CH_F_SPECHUM],
    CH_F_SPECHUM: [CH_SPECHUM],
    CH_PRECIP:    [CH_F_PRECIP],
    CH_F_PRECIP:  [CH_PRECIP],
    CH_NDVI:      [CH_EVI2, CH_I2],
    CH_EVI2:      [CH_NDVI, CH_I2],
    CH_M11:       [CH_I2, CH_I1],
    CH_I2:        [CH_I1, CH_M11],
    CH_I1:        [CH_I2, CH_M11],
    CH_ERC:       [CH_TMAX, CH_F_TEMP],
}


def tmr_encode_arbitrary(raw: bytes) -> bytes:
    return raw + raw + raw


def tmr_decode_arbitrary(tmr_3x: bytes) -> Tuple[bytes, int]:
    n = len(tmr_3x) // 3
    a, b, c = tmr_3x[:n], tmr_3x[n : 2 * n], tmr_3x[2 * n : 3 * n]
    corr = sum(1 for x, y, z in zip(a, b, c) if (x != y) or (y != z))
    voted = bytes((x & y) | (y & z) | (x & z) for x, y, z in zip(a, b, c))
    return voted, corr


def werrsoma_wsts_band_dropout_heal(
    x_seq: np.ndarray,
    dead_rms_thresh: float = 1e-6,
) -> Tuple[np.ndarray, int]:
    """[WerrSoma / SomaOrbit] Autonomous 50% meteorological & multi-modal satellite band-dropout healing.

    Heals dead/outage channels on day `t` using (1) surviving physical cross-modality siblings
    (e.g. GFS forecast <-> GridMET observed weather, NDVI <-> EVI2) or (2) day `t-1` temporal carry!
    """
    out = np.array(x_seq, dtype=np.float32, copy=True)
    curr = out[1]  # (23, H, W)
    prev = out[0]  # (23, H, W)

    alive_curr = np.zeros(23, dtype=bool)
    for c in range(23):
        v = np.nan_to_num(curr[c], nan=0.0, posinf=0.0, neginf=0.0)
        alive_curr[c] = float(np.sqrt(np.mean(v * v))) >= dead_rms_thresh

    n_dead_healed = 0
    for c in range(22):  # exclude CH_ACTIVE_FIRE=22 (handled via fire_t / fire_tm1)
        if alive_curr[c]:
            continue
        # 1. Try physical sibling channel on day t
        healed = False
        for sib in WSTS_SIBLING_MAP.get(c, []):
            if alive_curr[sib]:
                curr[c] = curr[sib]
                healed = True
                break
        # 2. Fallback: temporal carry from day t-1 if alive
        if not healed:
            vp = np.nan_to_num(prev[c], nan=0.0, posinf=0.0, neginf=0.0)
            if float(np.sqrt(np.mean(vp * vp))) >= dead_rms_thresh:
                curr[c] = prev[c]
                healed = True
        if healed:
            n_dead_healed += 1
    return out, n_dead_healed


def werrsoma_gaba_spatial_shunt(fmap: np.ndarray) -> np.ndarray:
    """[WerrSoma / SomaOrbit] Homeostatic GABAergic soft-saturation against extreme EMI/glint spikes."""
    return (6.0 * np.tanh(fmap / 6.0)).astype(np.float32)


@dataclass
class Track2HybridSpatiotemporalWildfireSystem:
    """Track 2 Hybrid Spatiotemporal Wildfire System with Full-Weight 3x TMR + 24 B CRC-16."""

    tmr_head_3x: bytes
    n_feats: int

    @property
    def raw_head_bytes(self) -> int:
        return len(self.tmr_head_3x) // 3

    @property
    def full_tmr_bytes(self) -> int:
        return len(self.tmr_head_3x)

    @classmethod
    def from_track1(
        cls,
        m: Track1SpatiotemporalWildfireModel,
        X_va_seq: np.ndarray | None = None,
        F_va_tm1: np.ndarray | None = None,
        F_va_t: np.ndarray | None = None,
        Y_va: np.ndarray | None = None,
    ) -> "Track2HybridSpatiotemporalWildfireSystem":
        th_use = float(m.thresh)
        if X_va_seq is not None and Y_va is not None:
            probs = []
            for i in range(len(X_va_seq)):
                h_seq, _ = werrsoma_wsts_band_dropout_heal(X_va_seq[i])
                fm = werrsoma_gaba_spatial_shunt(extract_track1_wsts_maps(h_seq, F_va_tm1[i], F_va_t[i]))
                probs.append(_sigmoid(np.tensordot(m.w_eff, fm, axes=([0], [0])) + m.b_eff).ravel())
            pv = np.concatenate(probs)
            yv = (Y_va > 0).ravel()
            best_f1 = -1.0
            for th in np.linspace(0.20, 0.85, 14):
                pred = pv >= th
                tp = int(np.sum(pred & yv))
                fp = int(np.sum(pred & (~yv)))
                fn = int(np.sum((~pred) & yv))
                f1 = (2.0 * tp) / max(2 * tp + fp + fn, 1)
                if f1 > best_f1:
                    best_f1 = f1
                    th_use = float(th)

        nf = int(m.w_eff.size)
        raw = struct.pack(f"<ff{nf}f", th_use, float(m.b_eff), *m.w_eff.astype(np.float32))
        return cls(tmr_head_3x=tmr_encode_arbitrary(raw), n_feats=nf)

    def unpack_tmr_head(self) -> Tuple[float, float, np.ndarray, int]:
        voted, corr = tmr_decode_arbitrary(self.tmr_head_3x)
        vals = struct.unpack(f"<ff{self.n_feats}f", voted)
        return float(vals[0]), float(vals[1]), np.array(vals[2:], dtype=np.float32), corr

    def predict_and_packetize(
        self,
        x_seq: np.ndarray,
        fire_tm1: np.ndarray,
        fire_t: np.ndarray,
        timestamp_s: int = 1767052800,
    ) -> Dict[str, object]:
        th, b_eff, w_eff, tmr_corr = self.unpack_tmr_head()
        healed_seq, n_healed = werrsoma_wsts_band_dropout_heal(x_seq)
        fm = werrsoma_gaba_spatial_shunt(extract_track1_wsts_maps(healed_seq, fire_tm1, fire_t))
        prob_map = _sigmoid(np.tensordot(w_eff, fm, axes=([0], [0])) + b_eff).astype(np.float32)

        alert_mask = prob_map >= th
        H, W = prob_map.shape
        area_frac = float(np.mean(alert_mask))
        if np.any(alert_mask):
            ys, xs = np.where(alert_mask)
            cy = float(np.mean(ys) / max(H - 1, 1))
            cx = float(np.mean(xs) / max(W - 1, 1))
            conf = float(np.max(prob_map))
            code = WILDFIRE_ALERT_CODES["SENSOR_DEGRADED_FIRE"] if n_healed > 0 else WILDFIRE_ALERT_CODES["WILDFIRE_HOTSPOT"]
        else:
            cy, cx, conf = 0.5, 0.5, float(np.max(prob_map))
            code = WILDFIRE_ALERT_CODES["NOMINAL"]

        sev = 0 if code == WILDFIRE_ALERT_CODES["NOMINAL"] else max(1, min(255, int(round(conf * 255.0))))
        pkt_24b = encode_orbital_wildfire_packet_24b(
            timestamp_s=timestamp_s,
            centroid_y_norm=cy,
            centroid_x_norm=cx,
            fire_area_frac=area_frac,
            confidence=conf,
            alert_code=code,
            severity_u8=sev,
        )
        return {
            "prob_map": prob_map,
            "thresh": th,
            "n_bands_healed": n_healed,
            "tmr_corrections": tmr_corr,
            "packet_24b": pkt_24b,
        }
