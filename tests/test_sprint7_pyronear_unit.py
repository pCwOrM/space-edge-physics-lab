"""Unit and parity audit for Sprint 7 PyroNear Early Smoke Detection modules & Executive Cockpit bundle."""

import base64
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from track1_joint_readable_physics.readable_pyronear_smoke import (
    GRID_H,
    GRID_W,
    IMG_H,
    IMG_W,
    N_FEATS,
    extract_track1_pyronear_features,
    fit_track1_pyronear_model,
)
from track2_hybrid_fusion.hybrid_pyronear_smoke import (
    Track2HybridPyroNearSystem,
    werrsoma_rgb_camera_heal,
)
from track2_hybrid_fusion.orbital_packet_24b import decode_orbital_wildfire_packet_24b
from track3_werr_native.pyronear_werr_native import (
    SEED_BYTES,
    TMR_BYTES,
    encode_smoke_seed_24b,
    extract_werr_optical_ei,
    tmr_decode_72b,
    tmr_encode_72b,
)


def test_patch_p6_exposure_invariance():
    rng = np.random.default_rng(7)
    # Realistic sky-horizon-forest gradient + localized plume patch
    y = np.linspace(0.0, 1.0, IMG_H, dtype=np.float32)[:, None, None]
    x = np.linspace(0.0, 1.0, IMG_W, dtype=np.float32)[None, :, None]
    sky = np.array([0.45, 0.62, 0.85], dtype=np.float32) * (1.0 - y)
    forest = np.array([0.14, 0.28, 0.12], dtype=np.float32) * y
    img = np.clip(sky + forest + 0.08 * np.sin(6.0 * x) + rng.uniform(0.0, 0.06, size=(IMG_H, IMG_W, 3)), 0.05, 0.95).astype(np.float32)
    f_base = extract_track1_pyronear_features(img)
    f_scaled = extract_track1_pyronear_features(img * 2.75)
    assert f_base.shape == (GRID_H, GRID_W, N_FEATS)
    assert float(np.max(np.abs(f_base - f_scaled))) < 5e-3


def test_werrsoma_rgb_heal_and_tmr_footprints():
    rng = np.random.default_rng(11)
    img = rng.uniform(0.1, 0.8, size=(IMG_H, IMG_W, 3)).astype(np.float32)
    img[:, :, 2] = 0.0
    healed, n_h = werrsoma_rgb_camera_heal(img)
    assert n_h >= 1
    assert float(np.mean(healed[:, :, 2])) > 0.1

    F = np.stack([extract_track1_pyronear_features(healed) for _ in range(4)], axis=0)
    Y = np.zeros((4, GRID_H, GRID_W), dtype=np.uint8)
    Y[:, 4, 7] = 1
    m1 = fit_track1_pyronear_model(F, Y)
    m2 = Track2HybridPyroNearSystem.from_track1(m1)
    assert m1.raw_head_bytes == 148
    assert m2.full_tmr_bytes == 456
    pkt = m2.emit_alert_packet_24b(m2.predict_from_features(F[0]), timestamp_s=1750000000)
    assert len(pkt) == 24
    dec = decode_orbital_wildfire_packet_24b(pkt)
    assert isinstance(dec["crc16"], int)


def test_track3_24b_tmr_and_sealed_bundle():
    s24 = encode_smoke_seed_24b(1300, 900, 1100, -200, 100, 2400)
    assert len(s24) == SEED_BYTES == 24
    t72 = bytearray(tmr_encode_72b(s24))
    assert len(t72) == TMR_BYTES == 72
    t72[3] ^= 0x55  # single-copy corruption
    assert tmr_decode_72b(bytes(t72)) == (1300, 900, 1100, -200, 100, 2400)

    res_path = REPO_ROOT / "results" / "sprint7_pyronear" / "sprint7_pyronear_results.json"
    sha_path = REPO_ROOT / "results" / "sprint7_pyronear" / "sprint7_pyronear_results.sha256"
    js_path = REPO_ROOT / "demo" / "pyronear_executive_data.js"
    assert res_path.exists() and sha_path.exists() and js_path.exists()
    actual_sha = hashlib.sha256(res_path.read_bytes()).hexdigest()
    expected_sha = sha_path.read_text(encoding="utf-8").split()[0]
    assert actual_sha == expected_sha

    js_txt = js_path.read_text(encoding="utf-8")
    payload = json.loads(js_txt[js_txt.index("{") : js_txt.rindex("}") + 1])
    assert payload["meta"]["sealed_sha256"] == actual_sha
    assert len(payload["scenes"]) == 6
    for sc in payload["scenes"]:
        pkt = bytes.fromhex(sc["packet_24b_hex"])
        assert len(pkt) == 24
        assert isinstance(decode_orbital_wildfire_packet_24b(pkt)["crc16"], int)
        for rk, rd in sc["regimes"].items():
            for k in ("cnn_b64", "track1_b64", "track2_b64", "track3_b64"):
                assert len(base64.b64decode(rd[k])) == GRID_H * GRID_W


if __name__ == "__main__":
    test_patch_p6_exposure_invariance()
    test_werrsoma_rgb_heal_and_tmr_footprints()
    test_track3_24b_tmr_and_sealed_bundle()
    print("ALL SPRINT 7 PYRONEAR UNIT & SEALED PARITY TESTS PASSED.")
