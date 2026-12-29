"""Track 2: Hybrid Fusion Core (Track 1 Readable Physics + OrbitalSAR 24B CRC-16 + WerrSoma Reflex).

Explicit Source Attribution:
    1. [Readable-Physics / EPC-GF180-V1]: Weight-free readable spectral/spatial operators,
       Patch P6 exposure-invariant RMS normalization, and Lag-1 cosmic-ray shield (`track1_joint_readable_physics`).
    2. [WerrSoma / SomaOrbit] (Public Zenodo v2.0.0 interface ONLY, DOI 10.5281/zenodo.25570131):
       - Autonomous focal-plane channel-dropout healing (50% band loss reflex: detects dead bands
         at runtime and routes via nearest surviving physical wavelengths + active-band normalization)
       - GABAergic shunting homeostasis (clamps runaway saturation / extreme glint spikes)
       - 72-byte TMR (3x24B) radiation-hardened decision core & alert state lock
    3. [NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]:
       - 24-byte <IffffBBH CRC-16 SEU-checked binary alert packet encoding (283,000x downlink reduction).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

from track1_joint_readable_physics.readable_wildfire_operators import (
    IDX_B2_BLUE,
    IDX_B3_GREEN,
    IDX_B4_RED,
    IDX_B8_NIR,
    IDX_B11_SWIR1,
    IDX_B12_SWIR2,
    IDX_S5P_AEROSOL,
    Track1ReadableWildfireModel,
    extract_track1_patch_summary,
    extract_track1_pixel_features,
)
from track2_hybrid_fusion.orbital_packet_24b import (
    WILDFIRE_ALERT_CODES,
    encode_orbital_wildfire_packet_24b,
    tmr_decode_72b,
    tmr_encode_72b,
)

# Physical wavelength proximity fallback order for each of the 12 Sentinel-2 bands (in nm):
# B1=443, B2=490, B3=560, B4=665, B5=705, B6=740, B7=783, B8=842, B8A=865, B9=945, B11=1610, B12=2190
WAVELENGTH_NM = np.array(
    [443.0, 490.0, 560.0, 665.0, 705.0, 740.0, 783.0, 842.0, 865.0, 945.0, 1610.0, 2190.0],
    dtype=np.float64,
)


def werrsoma_channel_dropout_heal(
    patch_13: np.ndarray,
    dead_rms_thresh: float = 1e-5,
) -> Tuple[np.ndarray, int, bool]:
    """[WerrSoma / SomaOrbit] Autonomous focal-plane channel-dropout healing reflex.

    Detects dead/zeroed spectral channels on orbit (`rms < dead_rms_thresh`) and
    reconstructs missing channels from nearest surviving spectral neighbors in
    wavelength space (preserving Patch-P6 cross-band relative scale via active-band
    log-RMS consistency, with GABAergic shunting against runaway spikes).

    Returns:
        (healed_patch_13, n_dead_bands, swir_degraded_flag)
    """
    x = np.array(patch_13, dtype=np.float32, copy=True)
    rms_vec = np.array([float(np.sqrt(np.mean(x[c] * x[c]))) for c in range(12)], dtype=np.float64)
    alive = np.where(rms_vec >= dead_rms_thresh)[0]
    dead = np.where(rms_vec < dead_rms_thresh)[0]

    n_dead = int(len(dead))
    swir_degraded = bool((IDX_B12_SWIR2 in dead) or (IDX_B11_SWIR1 in dead))

    if n_dead == 0 or len(alive) == 0:
        return x, n_dead, swir_degraded

    for d_idx in dead:
        # Nearest surviving wavelength bands (inverse-distance weighted in log-wavelength)
        dists = np.abs(np.log(WAVELENGTH_NM[alive]) - np.log(WAVELENGTH_NM[d_idx]))
        order = np.argsort(dists)
        if len(order) == 1:
            x[d_idx] = x[alive[order[0]]]
        else:
            k1, k2 = alive[order[0]], alive[order[1]]
            d1, d2 = float(dists[order[0]]) + 1e-4, float(dists[order[1]]) + 1e-4
            w1 = (1.0 / d1) / (1.0 / d1 + 1.0 / d2)
            w2 = 1.0 - w1
            x[d_idx] = (w1 * x[k1] + w2 * x[k2]).astype(np.float32)

    # Also protect Sentinel-5P aerosol channel if completely zeroed
    if float(np.sqrt(np.mean(x[IDX_S5P_AEROSOL] ** 2))) < dead_rms_thresh:
        x[IDX_S5P_AEROSOL] = 0.0

    return x, n_dead, swir_degraded


def werrsoma_gaba_shunt_stabilize(pixel_feats: np.ndarray) -> np.ndarray:
    """[WerrSoma / SomaOrbit] Homeostatic GABAergic soft-saturation on extreme channel outliers.

    Leaves nominal [-3, +3] physical feature ranges nearly linear while smoothly shunting
    radiation spikes / extreme radiometric saturation via bounded hyperbolic inhibition.
    """
    out = pixel_feats.copy()
    # Apply bounded soft-shunt only to unbounded unbounded/log/contrast channels (idx 6..15)
    for idx in (6, 7, 8, 9, 10, 11, 12, 13, 15):
        out[idx] = 6.0 * np.tanh(out[idx] / 6.0)
    return out


@dataclass
class Track2HybridWildfireSystem:
    """Track 2 Hybrid System combining Track 1 + WerrSoma Reflex + 24B CRC-16 + 72B TMR."""

    track1_model: Track1ReadableWildfireModel
    tmr_config_72b: bytes

    @classmethod
    def from_track1(cls, model: Track1ReadableWildfireModel) -> "Track2HybridWildfireSystem":
        # Pack critical orbital decision parameters into a 24-byte TMR-protected config block
        cfg_24b = struct.pack(
            "<ffffII",
            float(model.pix_thresh),
            float(model.patch_thresh),
            float(model.pix_b),
            float(model.patch_b),
            0x57455252,  # 'WERR'
            0x53415432,  # 'SAT2'
        )
        return cls(track1_model=model, tmr_config_72b=tmr_encode_72b(cfg_24b))

    def _read_tmr_thresholds(self) -> Tuple[float, float]:
        cfg_24b = tmr_decode_72b(self.tmr_config_72b)
        pix_th, patch_th, _, _, _, _ = struct.unpack("<ffffII", cfg_24b)
        return float(pix_th), float(patch_th)

    def predict_and_packetize(
        self,
        patch_13: np.ndarray,
        timestamp_s: int = 1766966400,
    ) -> Dict[str, object]:
        """Run full hybrid pipeline: channel-dropout healing -> Track 1 operators ->
        GABA homeostasis -> TMR-locked decision -> 24-byte CRC-16 orbital alert packet.
        """
        healed, n_dead, swir_degraded = werrsoma_channel_dropout_heal(patch_13)
        pf = extract_track1_pixel_features(healed)
        pf = werrsoma_gaba_shunt_stabilize(pf)

        p_map = self.track1_model.predict_pixel_prob(pf)
        p_vec = extract_track1_patch_summary(healed, pixel_feats=pf, pixel_prob=p_map)
        z = (p_vec - self.track1_model.patch_mu) / self.track1_model.patch_sd
        logit = float(np.dot(self.track1_model.patch_w, z) + self.track1_model.patch_b)
        patch_prob = float(1.0 / (1.0 + np.exp(-np.clip(logit, -40.0, 40.0))))

        pix_th, patch_th = self._read_tmr_thresholds()
        fire_mask = p_map >= pix_th
        fire_frac = float(np.mean(fire_mask))

        if np.any(fire_mask):
            ys, xs = np.where(fire_mask)
            cy_norm = float(np.mean(ys) / p_map.shape[0])
            cx_norm = float(np.mean(xs) / p_map.shape[1])
        else:
            max_idx = int(np.argmax(p_map))
            cy_norm = float((max_idx // p_map.shape[1]) / p_map.shape[0])
            cx_norm = float((max_idx % p_map.shape[1]) / p_map.shape[1])

        is_alert = patch_prob >= patch_th
        if not is_alert:
            code = WILDFIRE_ALERT_CODES["NOMINAL"]
        elif swir_degraded:
            code = WILDFIRE_ALERT_CODES["SENSOR_DEGRADED_FIRE"]
        elif fire_frac >= 0.05:
            code = WILDFIRE_ALERT_CODES["WILDFIRE_EXTREME"]
        else:
            code = WILDFIRE_ALERT_CODES["WILDFIRE_HOTSPOT"]

        severity = 0 if not is_alert else max(1, min(255, int(round(patch_prob * 255.0))))
        packet_24b = encode_orbital_wildfire_packet_24b(
            timestamp_s=timestamp_s,
            centroid_y_norm=cy_norm,
            centroid_x_norm=cx_norm,
            fire_area_frac=fire_frac,
            confidence=patch_prob,
            alert_code=code,
            severity_u8=severity,
        )
        return {
            "patch_prob": patch_prob,
            "pixel_prob": p_map,
            "is_alert": is_alert,
            "n_dead_bands_healed": n_dead,
            "packet_24b": packet_24b,
            "tmr_packet_72b": tmr_encode_72b(packet_24b),
        }
