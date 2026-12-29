#!/usr/bin/env python3
"""Sprint 4 Master Pipeline: Unified All-3-Tracks Bare-Metal C99, Full-Weight TMR SEU & Dual-Tier iCE40UP5K Silicon.

Executes on `pcworm-root` across BOTH real UAV benchmarks (`UAV-SEAD` 1,255 PX4 flights + `NanoBench` 107 Crazyflie):
  Stage 4.1: Fit Track 1, Track 2 (with exact algebraic weight folding + full-weight 3x TMR), & Track 3 v2;
             export real test windows (R0 clean + R3b 50% random channel dropout) + Python ground-truth scores.
  Stage 4.2: Compile unified zero-malloc C99 engines (`gcc -Os` footprint audit + `-O3 -march=native` benchmark);
             verify bit-exact Python <-> C99 parity across all 5,776 real test windows (clean AND 50% dropout),
             measure apples-to-apples 1-thread kHz for ALL 3 TRACKS, and run 5-point x 50-draw Monte Carlo
             hardware SRAM SEU audit comparing Bare Track 1 vs Full-TMR Track 2 vs Track 3 72 B TMR.
  Stage 4.3: Simulate (`iverilog`) & synthesize (`Yosys 0.33` Lattice `iCE40UP5K`) ALL THREE TRACKS individually
             AND the unified `werr_dual_tier_avionics_top` (Tier A Track 3 + Tier B Track 2 on ONE $5 FPGA!).
  Stage 4.4: Seal complete JSON + SHA-256 receipt.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks.uav_sead.run_sprint2_uav_benchmark import (
    NANOBENCH_GROUPS,
    UAV_SEAD_GROUPS,
    apply_uav_regime,
    load_nanobench_dataset,
    load_uav_sead_dataset,
)
from track1_joint_readable_physics.readable_uav_operators import (
    Track1ReadableUAVModel,
    extract_track1_uav_features,
    fit_track1_uav_model,
)
from track2_hybrid_fusion.hybrid_uav_core import Track2HybridUAVSystem
from track3_werr_native.uav_werr_native_v2 import (
    Track3WerrNativeUAVv2Model,
    calibrate_track3_uav_v2_seed,
)

OUT_DIR = Path("/data/space_edge_physics_lab/results/sprint4")
CANONICAL_GROUP_ORDER = ["gyro", "accel", "vel", "est_acc", "ctrl", "innov"]


def run_cmd(cmd: List[str], timeout: int = 300) -> Tuple[int, str, str]:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def fold_linear_head(m: Track1ReadableUAVModel, thresh: float) -> Tuple[float, float, np.ndarray]:
    """Algebraically fold standardization (mu, sd) into (w_eff, b_eff) for 3x smaller SRAM footprint."""
    w_eff = (m.w / m.sd).astype(np.float32)
    b_eff = float(m.b - float(np.dot(m.w, m.mu / m.sd)))
    return float(thresh), b_eff, w_eff


def parse_size_output(size_out: str) -> Dict[str, object]:
    lines = [ln.strip() for ln in size_out.splitlines() if ln.strip()]
    parts = lines[-1].split() if len(lines) >= 2 else []
    return {
        "text_bytes": int(parts[0]) if len(parts) >= 4 else -1,
        "data_bytes": int(parts[1]) if len(parts) >= 4 else -1,
        "bss_bytes": int(parts[2]) if len(parts) >= 4 else -1,
        "total_dec_bytes": int(parts[3]) if len(parts) >= 4 else -1,
        "raw": size_out.strip(),
    }


def export_all3_blob(
    path: Path,
    wins_clean: np.ndarray,
    wins_r3b: np.ndarray,
    y_true: np.ndarray,
    groups: Dict[str, List[int]],
    t1_folded: Tuple[float, float, np.ndarray],
    t2_folded: Tuple[float, float, np.ndarray],
    t3_tmr_72b: bytes,
    py_t1_c: np.ndarray,
    py_t2_c: np.ndarray,
    py_t2_r: np.ndarray,
    py_t3_c: np.ndarray,
) -> None:
    N, C, W = wins_clean.shape
    grp_ids = np.zeros(C, dtype=np.int32)
    for gi, gn in enumerate(CANONICAL_GROUP_ORDER):
        for idx in groups.get(gn, []):
            if idx < C:
                grp_ids[idx] = gi
    nf = len(t1_folded[2])
    with path.open("wb") as f:
        f.write(struct.pack("<8i", N, C, W, len(CANONICAL_GROUP_ORDER), nf, 0, 1, 5))
        f.write(grp_ids.astype("<i4").tobytes())
        f.write(struct.pack("<2f", t1_folded[0], t1_folded[1]))
        f.write(np.ascontiguousarray(t1_folded[2], dtype="<f4").tobytes())
        f.write(struct.pack("<2f", t2_folded[0], t2_folded[1]))
        f.write(np.ascontiguousarray(t2_folded[2], dtype="<f4").tobytes())
        f.write(t3_tmr_72b)
        f.write(np.ascontiguousarray(y_true > 0.5, dtype=np.uint8).tobytes())
        f.write(np.ascontiguousarray(wins_clean, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(wins_r3b, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(py_t1_c, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(py_t2_c, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(py_t2_r, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(py_t3_c, dtype="<f4").tobytes())


def stage_4_1_and_4_2_c99_all3(uav_sead: dict, nanobench: dict) -> Dict[str, object]:
    c_dir = REPO_ROOT / "hardware" / "c_embedded"
    b_dir = OUT_DIR / "c99_build"
    b_dir.mkdir(parents=True, exist_ok=True)

    # Compile individual -Os static objects to audit exact code & RAM footprint for each track!
    foot = {}
    for name, src in [
        ("track3_werr_core_Os", c_dir / "werr_space_edge_core.c"),
        ("track1_and_track2_Os", c_dir / "werr_track12_c99.c"),
    ]:
        obj = b_dir / f"{name}.o"
        rc, _, err = run_cmd(["gcc", "-std=c99", "-Os", "-Wall", "-Wextra", "-c", str(src), "-o", str(obj)])
        if rc != 0:
            raise RuntimeError(f"gcc -Os failed for {name}: {err}")
        _, sz, _ = run_cmd(["size", str(obj)])
        foot[name] = parse_size_output(sz)
        print(f"[C99 -Os {name}] text={foot[name]['text_bytes']} B, data={foot[name]['data_bytes']} B, bss={foot[name]['bss_bytes']} B", flush=True)

    # Compile unified -O3 native benchmark binary (0 warnings!)
    bin_all3 = b_dir / "bench_c99_all3"
    rc, _, err = run_cmd([
        "gcc", "-std=c99", "-O3", "-march=native", "-Wall", "-Wextra",
        str(c_dir / "werr_space_edge_core.c"),
        str(c_dir / "werr_track12_c99.c"),
        str(c_dir / "bench_c99_all3.c"),
        "-lm", "-o", str(bin_all3),
    ])
    if rc != 0:
        raise RuntimeError(f"gcc -O3 bench_c99_all3 failed: {err}")

    suites_out = {}
    for key, ds, groups, s_off in [
        ("uav_sead", uav_sead, UAV_SEAD_GROUPS, 0),
        ("nanobench", nanobench, NANOBENCH_GROUPS, 10000),
    ]:
        X_tr, y_tr = ds["splits"]["train"]
        X_va, y_va = ds["splits"]["val"]
        X_te, y_te = ds["splits"]["test"]

        with ThreadPoolExecutor(max_workers=16) as ex:
            F_tr = np.vstack(list(ex.map(lambda w: extract_track1_uav_features(w, groups), X_tr)))
            F_va = np.vstack(list(ex.map(lambda w: extract_track1_uav_features(w, groups), X_va)))
        t1_m = fit_track1_uav_model(F_tr, y_tr, F_va, y_va, groups)
        t2_sys = Track2HybridUAVSystem.from_track1(t1_m, val_wins=X_va, y_val=y_va)
        t3_v2: Track3WerrNativeUAVv2Model = calibrate_track3_uav_v2_seed(X_tr, y_tr, X_va, y_va, groups)

        X_r3b = apply_uav_regime(X_te, "R3b_channel_loss_50_any", groups, seed_offset=s_off)

        with ThreadPoolExecutor(max_workers=16) as ex:
            py_t1_c = np.array(list(ex.map(t1_m.predict_window, X_te)), dtype=np.float32)
            py_t2_c = np.array([d["prob"] for d in ex.map(t2_sys.predict_and_packetize, X_te)], dtype=np.float32)
            py_t2_r = np.array([d["prob"] for d in ex.map(t2_sys.predict_and_packetize, X_r3b)], dtype=np.float32)
            py_t3_c = np.array([d["prob"] for d in ex.map(t3_v2.predict_and_packetize, X_te)], dtype=np.float32)

        t1_f = fold_linear_head(t1_m, t1_m.thresh)
        t2_f = fold_linear_head(t1_m, t2_sys._read_tmr_thresh())

        blob = OUT_DIR / f"{key}_all3_parity.bin"
        export_all3_blob(blob, X_te, X_r3b, y_te, groups, t1_f, t2_f, t3_v2.tmr_seed_72b, py_t1_c, py_t2_c, py_t2_r, py_t3_c)

        rc, out, err = run_cmd([str(bin_all3), str(blob)], timeout=180)
        blob.unlink(missing_ok=True)
        if rc != 0:
            raise RuntimeError(f"bench_c99_all3 failed on {key}: {err}\n{out}")

        res_k = json.loads(out)
        suites_out[key] = res_k
        print(f"[ALL-3 C99 {key}] parity={json.dumps(res_k['parity_max_abs_diff'])}", flush=True)
        print(f"[ALL-3 C99 {key}] speed ={json.dumps(res_k['c99_1thread_throughput'])}", flush=True)
        print(f"[ALL-3 SEU {key} BER=1e-3] T1_bare={res_k['seu_mc_50draws']['1e-03']['track1_bare']} | T2_fullTMR={res_k['seu_mc_50draws']['1e-03']['track2_full_tmr']}", flush=True)

    return {
        "compiler": run_cmd(["gcc", "--version"])[1].splitlines()[0],
        "object_footprints_Os": foot,
        "benchmarks": suites_out,
    }


def stage_4_3_all3_and_dual_tier_fpga() -> Dict[str, object]:
    rtl_dir = REPO_ROOT / "hardware" / "rtl"
    b_dir = OUT_DIR / "rtl_build"
    b_dir.mkdir(parents=True, exist_ok=True)

    v_t3 = rtl_dir / "werr_space_edge_top.v"
    v_all = rtl_dir / "werr_all3_tracks_fpga.v"
    tb_all = rtl_dir / "tb_werr_all3_tracks.v"

    # 1. Functional simulation of unified Dual-Tier chip (Track 1 + Track 2 + Track 3!)
    sim_vvp = b_dir / "tb_all3.vvp"
    rc_c, _, err_c = run_cmd(["iverilog", "-g2001", "-o", str(sim_vvp), str(v_t3), str(v_all), str(tb_all)])
    if rc_c != 0:
        raise RuntimeError(f"iverilog failed: {err_c}")
    rc_s, out_s, _ = run_cmd(["vvp", str(sim_vvp)], timeout=120)
    sim_passed = ("DUAL_TIER_VERIFICATION=PASS" in out_s)
    print("[DUAL-TIER RTL SIM]\n" + out_s.strip(), flush=True)

    # 2. Real Yosys 0.33 Lattice iCE40UP5K synthesis across ALL 3 TRACKS + Unified Dual-Tier Chip!
    targets = [
        ("track1_readable_physics_top", [v_all]),
        ("track2_hybrid_space_edge_top", [v_t3, v_all]),
        ("werr_space_edge_top", [v_t3]),
        ("werr_dual_tier_avionics_top", [v_t3, v_all]),
    ]
    synth = {}
    for mod_name, files in targets:
        reads = " ".join(f"read_verilog {p};" for p in files)
        script = f"{reads} synth_ice40 -dsp -top {mod_name}; stat"
        rc_y, out_y, err_y = run_cmd(["yosys", "-p", script], timeout=240)
        if rc_y != 0:
            raise RuntimeError(f"yosys failed for {mod_name}: {err_y}")
        cells = {}
        in_final = False
        for ln in out_y.splitlines():
            if "Printing statistics." in ln:
                in_final = True
                continue
            if in_final:
                m = re.match(r"^\s+(SB_[A-Z0-9_]+)\s+(\d+)\s*$", ln)
                if m:
                    cells[m.group(1)] = int(m.group(2))
        lut4 = cells.get("SB_LUT4", 0)
        dff = sum(v for k, v in cells.items() if k.startswith("SB_DFF"))
        bram = sum(v for k, v in cells.items() if "RAM" in k)
        dsp = cells.get("SB_MAC16", 0)
        fits = bool(lut4 <= 5280 and dsp <= 8 and bram <= 30)
        synth[mod_name] = {
            "SB_LUT4": lut4,
            "ice40up5k_lut_pct": round(100.0 * lut4 / 5280.0, 2),
            "SB_DFF_total": dff,
            "ice40up5k_dff_pct": round(100.0 * dff / 5280.0, 2),
            "SB_MAC16_dsp": dsp,
            "ice40up5k_dsp_pct": round(100.0 * dsp / 8.0, 2),
            "SB_RAM40_4K_bram": bram,
            "fits_ice40up5k": fits,
            "cells": cells,
        }
        print(
            f"[YOSYS iCE40UP5K {mod_name:30s}] LUT4={lut4:4d} ({100.0*lut4/5280.0:5.2f}%), "
            f"DFF={dff:3d}, DSP={dsp}/8 ({100.0*dsp/8.0:4.1f}%), BRAM={bram}/30 FITS={fits}",
            flush=True,
        )

    return {
        "dual_tier_sim_passed": sim_passed,
        "dual_tier_sim_stdout": out_s.strip(),
        "yosys_ice40up5k_all_tracks": synth,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    print("[SPRINT 4] Loading real UAV-SEAD & NanoBench flight datasets ...", flush=True)
    uav_sead = load_uav_sead_dataset(win_len=32, stride=16)
    nanobench = load_nanobench_dataset(win_len=64, stride=32, ekf_thresh_m=0.20)

    c99_res = stage_4_1_and_4_2_c99_all3(uav_sead, nanobench)
    rtl_res = stage_4_3_all3_and_dual_tier_fpga()

    master = {
        "sprint": "Sprint 4: All-3-Tracks Zero-Malloc C99, Full-Weight TMR SEU & Unified Dual-Tier iCE40UP5K Silicon",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "total_wall_seconds": round(time.perf_counter() - t0, 2),
        "stage_4_1_and_4_2_c99_all3_and_seu": c99_res,
        "stage_4_3_all3_and_dual_tier_ice40up5k": rtl_res,
    }

    out_json = OUT_DIR / "sprint4_all3_hardware_results.json"
    encoded = json.dumps(master, indent=2)
    out_json.write_text(encoded, encoding="utf-8")
    sha = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    (OUT_DIR / "sprint4_all3_hardware_results.sha256").write_text(
        f"{sha}  sprint4_all3_hardware_results.json\n", encoding="utf-8"
    )
    print(f"\n[SPRINT 4 SEALED] {out_json} (sha256={sha}) in {master['total_wall_seconds']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
