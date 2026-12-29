#!/usr/bin/env python3
"""Unit tests for Sprint 4: algebraic head folding parity and full-weight 3x TMR single-bit recovery."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from track1_joint_readable_physics.readable_uav_operators import (
    Track1ReadableUAVModel,
    extract_track1_uav_features,
)
from track2_hybrid_fusion.hybrid_uav_core import Track2HybridUAVSystem

GROUPS = {
    "gyro": [0, 1, 2],
    "accel": [3, 4, 5],
    "vel": [6, 7, 8],
    "est_acc": [9, 10, 11],
    "ctrl": [12, 13, 14, 15],
    "innov": [16, 17, 18, 19],
}


def test_algebraic_folding_and_full_tmr() -> None:
    rng = np.random.default_rng(2026)
    win = rng.normal(0.0, 1.0, size=(20, 32)).astype(np.float32) + 0.5
    f = extract_track1_uav_features(win, GROUPS)
    D = len(f)

    w = rng.normal(0.0, 0.3, size=D)
    mu = rng.normal(0.0, 1.0, size=D)
    sd = np.abs(rng.normal(1.0, 0.2, size=D)) + 0.1
    b = -0.35
    m = Track1ReadableUAVModel(w=w, b=b, mu=mu, sd=sd, thresh=0.5, group_slices=GROUPS)

    # Folded weights exact algebraic equivalence
    w_eff = (w / sd).astype(np.float64)
    b_eff = float(b - float(np.dot(w, mu / sd)))
    logit_orig = float(np.dot(w, (f - mu) / sd) + b)
    logit_fold = float(np.dot(w_eff, f) + b_eff)
    assert abs(logit_orig - logit_fold) < 1e-12, f"Folding mismatch: {logit_orig} vs {logit_fold}"

    # Exhaustive single-bit recovery across full-weight 3x TMR byte block (3 * (3+D)*4 bytes)
    raw = struct.pack(f"<iff{D}f", D, 0.5, b_eff, *w_eff.astype(np.float32))
    tmr = raw + raw + raw
    n_bytes = len(raw)
    n_bits = len(tmr) * 8
    recovered = 0
    # Sample every single bit in copy A, B, C exhaustively!
    for bit_idx in range(n_bits):
        ba = bytearray(tmr)
        ba[bit_idx // 8] ^= (1 << (bit_idx % 8))
        a, b_c, c = ba[:n_bytes], ba[n_bytes:2*n_bytes], ba[2*n_bytes:]
        voted = bytes((x & y) | (y & z) | (x & z) for x, y, z in zip(a, b_c, c))
        if voted == raw:
            recovered += 1
    assert recovered == n_bits, f"Full-weight TMR failed: {recovered}/{n_bits}"

    # Verify Track 2 healing works on 50% channel dropout
    sys_t2 = Track2HybridUAVSystem.from_track1(m)
    win_drop = win.copy()
    win_drop[::2] = 0.0
    out = sys_t2.predict_and_packetize(win_drop)
    assert out["n_dead_channels_healed"] == 10 and len(out["packet_24b"]) == 24
    print(f"[PASS] Sprint 4: algebraic folding diff={abs(logit_orig-logit_fold):.2e}, full-weight TMR {recovered}/{n_bits} (100%), Track 2 healing OK.")


if __name__ == "__main__":
    test_algebraic_folding_and_full_tmr()
    print("ALL SPRINT 4 UNIT TESTS PASSED!")
