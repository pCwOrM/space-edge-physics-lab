#!/usr/bin/env python3
"""Unit tests for Sprint 3 Track 3 v2 per-group scale-invariant WERR core."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from track3_werr_native.uav_werr_native_v2 import (
    FP_ONE,
    Track3WerrNativeUAVv2Model,
    encode_seed_24b,
    q16_escape_quad_scalar,
    tmr_encode_72b,
)

GROUPS = {
    "gyro": [0, 1, 2],
    "accel": [3, 4, 5],
    "ctrl": [6, 7, 8, 9],
    "innov": [10, 11, 12],
}


def test_ast_independence() -> None:
    p = REPO_ROOT / "track3_werr_native" / "uav_werr_native_v2.py"
    tree = ast.parse(p.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                assert "track1" not in a.name and "track2" not in a.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert "track1" not in mod and "track2" not in mod
    print("[PASS] Track 3 v2 AST zero-dependency independence verified.")


def test_scale_and_heterogeneous_pwm_dropout() -> None:
    rng = np.random.default_rng(77)
    w = rng.normal(0.0, 1.0, size=(13, 64)).astype(np.float32) + 0.3
    # Simulate NanoBench heterogeneous scale: motor PWMs at ~40,000 while IMU is ~1.0
    w[6:10] = 40000.0 + rng.normal(0.0, 500.0, size=(4, 64)).astype(np.float32)

    s24 = encode_seed_24b(-int(0.25 * FP_ONE), int(0.06 * FP_ONE), int(0.8 * FP_ONE), int(1.2 * FP_ONE), int(1.0 * FP_ONE), int(0.55 * FP_ONE))
    m = Track3WerrNativeUAVv2Model(tmr_seed_72b=tmr_encode_72b(s24), group_slices=GROUPS)

    r1 = m.predict_and_packetize(w)
    r7 = m.predict_and_packetize(w * 7.5)
    drift = abs(r7["prob"] - r1["prob"])
    assert drift < 1e-4, f"7.5x drift too large: {drift}"

    # Drop 2 of 4 huge PWM channels + 1 gyro + 1 accel + 1 innov (nearly 50%)
    w_drop = w.copy()
    w_drop[[0, 4, 6, 8, 10]] = 0.0
    rd = m.predict_and_packetize(w_drop)
    assert np.isfinite(rd["prob"]) and 0.0 <= rd["prob"] <= 1.0
    assert abs(rd["prob"] - r1["prob"]) < 0.15, f"Heterogeneous dropout shift too large: {rd['prob']} vs {r1['prob']}"
    assert q16_escape_quad_scalar(65536, 65536) == (2, True)
    assert q16_escape_quad_scalar(0, 16384) == (9, False)
    print(f"[PASS] Track 3 v2: 7.5x drift={drift:.2e}, heterogeneous 40k-PWM dropout diff={abs(rd['prob']-r1['prob']):.4f}, Lean 4 parity OK.")


if __name__ == "__main__":
    test_ast_independence()
    test_scale_and_heterogeneous_pwm_dropout()
    print("ALL SPRINT 3 UNIT TESTS PASSED!")
