"""24-Byte CRC-16 Orbital Wildfire Alert Packet & 72-Byte TMR Radiation Lock.

Explicit Source Attribution:
    - 24-byte binary packet layout `<IffffBBH` with CRC-16 checksum:
      Ported verbatim from `[NASA Space Apps 2026: OrbitalSAR Reflex]`
      (`spaceapps_2026/orbitalsar-reflex/src/sar_reflex_core.py`).
    - 72-byte Triple Modular Redundancy (3 x 24B) bitwise majority-vote lock:
      Ported from `[WerrSoma / SomaOrbit CubeSat Bridge]` (public Zenodo v2.0.0 interface,
      DOI: 10.5281/zenodo.25570131).
"""

from __future__ import annotations

import struct
import zlib
from typing import Dict

PACKET_FORMAT = "<IffffBBH"
PACKET_SIZE_BYTES = struct.calcsize(PACKET_FORMAT)  # 24 bytes
TMR_SIZE_BYTES = PACKET_SIZE_BYTES * 3              # 72 bytes

WILDFIRE_ALERT_CODES = {
    "NOMINAL": 0,
    "WILDFIRE_HOTSPOT": 4,       # Preserves OrbitalSAR Reflex code 4 = WILDFIRE
    "WILDFIRE_EXTREME": 5,
    "SENSOR_DEGRADED_FIRE": 6,
}
CODE_TO_ALERT = {v: k for k, v in WILDFIRE_ALERT_CODES.items()}


def encode_orbital_wildfire_packet_24b(
    timestamp_s: int,
    centroid_y_norm: float,
    centroid_x_norm: float,
    fire_area_frac: float,
    confidence: float,
    alert_code: int,
    severity_u8: int,
) -> bytes:
    """Encode an on-board satellite wildfire detection into a 24-byte CRC-16 frame."""
    if alert_code not in CODE_TO_ALERT:
        raise ValueError(f"Unsupported alert_code: {alert_code}")
    sev = max(0, min(255, int(severity_u8)))
    body = struct.pack(
        "<IffffBB",
        int(timestamp_s) & 0xFFFFFFFF,
        float(centroid_y_norm),
        float(centroid_x_norm),
        float(fire_area_frac),
        float(confidence),
        int(alert_code),
        sev,
    )
    crc16 = zlib.crc32(body) & 0xFFFF
    return body + struct.pack("<H", crc16)


def decode_orbital_wildfire_packet_24b(packet: bytes) -> Dict[str, object]:
    """Decode and CRC-16 verify a 24-byte orbital wildfire telemetry packet."""
    if len(packet) != PACKET_SIZE_BYTES:
        raise ValueError(f"Expected {PACKET_SIZE_BYTES} bytes, got {len(packet)}")
    body = packet[:22]
    (crc_rx,) = struct.unpack("<H", packet[22:24])
    crc_exp = zlib.crc32(body) & 0xFFFF
    if crc_rx != crc_exp:
        raise ValueError(f"CRC-16 SEU mismatch: expected 0x{crc_exp:04x}, got 0x{crc_rx:04x}")
    ts, cy, cx, area, conf, code, sev = struct.unpack("<IffffBB", body)
    return {
        "timestamp_s": ts,
        "centroid_y_norm": cy,
        "centroid_x_norm": cx,
        "fire_area_frac": area,
        "confidence": conf,
        "alert_code": code,
        "alert_label": CODE_TO_ALERT.get(code, "UNKNOWN"),
        "severity_u8": sev,
        "crc16": crc_rx,
    }


def tmr_encode_72b(payload_24b: bytes) -> bytes:
    """Encode a 24-byte core/seed/packet into a 72-byte Triple Modular Redundancy block."""
    if len(payload_24b) != PACKET_SIZE_BYTES:
        raise ValueError(f"TMR payload must be exactly {PACKET_SIZE_BYTES} bytes")
    return payload_24b + payload_24b + payload_24b


def tmr_decode_72b(tmr_72b: bytes) -> bytes:
    """Bitwise majority-vote recovery over 72-byte TMR block: (a & b) | (b & c) | (a & c)."""
    if len(tmr_72b) != TMR_SIZE_BYTES:
        raise ValueError(f"Expected {TMR_SIZE_BYTES} bytes, got {len(tmr_72b)}")
    a = tmr_72b[0:24]
    b = tmr_72b[24:48]
    c = tmr_72b[48:72]
    return bytes((x & y) | (y & z) | (x & z) for x, y, z in zip(a, b, c))


def audit_exhaustive_seu_resilience(sample_packet_24b: bytes) -> Dict[str, object]:
    """Exhaustively flip EVERY single bit in the 24-byte CRC-16 packet (192 bits)
    and EVERY single bit in the 72-byte TMR block (576 bits).
    """
    # 1. Exhaustive 192/192 single-bit SEU catch test on 24-byte CRC-16 packet
    crc_caught = 0
    total_pkt_bits = PACKET_SIZE_BYTES * 8
    for byte_i in range(PACKET_SIZE_BYTES):
        for bit_i in range(8):
            corrupted = bytearray(sample_packet_24b)
            corrupted[byte_i] ^= (1 << bit_i)
            try:
                decode_orbital_wildfire_packet_24b(bytes(corrupted))
            except ValueError:
                crc_caught += 1

    # 2. Exhaustive 576/576 single-bit SEU bit-exact recovery on 72-byte TMR block
    tmr = tmr_encode_72b(sample_packet_24b)
    tmr_recovered = 0
    total_tmr_bits = TMR_SIZE_BYTES * 8
    for byte_i in range(TMR_SIZE_BYTES):
        for bit_i in range(8):
            corrupted = bytearray(tmr)
            corrupted[byte_i] ^= (1 << bit_i)
            restored = tmr_decode_72b(bytes(corrupted))
            if restored == sample_packet_24b:
                tmr_recovered += 1

    return {
        "packet_size_bytes": PACKET_SIZE_BYTES,
        "crc16_single_bit_seu_caught": crc_caught,
        "crc16_single_bit_seu_total": total_pkt_bits,
        "crc16_catch_rate": round(crc_caught / total_pkt_bits, 6),
        "tmr_size_bytes": TMR_SIZE_BYTES,
        "tmr_single_bit_seu_recovered": tmr_recovered,
        "tmr_single_bit_seu_total": total_tmr_bits,
        "tmr_recovery_rate": round(tmr_recovered / total_tmr_bits, 6),
    }
