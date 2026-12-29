#!/usr/bin/env python3
"""Unit & invariance test suite for all 3 tracks before launching full Sen2Fire benchmark."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from track1_joint_readable_physics.readable_wildfire_operators import (
    Track1ReadableWildfireModel,
    extract_track1_patch_summary,
    extract_track1_pixel_features,
)
from track2_hybrid_fusion.hybrid_wildfire_core import (
    Track2HybridWildfireSystem,
    werrsoma_channel_dropout_heal,
)
from track2_hybrid_fusion.orbital_packet_24b import (
    audit_exhaustive_seu_resilience,
    decode_orbital_wildfire_packet_24b,
    encode_orbital_wildfire_packet_24b,
)
from track3_werr_native.wildfire_werr_native import (
    FP_ONE,
    Track3WerrNativeModel,
    encode_seed_24b,
    q16_escape_quad_vec,
    tmr_encode_seed_72b,
)


def make_synth_fire_patch(seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.05, 0.25, size=(13, 64, 64)).astype(np.float32)
    x[12] = rng.uniform(0.0, 1.0, size=(64, 64)).astype(np.float32)
    # Inject thermal wildfire hotspot in center (high B12 & B11, low NIR/NDVI)
    x[11, 24:36, 24:36] += 0.95
    x[10, 24:36, 24:36] += 0.55
    x[7, 24:36, 24:36] *= 0.35
    x[12, 20:42, 20:42] += 3.5
    return x


def test_track3_strict_code_independence() -> None:
    """Verify Track 3 contains ZERO imports referencing track1 or track2."""
    t3_file = REPO_ROOT / "track3_werr_native" / "wildfire_werr_native.py"
    tree = ast.parse(t3_file.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert "track1" not in alias.name and "track2" not in alias.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert "track1" not in mod and "track2" not in mod
    print("[PASS] Track 3 strict zero-dependency independence verified via AST.")


def test_seu_24b_crc16_and_72b_tmr() -> None:
    pkt = encode_orbital_wildfire_packet_24b(1766966400, 0.45, 0.52, 0.012, 0.93, 4, 237)
    dec = decode_orbital_wildfire_packet_24b(pkt)
    assert dec["alert_label"] == "WILDFIRE_HOTSPOT"
    audit = audit_exhaustive_seu_resilience(pkt)
    assert audit["crc16_single_bit_seu_caught"] == 192
    assert audit["tmr_single_bit_seu_recovered"] == 576
    print(f"[PASS] Exhaustive SEU audit: CRC-16 192/192 caught, 72B TMR 576/576 recovered.")


def test_exposure_invariance_all_tracks() -> None:
    x1 = make_synth_fire_patch()
    x7 = x1.copy()
    x7[:12] *= 7.5

    # Track 1 pixel & patch feature invariance under exact 7.5x optical gain shift
    pf1 = extract_track1_pixel_features(x1)
    pf7 = extract_track1_pixel_features(x7)
    drift_pf = float(np.max(np.abs(pf7 - pf1)))
    assert drift_pf < 1e-3, f"Track 1 pixel feature drift too large: {drift_pf}"
    ps1 = extract_track1_patch_summary(x1, pf1)
    ps7 = extract_track1_patch_summary(x7, pf7)
    drift_ps = float(np.max(np.abs(ps7 - ps1)))
    assert drift_ps < 1e-3, f"Track 1 patch feature drift too large: {drift_ps}"

    # Track 2 dropout heal sanity
    x_drop = x1.copy()
    x_drop[[0, 1, 2, 4, 5, 10]] = 0.0
    healed, n_dead, swir_deg = werrsoma_channel_dropout_heal(x_drop)
    assert n_dead == 6 and swir_deg is True
    assert float(np.sqrt(np.mean(healed[10] ** 2))) > 0.01

    # Track 3 24-byte Q16.16 core exposure invariance
    seed_24b = encode_seed_24b(
        -int(0.25 * FP_ONE), int(0.08 * FP_ONE), int(1.15 * FP_ONE), int(1.35 * FP_ONE), int(0.60 * FP_ONE), int(0.65 * FP_ONE)
    )
    t3 = Track3WerrNativeModel(tmr_seed_72b=tmr_encode_seed_72b(seed_24b))
    r1 = t3.infer_maps_and_score(x1)
    r7 = t3.infer_maps_and_score(x7)
    drift_t3 = abs(r7["patch_prob"] - r1["patch_prob"])
    assert drift_t3 < 1e-3, f"Track 3 7.5x drift too large: {drift_t3}"
    assert len(r1["packet_24b"]) == 24
    print(f"[PASS] Exact 7.5x exposure invariance: T1_pf={drift_pf:.2e}, T1_ps={drift_ps:.2e}, T3={drift_t3:.2e}")


def test_q16_lean4_parity() -> None:
    # Exact check matching WerrSoma v2 Lean 4 seeds:
    # (65536, 65536) -> esc=2 (unit in Z/9Z); (0, 16384) -> esc=9 (in I_3)
    cx = np.array([65536, 0], dtype=np.int64)
    cy = np.array([65536, 16384], dtype=np.int64)
    esc, in_unit = q16_escape_quad_vec(cx, cy, max_iter=9)
    assert esc.tolist() == [2, 9], f"Unexpected esc: {esc}"
    assert in_unit.tolist() == [True, False], f"Unexpected Z/9Z partition: {in_unit}"
    print("[PASS] Track 3 Q16.16 dM & Z/9Z parity with Lean 4 WerrSomaV2 verified.")


if __name__ == "__main__":
    test_track3_strict_code_independence()
    test_seu_24b_crc16_and_72b_tmr()
    test_exposure_invariance_all_tracks()
    test_q16_lean4_parity()
    print("ALL UNIT & INVARIANCE TESTS PASSED!")
