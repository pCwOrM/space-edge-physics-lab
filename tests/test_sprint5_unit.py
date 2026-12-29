#!/usr/bin/env python3
"""Unit & Invariance Tests for Sprint 5 (`WildfireSpreadTS` 2D+Time Spatiotemporal 3-Track Suite)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from track1_joint_readable_physics.readable_spatiotemporal_wildfire import (
    Track1SpatiotemporalWildfireModel,
    extract_track1_wsts_maps,
)
from track2_hybrid_fusion.hybrid_spatiotemporal_wildfire import (
    Track2HybridSpatiotemporalWildfireSystem,
    tmr_decode_arbitrary,
    werrsoma_wsts_band_dropout_heal,
)
from track3_werr_native.spatiotemporal_werr_native import (
    FP_ONE,
    Track3WerrNativeWSTSModel,
    encode_wsts_seed_24b,
    q16_escape_quad_grid,
    tmr_encode_72b,
)


def test_track3_ast_independence() -> None:
    p = REPO_ROOT / "track3_werr_native" / "spatiotemporal_werr_native.py"
    tree = ast.parse(p.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                assert "track1" not in a.name and "track2" not in a.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert "track1" not in mod and "track2" not in mod
    print("[PASS] Track 3 spatiotemporal AST zero-dependency independence verified.")


def test_gain_invariance_healing_and_full_tmr() -> None:
    rng = np.random.default_rng(20261230)
    H, W = 64, 64
    x_seq = np.abs(rng.normal(2.0, 0.5, size=(2, 23, H, W))).astype(np.float32)
    # Put valid angles (deg) on ch 7, 13, 19 and slope (deg) on ch 12
    x_seq[:, 7] = 180.0
    x_seq[:, 19] = 180.0
    x_seq[:, 12] = 15.0
    x_seq[:, 13] = 90.0

    fire_tm1 = np.zeros((H, W), dtype=np.float32)
    fire_t = np.zeros((H, W), dtype=np.float32)
    fire_tm1[28:35, 28:35] = 1.0
    fire_t[27:37, 27:37] = 1.0

    # Multiply ALL continuous radiometric & weather channels (not angles/slope/fire) by 7.5x
    cont_chs = [0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 14, 15, 17, 18, 20, 21]
    x_75 = x_seq.copy()
    x_75[:, cont_chs] *= 7.5

    f1 = extract_track1_wsts_maps(x_seq, fire_tm1, fire_t)
    f75 = extract_track1_wsts_maps(x_75, fire_tm1, fire_t)
    t1_drift = float(np.max(np.abs(f75 - f1)))
    assert t1_drift < 1e-4, f"Track 1 7.5x gain drift too high: {t1_drift}"

    # Track 1 & Track 2 Full-Weight TMR exhaustive single-bit test (456 B = 3,648 bits!)
    w_eff = rng.normal(0.0, 0.25, size=36).astype(np.float32)
    m1 = Track1SpatiotemporalWildfireModel(w_eff=w_eff, b_eff=-0.4, thresh=0.5)
    sys2 = Track2HybridSpatiotemporalWildfireSystem.from_track1(m1)
    assert sys2.full_tmr_bytes == (36 + 2) * 4 * 3  # 456 bytes!

    n_bits = len(sys2.tmr_head_3x) * 8
    orig_raw, _ = tmr_decode_arbitrary(sys2.tmr_head_3x)
    rec = 0
    for b in range(n_bits):
        ba = bytearray(sys2.tmr_head_3x)
        ba[b // 8] ^= (1 << (b % 8))
        dec, corr = tmr_decode_arbitrary(bytes(ba))
        if dec == orig_raw and corr == 1:
            rec += 1
    assert rec == n_bits, f"Track 2 WSTS TMR failed: {rec}/{n_bits}"

    # Weather outage healing test: zero out observed wind, temp, humidity, precip on day t
    x_out = x_seq.copy()
    x_out[1, [5, 6, 7, 9, 11]] = 0.0
    healed, n_h = werrsoma_wsts_band_dropout_heal(x_out)
    assert n_h == 5, f"Expected 5 healed weather bands, got {n_h}"
    out2 = sys2.predict_and_packetize(x_out, fire_tm1, fire_t)
    assert len(out2["packet_24b"]) == 24 and out2["n_bands_healed"] == 5

    # Track 3 7.5x gain invariance & Lean 4 Q16.16 parity
    s24 = encode_wsts_seed_24b(-int(0.25 * FP_ONE), int(0.05 * FP_ONE), int(1.6 * FP_ONE), int(0.6 * FP_ONE), int(1.1 * FP_ONE), int(0.5 * FP_ONE))
    m3 = Track3WerrNativeWSTSModel(tmr_seed_72b=tmr_encode_72b(s24))
    p3_1 = m3.predict_and_packetize(x_seq, fire_tm1, fire_t)["prob_map"]
    p3_75 = m3.predict_and_packetize(x_75, fire_tm1, fire_t)["prob_map"]
    t3_drift = float(np.max(np.abs(p3_75 - p3_1)))
    assert t3_drift < 1e-4, f"Track 3 7.5x drift too high: {t3_drift}"

    esc, in_u = q16_escape_quad_grid(np.array([65536, 0]), np.array([65536, 16384]))
    assert esc.tolist() == [2, 9] and in_u.tolist() == [True, False]

    # Isolated 1-pixel VIIRS glitch shield verification: a lone hot pixel far from fire must be rejected!
    fire_gl = fire_t.copy()
    fire_gl[5, 5] = 1.0  # isolated glitch with 0 spatial & 0 temporal support
    f_gl = extract_track1_wsts_maps(x_seq, fire_tm1, fire_gl)
    assert float(f_gl[0, 5, 5]) < 1e-6, f"Isolated VIIRS glitch leaked into fire_t_clean: {f_gl[0, 5, 5]}"

    # Edge U-Net SEU bit-flipper safety test (runs whenever PyTorch is installed)
    unet_note = "UNet SEU skipped (no local torch)"
    try:
        from benchmarks.wildfirespreadts.baseline_edge_spatiotemporal_unet import (
            EdgeFireSpreadUNet,
            inject_unet_sram_seu,
        )
        u_m = EdgeFireSpreadUNet(in_ch=46, base=8)
        u_f, nf = inject_unet_sram_seu(u_m, ber=1e-3, seed=42)
        assert nf > 0
        unet_note = f"UNet SEU ({nf} flips) OK"
    except ModuleNotFoundError:
        pass

    print(f"[PASS] Sprint 5 WSTS: 7.5x drift T1={t1_drift:.2e} T3={t3_drift:.2e} | Full TMR {rec}/{n_bits} (100%) | 5-band weather heal OK | Glitch shield OK | {unet_note} | Lean 4 parity OK.")


if __name__ == "__main__":
    test_track3_ast_independence()
    test_gain_invariance_healing_and_full_tmr()
    print("ALL SPRINT 5 UNIT TESTS PASSED!")
