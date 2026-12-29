#!/usr/bin/env python3
"""Unit & invariance tests for Sprint 2 UAV three-track modules (AST independence, 7.5x invariance, SEU)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

UAV_SEAD_GROUPS = {
    "gyro": [0, 1, 2],
    "accel": [3, 4, 5],
    "vel": [6, 7, 8],
    "est_acc": [9, 10, 11],
    "ctrl": [12, 13, 14, 15],
    "innov": [16, 17, 18, 19],
}
from track1_joint_readable_physics.readable_uav_operators import extract_track1_uav_features
from track2_hybrid_fusion.hybrid_uav_core import werrsoma_uav_channel_dropout_heal
from track3_werr_native.uav_werr_native import (
    FP_ONE,
    Track3WerrNativeUAVModel,
    encode_uav_seed_24b,
    q16_escape_quad_scalar,
    tmr_encode_seed_72b,
)


def test_track3_uav_strict_independence() -> None:
    p = REPO_ROOT / "track3_werr_native" / "uav_werr_native.py"
    tree = ast.parse(p.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                assert "track1" not in a.name and "track2" not in a.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert "track1" not in mod and "track2" not in mod
    print("[PASS] Track 3 UAV strict zero-dependency independence verified via AST.")


def test_uav_7p5x_scale_invariance_and_dropout() -> None:
    rng = np.random.default_rng(123)
    w = rng.normal(0.0, 1.0, size=(20, 32)).astype(np.float32) + 0.5
    w_7p5 = w * 7.5

    f1 = extract_track1_uav_features(w, UAV_SEAD_GROUPS)
    f7 = extract_track1_uav_features(w_7p5, UAV_SEAD_GROUPS)
    d_t1 = float(np.max(np.abs(f7 - f1)))
    assert d_t1 < 1e-3, f"Track 1 UAV 7.5x drift too large: {d_t1}"

    w_drop = w.copy()
    w_drop[[0, 2, 4, 6, 8, 10, 12, 14, 16, 18]] = 0.0
    healed, n_dead = werrsoma_uav_channel_dropout_heal(w_drop, UAV_SEAD_GROUPS)
    assert n_dead == 10
    assert float(np.min(np.sqrt(np.mean(healed * healed, axis=-1)))) > 1e-3

    seed_24b = encode_uav_seed_24b(
        -int(0.25 * FP_ONE), int(0.06 * FP_ONE), int(1.2 * FP_ONE), int(0.8 * FP_ONE), int(1.1 * FP_ONE), int(0.55 * FP_ONE)
    )
    t3 = Track3WerrNativeUAVModel(tmr_seed_72b=tmr_encode_seed_72b(seed_24b), group_slices=UAV_SEAD_GROUPS)
    r1 = t3.predict_and_packetize(w)
    r7 = t3.predict_and_packetize(w_7p5)
    d_t3 = abs(r7["prob"] - r1["prob"])
    assert d_t3 < 1e-3, f"Track 3 UAV 7.5x drift too large: {d_t3}"
    assert len(r1["packet_24b"]) == 24

    # Exact Lean 4 Q16.16 parity check
    assert q16_escape_quad_scalar(65536, 65536) == (2, True)
    assert q16_escape_quad_scalar(0, 16384) == (9, False)
    print(f"[PASS] UAV 7.5x scale-drift invariance: T1={d_t1:.2e}, T3={d_t3:.2e} | 50% dropout heal OK | Lean 4 Q16.16 parity OK.")


if __name__ == "__main__":
    test_track3_uav_strict_independence()
    test_uav_7p5x_scale_invariance_and_dropout()
    print("ALL SPRINT 2 UAV UNIT TESTS PASSED!")
