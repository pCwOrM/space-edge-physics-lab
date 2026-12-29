#!/usr/bin/env python3
"""Sprint 3 Master Pipeline: Track 3 v2 Per-Group, Bare-Metal C99, Verilog iCE40UP5K RTL & 5-Seed SEU Suite.

Designed to run fully detached (`nohup setsid`) on `pcworm-root`, writing live stage heartbeats
to `/data/space_edge_physics_lab/results/sprint3/sprint3_status.json` and sealing all verified
results to `/data/space_edge_physics_lab/results/sprint3/sprint3_master_results.json` + `.sha256`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch

THIS_FILE = Path(__file__).resolve()
REPO_ROOT = THIS_FILE.parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks.uav_sead.baseline_edge_tcn import (
    inject_tcn_sram_seu,
    train_edge_tcn_baseline,
)
from benchmarks.uav_sead.run_sprint2_uav_benchmark import (
    NANOBENCH_GROUPS,
    REGIME_SEEDS,
    UAV_SEAD_GROUPS,
    apply_uav_regime,
    compute_ap,
    compute_auroc,
    compute_f1_prec_rec,
    load_nanobench_dataset,
    load_uav_sead_dataset,
)
from track1_joint_readable_physics.readable_uav_operators import (
    extract_track1_uav_features,
    fit_track1_uav_model,
)
from track2_hybrid_fusion.hybrid_uav_core import Track2HybridUAVSystem
from track3_werr_native.uav_werr_native_v2 import (
    Track3WerrNativeUAVv2Model,
    calibrate_track3_uav_v2_seed,
)

OUT_DIR = Path("/data/space_edge_physics_lab/results/sprint3")
STATUS_FILE = OUT_DIR / "sprint3_status.json"
SEED = 20261229


def write_status(stage: str, state: str, details: Dict[str, object] | None = None) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(),
        "stage": stage,
        "state": state,
        "details": details or {},
    }
    STATUS_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[STATUS] stage={stage} state={state} {json.dumps(details or {})}", flush=True)


def run_cmd(cmd: List[str], cwd: Path | None = None, timeout: int = 300) -> Tuple[int, str, str]:
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def export_c99_parity_blob(
    path: Path,
    wins: np.ndarray,
    group_slices: Dict[str, List[int]],
    tmr_72b: bytes,
    py_scores: np.ndarray,
) -> None:
    N, C, W = wins.shape
    gnames = list(group_slices.keys())
    grp_ids = np.zeros(C, dtype=np.int32)
    for gi, gn in enumerate(gnames):
        for idx in group_slices[gn]:
            if idx < C:
                grp_ids[idx] = gi
    gyro_gid = gnames.index("gyro") if "gyro" in gnames else -1
    accel_gid = gnames.index("accel") if "accel" in gnames else -1
    innov_gid = gnames.index("innov") if "innov" in gnames else -1
    with path.open("wb") as f:
        f.write(struct.pack("<7i", N, C, W, len(gnames), gyro_gid, accel_gid, innov_gid))
        f.write(grp_ids.astype("<i4").tobytes())
        f.write(tmr_72b)
        f.write(np.ascontiguousarray(wins, dtype="<f4").tobytes())
        f.write(np.ascontiguousarray(py_scores, dtype="<f4").tobytes())


def paired_bootstrap_ci(y_true: np.ndarray, s_a: np.ndarray, s_b: np.ndarray, n_boot: int = 1000, seed: int = 42) -> Dict[str, float]:
    """Bootstrap 95% CI for AUROC difference (s_a - s_b) on paired test windows."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    diffs = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        if np.sum(yt) == 0 or np.sum(yt) == n:
            diffs[b] = 0.0
        else:
            diffs[b] = compute_auroc(yt, s_a[idx]) - compute_auroc(yt, s_b[idx])
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return {
        "delta_auroc_mean": round(float(np.mean(diffs)), 4),
        "ci95_lo": round(float(lo), 4),
        "ci95_hi": round(float(hi), 4),
        "prob_a_gt_b": round(float(np.mean(diffs > 0.0)), 4),
    }


def stage_3_1_track3_v2(uav_sead: dict, nanobench: dict) -> Tuple[Dict[str, object], Dict[str, object]]:
    write_status("3.1_track3_v2", "RUNNING")
    out_v2: Dict[str, object] = {}
    artifacts: Dict[str, object] = {}

    for key, ds, groups, s_off in [
        ("uav_sead", uav_sead, UAV_SEAD_GROUPS, 0),
        ("nanobench", nanobench, NANOBENCH_GROUPS, 10000),
    ]:
        X_tr, y_tr = ds["splits"]["train"]
        X_va, y_va = ds["splits"]["val"]
        X_te, y_te = ds["splits"]["test"]

        t0 = time.perf_counter()
        m_v2: Track3WerrNativeUAVv2Model = calibrate_track3_uav_v2_seed(X_tr, y_tr, X_va, y_va, groups)
        cal_s = time.perf_counter() - t0
        th = m_v2._unpack_seed()[5] / 65536.0

        # Evaluate across all 6 stress regimes
        reg_res = {}
        clean_scores = None
        for regime in REGIME_SEEDS:
            X_reg = apply_uav_regime(X_te, regime, groups, seed_offset=s_off)
            with ThreadPoolExecutor(max_workers=16) as ex:
                preds = list(ex.map(m_v2.predict_and_packetize, X_reg))
            sc = np.array([r["prob"] for r in preds], dtype=np.float64)
            if regime == "R0_clean":
                clean_scores = sc
            m = compute_f1_prec_rec(y_te, sc >= th)
            reg_res[regime] = {
                "auroc": round(compute_auroc(y_te, sc), 4),
                "ap": round(compute_ap(y_te, sc), 4),
                **m,
                "packets_24b_verified": sum(1 for r in preds if len(r["packet_24b"]) == 24),
            }
            print(f"  [T3v2 {key:9s} | {regime:23s}] AUROC={reg_res[regime]['auroc']:.4f} AP={reg_res[regime]['ap']:.4f} F1={reg_res[regime]['f1']:.4f}", flush=True)

        stress_keys = [r for r in REGIME_SEEDS if r != "R0_clean"]
        mean_stress_auc = round(float(np.mean([reg_res[r]["auroc"] for r in stress_keys])), 4)

        # 7.5x scale drift check
        w0 = X_te[0]
        d75 = abs(m_v2.predict_and_packetize(w0 * 7.5)["prob"] - m_v2.predict_and_packetize(w0)["prob"])

        # Export binary test blob for bit-exact C99 parity verification
        blob_path = OUT_DIR / f"{key}_t3v2_c99_parity.bin"
        export_c99_parity_blob(blob_path, X_te, groups, m_v2.tmr_seed_72b, clean_scores)

        out_v2[key] = {
            "core_storage_bytes": m_v2.core_storage_bytes,
            "tmr_storage_bytes": m_v2.tmr_storage_bytes,
            "seed_q16": list(m_v2._unpack_seed()),
            "calibrate_seconds": round(cal_s, 2),
            "scale_drift_7p5x_abs": round(d75, 8),
            "mean_stress_auroc_r1_r4": mean_stress_auc,
            "regimes": reg_res,
        }
        artifacts[key] = {"model_v2": m_v2, "blob_path": blob_path, "clean_scores": clean_scores}

    write_status("3.1_track3_v2", "DONE", {k: v["mean_stress_auroc_r1_r4"] for k, v in out_v2.items()})
    return out_v2, artifacts


def stage_3_2_c99_baremetal(artifacts: dict) -> Dict[str, object]:
    write_status("3.2_c99_baremetal", "RUNNING")
    c_dir = REPO_ROOT / "hardware" / "c_embedded"
    build_dir = OUT_DIR / "c99_build"
    build_dir.mkdir(parents=True, exist_ok=True)

    # 1. Size-optimized (-Os) static object footprint audit for STM32F4 / Cortex-M4 / TURQ NPU host MCU
    obj_os = build_dir / "werr_space_edge_core_Os.o"
    rc, _, err = run_cmd(["gcc", "-std=c99", "-Os", "-Wall", "-Wextra", "-c", str(c_dir / "werr_space_edge_core.c"), "-o", str(obj_os)])
    if rc != 0:
        raise RuntimeError(f"gcc -Os failed: {err}")
    _, size_out, _ = run_cmd(["size", str(obj_os)])
    print("[C99 -Os size]\n" + size_out, flush=True)
    size_lines = [ln.strip() for ln in size_out.splitlines() if ln.strip()]
    size_parts = size_lines[-1].split() if len(size_lines) >= 2 else []
    obj_footprint = {
        "text_bytes": int(size_parts[0]) if len(size_parts) >= 4 else -1,
        "data_bytes": int(size_parts[1]) if len(size_parts) >= 4 else -1,
        "bss_bytes": int(size_parts[2]) if len(size_parts) >= 4 else -1,
        "total_dec_bytes": int(size_parts[3]) if len(size_parts) >= 4 else -1,
        "raw_size_output": size_out.strip(),
    }

    # 2. Speed-optimized (-O3 -march=native) benchmark binary
    bin_o3 = build_dir / "bench_c99_edge"
    rc, _, err = run_cmd([
        "gcc", "-std=c99", "-O3", "-march=native", "-Wall", "-Wextra",
        str(c_dir / "werr_space_edge_core.c"),
        str(c_dir / "bench_c99_edge.c"),
        "-lm", "-o", str(bin_o3),
    ])
    if rc != 0:
        raise RuntimeError(f"gcc -O3 failed: {err}")

    c99_runs = {}
    for key in ("uav_sead", "nanobench"):
        blob = artifacts[key]["blob_path"]
        rc, out, err = run_cmd([str(bin_o3), str(blob)], timeout=120)
        if rc != 0:
            raise RuntimeError(f"bench_c99_edge failed on {key}: {err}\n{out}")
        c99_runs[key] = json.loads(out)
        print(f"[C99 {key}] {json.dumps(c99_runs[key])}", flush=True)

    res = {
        "compiler": run_cmd(["gcc", "--version"])[1].splitlines()[0],
        "object_footprint_Os": obj_footprint,
        "parity_and_throughput": c99_runs,
    }
    write_status("3.2_c99_baremetal", "DONE", {
        "text_bytes_Os": obj_footprint["text_bytes"],
        "uav_sead_c99_us": c99_runs["uav_sead"]["c99_uav_v2_mean_us_per_window"],
        "uav_sead_max_diff": c99_runs["uav_sead"]["c99_vs_python_max_abs_diff"],
    })
    return res


def stage_3_3_verilog_rtl_and_ice40() -> Dict[str, object]:
    write_status("3.3_verilog_rtl_ice40", "RUNNING")
    rtl_dir = REPO_ROOT / "hardware" / "rtl"
    build_dir = OUT_DIR / "rtl_build"
    build_dir.mkdir(parents=True, exist_ok=True)

    # Install iverilog + yosys cleanly if missing
    if shutil.which("iverilog") is None or shutil.which("yosys") is None:
        print("[RTL] Installing iverilog & yosys via apt-get ...", flush=True)
        run_cmd(["apt-get", "update", "-qq"], timeout=120)
        rc_i, out_i, err_i = run_cmd(["apt-get", "install", "-y", "-qq", "iverilog", "yosys"], timeout=240)
        print(f"[RTL] apt-get install rc={rc_i}", flush=True)

    result: Dict[str, object] = {
        "iverilog_available": shutil.which("iverilog") is not None,
        "yosys_available": shutil.which("yosys") is not None,
    }

    if result["iverilog_available"]:
        sim_bin = build_dir / "tb_werr_space_edge.vvp"
        rc_c, out_c, err_c = run_cmd([
            "iverilog", "-g2001", "-o", str(sim_bin),
            str(rtl_dir / "werr_space_edge_top.v"),
            str(rtl_dir / "tb_werr_space_edge.v"),
        ])
        if rc_c != 0:
            result["sim_compile_error"] = err_c
        else:
            rc_s, out_s, err_s = run_cmd(["vvp", str(sim_bin)], timeout=120)
            result["sim_rc"] = rc_s
            result["sim_stdout"] = out_s.strip()
            result["sim_passed"] = ("RTL_VERIFICATION=PASS" in out_s)
            print("[RTL SIM]\n" + out_s.strip(), flush=True)

    if result["yosys_available"]:
        # Synthesize full top AND individual modules for Lattice iCE40UP5K (5,280 SB_LUT4, 8 SB_MAC16, 30 SB_RAM40_4K)
        synth_stats = {}
        for mod_name in ("tmr_72b_voter", "crc16_ieee_byte", "werr_q16_boundary_core", "werr_space_edge_top"):
            script = f"read_verilog {rtl_dir / 'werr_space_edge_top.v'}; synth_ice40 -dsp -top {mod_name}; stat"
            rc_y, out_y, err_y = run_cmd(["yosys", "-p", script], timeout=240)
            # Parse final Yosys stat block cleanly (after "3. Printing statistics.")
            cells = {}
            in_final_stat = False
            for ln in out_y.splitlines():
                if "Printing statistics." in ln:
                    in_final_stat = True
                    continue
                if in_final_stat:
                    m = re.match(r"^\s+(SB_[A-Z0-9_]+)\s+(\d+)\s*$", ln)
                    if m:
                        cells[m.group(1)] = int(m.group(2))
            lut4 = cells.get("SB_LUT4", 0)
            dff = sum(v for k, v in cells.items() if k.startswith("SB_DFF"))
            bram = sum(v for k, v in cells.items() if "RAM" in k)
            dsp = cells.get("SB_MAC16", 0)
            synth_stats[mod_name] = {
                "rc": rc_y,
                "SB_LUT4": lut4,
                "ice40up5k_lut_pct": round(100.0 * lut4 / 5280.0, 2),
                "SB_DFF_total": dff,
                "SB_RAM40_4K_bram": bram,
                "SB_MAC16_dsp": dsp,
                "ice40up5k_dsp_pct": round(100.0 * dsp / 8.0, 2),
                "fits_ice40up5k": bool(lut4 <= 5280 and dsp <= 8 and bram <= 30),
                "cells": cells,
            }
            print(f"[YOSYS iCE40UP5K {mod_name:24s}] LUT4={lut4} ({100.0*lut4/5280.0:.2f}%), DFF={dff}, BRAM={bram}, DSP={dsp}/8 ({100.0*dsp/8.0:.1f}%) FITS={synth_stats[mod_name]['fits_ice40up5k']}", flush=True)
        result["yosys_ice40up5k_synthesis"] = synth_stats

    write_status("3.3_verilog_rtl_ice40", "DONE", {
        "sim_passed": result.get("sim_passed"),
        "top_luts": result.get("yosys_ice40up5k_synthesis", {}).get("werr_space_edge_top", {}).get("SB_LUT4"),
    })
    return result


def stage_3_4_multiseed_and_seu_curves(uav_sead: dict, nanobench: dict, t3v2_artifacts: dict) -> Dict[str, object]:
    write_status("3.4_multiseed_seu_curves", "RUNNING")
    seeds = [20261229, 20261230, 20261231, 20261232, 20261233]
    ber_grid = [1e-6, 1e-5, 1e-4, 3e-4, 1e-3]
    seu_trials_per_ber = 10
    suite_out: Dict[str, object] = {}

    for key, ds, groups, s_off in [
        ("uav_sead", uav_sead, UAV_SEAD_GROUPS, 0),
        ("nanobench", nanobench, NANOBENCH_GROUPS, 10000),
    ]:
        X_tr, y_tr = ds["splits"]["train"]
        X_va, y_va = ds["splits"]["val"]
        X_te, y_te = ds["splits"]["test"]

        # Fit deterministic Track 1 & Track 2 once for paired bootstrap CI comparison
        with ThreadPoolExecutor(max_workers=16) as ex:
            F_tr = np.vstack(list(ex.map(lambda w: extract_track1_uav_features(w, groups), X_tr)))
            F_va = np.vstack(list(ex.map(lambda w: extract_track1_uav_features(w, groups), X_va)))
        t1_m = fit_track1_uav_model(F_tr, y_tr, F_va, y_va, groups)
        t2_sys = Track2HybridUAVSystem.from_track1(t1_m, val_wins=X_va, y_val=y_va)
        t3_v2: Track3WerrNativeUAVv2Model = t3v2_artifacts[key]["model_v2"]

        # Train 5 independent seeds of EdgeFlightTCN
        tcn_bundles = []
        tcn_regime_aurocs: Dict[str, List[float]] = {r: [] for r in REGIME_SEEDS}
        tcn_regime_f1s: Dict[str, List[float]] = {r: [] for r in REGIME_SEEDS}
        tcn_seed0_scores: Dict[str, np.ndarray] = {}

        # Pre-materialize exact 6 regime arrays once
        reg_arrays = {r: apply_uav_regime(X_te, r, groups, seed_offset=s_off) for r in REGIME_SEEDS}

        for si, sd in enumerate(seeds):
            b = train_edge_tcn_baseline(X_tr, y_tr, X_va, y_va, epochs=22, batch_size=128, lr=2.5e-3, seed=sd + s_off)
            tcn_bundles.append(b)
            for r in REGIME_SEEDS:
                sc = b.predict_batch(reg_arrays[r], b.model_fp32)
                if si == 0:
                    tcn_seed0_scores[r] = sc
                tcn_regime_aurocs[r].append(compute_auroc(y_te, sc))
                tcn_regime_f1s[r].append(compute_f1_prec_rec(y_te, sc >= b.thresh)["f1"])
            print(f"  [5-Seed TCN {key} seed {si+1}/5] R0 AUROC={tcn_regime_aurocs['R0_clean'][-1]:.4f}, R1={tcn_regime_aurocs['R1_sensor_scale_drift'][-1]:.4f}", flush=True)

        # Paired bootstrap 95% CIs (Track 2 vs TCN seed0 & Track 3 v2 vs TCN seed0 across all 6 regimes)
        paired_cis = {}
        for r in REGIME_SEEDS:
            with ThreadPoolExecutor(max_workers=16) as ex:
                s_t2 = np.array([d["prob"] for d in ex.map(t2_sys.predict_and_packetize, reg_arrays[r])], dtype=np.float64)
                s_t3 = np.array([d["prob"] for d in ex.map(t3_v2.predict_and_packetize, reg_arrays[r])], dtype=np.float64)
            paired_cis[r] = {
                "track2_minus_tcn": paired_bootstrap_ci(y_te, s_t2, tcn_seed0_scores[r], n_boot=1000, seed=SEED + s_off),
                "track3v2_minus_tcn": paired_bootstrap_ci(y_te, s_t3, tcn_seed0_scores[r], n_boot=1000, seed=SEED + s_off + 1),
            }

        # 5-point Monte Carlo SRAM SEU degradation curve (10 random fault draws per BER on seed-0 TCN)
        base_tcn = tcn_bundles[0]
        seu_curve = {}
        for ber in ber_grid:
            aucs, f1s, flips_l = [], [], []
            for tr in range(seu_trials_per_ber):
                fm, nf = inject_tcn_sram_seu(base_tcn.model_fp32, ber=ber, seed=SEED + s_off + int(ber * 1e7) + tr * 31)
                sc = base_tcn.predict_batch(X_te, fm)
                aucs.append(compute_auroc(y_te, sc))
                f1s.append(compute_f1_prec_rec(y_te, sc >= base_tcn.thresh)["f1"])
                flips_l.append(nf)
            seu_curve[f"{ber:.0e}"] = {
                "ber": ber,
                "n_trials": seu_trials_per_ber,
                "mean_flips": round(float(np.mean(flips_l)), 1),
                "auroc_mean": round(float(np.mean(aucs)), 4),
                "auroc_std": round(float(np.std(aucs)), 4),
                "auroc_min": round(float(np.min(aucs)), 4),
                "f1_mean": round(float(np.mean(f1s)), 4),
                "f1_std": round(float(np.std(f1s)), 4),
                "collapse_rate_f1_lt_0_05": round(float(np.mean(np.array(f1s) < 0.05)), 3),
            }
            print(f"  [SEU Curve {key} BER={ber:.0e}] flips={np.mean(flips_l):.1f} AUROC={np.mean(aucs):.4f}+/-{np.std(aucs):.4f} F1={np.mean(f1s):.4f}", flush=True)

        suite_out[key] = {
            "n_tcn_seeds": len(seeds),
            "tcn_5seed_summary": {
                r: {
                    "auroc_mean": round(float(np.mean(tcn_regime_aurocs[r])), 4),
                    "auroc_std": round(float(np.std(tcn_regime_aurocs[r])), 4),
                    "f1_mean": round(float(np.mean(tcn_regime_f1s[r])), 4),
                    "f1_std": round(float(np.std(tcn_regime_f1s[r])), 4),
                }
                for r in REGIME_SEEDS
            },
            "paired_bootstrap_95ci": paired_cis,
            "tcn_sram_seu_mc_curve": seu_curve,
        }

    write_status("3.4_multiseed_seu_curves", "DONE", {"suites": list(suite_out.keys())})
    return suite_out


def stage_3_4_refresh_t3v2_cis(
    uav_sead: dict, nanobench: dict, t3v2_artifacts: dict, existing_stage_3_4: Dict[str, object]
) -> Dict[str, object]:
    """Fast refresh: preserves sealed 5-seed TCN & 5-point SEU curves, updates Track 3 v2 paired 95% CIs."""
    write_status("3.4_refresh_t3v2_cis", "RUNNING")
    refreshed = json.loads(json.dumps(existing_stage_3_4))
    seed0 = 20261229

    for key, ds, groups, s_off in [
        ("uav_sead", uav_sead, UAV_SEAD_GROUPS, 0),
        ("nanobench", nanobench, NANOBENCH_GROUPS, 10000),
    ]:
        X_tr, y_tr = ds["splits"]["train"]
        X_va, y_va = ds["splits"]["val"]
        X_te, y_te = ds["splits"]["test"]
        t3_v2: Track3WerrNativeUAVv2Model = t3v2_artifacts[key]["model_v2"]
        reg_arrays = {r: apply_uav_regime(X_te, r, groups, seed_offset=s_off) for r in REGIME_SEEDS}

        # Deterministic seed-0 TCN (exact same seed as full 5-seed run!) for exact paired bootstrap CIs
        b0 = train_edge_tcn_baseline(X_tr, y_tr, X_va, y_va, epochs=22, batch_size=128, lr=2.5e-3, seed=seed0 + s_off)
        for r in REGIME_SEEDS:
            sc_tcn = b0.predict_batch(reg_arrays[r], b0.model_fp32)
            with ThreadPoolExecutor(max_workers=16) as ex:
                s_t3 = np.array([d["prob"] for d in ex.map(t3_v2.predict_and_packetize, reg_arrays[r])], dtype=np.float64)
            refreshed[key]["paired_bootstrap_95ci"][r]["track3v2_minus_tcn"] = paired_bootstrap_ci(
                y_te, s_t3, sc_tcn, n_boot=1000, seed=SEED + s_off + 1
            )
            ci = refreshed[key]["paired_bootstrap_95ci"][r]["track3v2_minus_tcn"]
            print(f"  [Paired CI T3v2-TCN {key:9s} | {r:23s}] delta={ci['delta_auroc_mean']:+.4f} [{ci['ci95_lo']:+.4f}, {ci['ci95_hi']:+.4f}] P={ci['prob_a_gt_b']:.3f}", flush=True)

    write_status("3.4_refresh_t3v2_cis", "DONE", {"suites": list(refreshed.keys())})
    return refreshed


def main() -> None:
    torch.set_num_threads(16)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()
    refresh_fast = ("--refresh-fast" in sys.argv)
    out_json = OUT_DIR / "sprint3_master_results.json"
    existing_3_4 = None
    if refresh_fast and out_json.exists():
        existing_3_4 = json.loads(out_json.read_text(encoding="utf-8")).get("stage_3_4_multiseed_and_seu_curves")

    write_status("3.0_init", "RUNNING", {"refresh_fast": refresh_fast})

    uav_sead = load_uav_sead_dataset(win_len=32, stride=16)
    nanobench = load_nanobench_dataset(win_len=64, stride=32, ekf_thresh_m=0.20)

    res_3_1, t3v2_artifacts = stage_3_1_track3_v2(uav_sead, nanobench)
    res_3_2 = stage_3_2_c99_baremetal(t3v2_artifacts)
    res_3_3 = stage_3_3_verilog_rtl_and_ice40()
    if existing_3_4 is not None:
        res_3_4 = stage_3_4_refresh_t3v2_cis(uav_sead, nanobench, t3v2_artifacts, existing_3_4)
    else:
        res_3_4 = stage_3_4_multiseed_and_seu_curves(uav_sead, nanobench, t3v2_artifacts)

    # Clean large intermediate binary parity blobs after sealing
    for k in t3v2_artifacts:
        bp = t3v2_artifacts[k]["blob_path"]
        if bp.exists():
            bp.unlink()

    master = {
        "sprint": "Sprint 3: Hardware Silicon (C99 + Verilog iCE40UP5K), Track 3 v2 & 5-Seed SEU Suite",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "total_wall_seconds": round(time.perf_counter() - t_all, 2),
        "stage_3_1_track3_v2_pergroup": res_3_1,
        "stage_3_2_c99_baremetal": res_3_2,
        "stage_3_3_verilog_rtl_ice40up5k": res_3_3,
        "stage_3_4_multiseed_and_seu_curves": res_3_4,
    }

    out_json = OUT_DIR / "sprint3_master_results.json"
    encoded = json.dumps(master, indent=2)
    out_json.write_text(encoded, encoding="utf-8")
    sha = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    (OUT_DIR / "sprint3_master_results.sha256").write_text(f"{sha}  sprint3_master_results.json\n", encoding="utf-8")
    write_status("3.5_sealed", "COMPLETED", {"sha256": sha, "wall_s": master["total_wall_seconds"]})
    print(f"\n[SPRINT 3 SEALED] {out_json} (sha256={sha}) in {master['total_wall_seconds']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
