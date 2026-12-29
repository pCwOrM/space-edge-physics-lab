#!/usr/bin/env python3
"""Generate publication-grade 300 DPI PNG + PDF figures for Sprint 3:
  - Fig 5: Bare-Metal C99 Speedup + Real Yosys Lattice iCE40UP5K FPGA Silicon Utilization
  - Fig 6: Paired Bootstrap 95% CIs (Track 2 vs Edge 1D-TCN) + 5-Point Monte Carlo SRAM SEU Curves
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
SPRINT2_JSON = REPO_ROOT / "results" / "sprint2_uav_3track_results.json"
SPRINT3_JSON = REPO_ROOT / "results" / "sprint3" / "sprint3_master_results.json"
FIG_DIR = REPO_ROOT / "results" / "figures"

REGIMES = [
    ("R0_clean", "R0: Clean"),
    ("R1_sensor_scale_drift", "R1: Scale Drift"),
    ("R2_vibration_emi_spikes", "R2: EMI Spikes"),
    ("R3a_channel_loss_50_aux", "R3a: 50% Aux Loss"),
    ("R3b_channel_loss_50_any", "R3b: 50% Any Loss"),
    ("R4_rate_halving_2x", "R4: 2x Rate Halving"),
]


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.0,
        "axes.titlesize": 10.3,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.0,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": True,
        "legend.framealpha": 0.95,
        "legend.edgecolor": "#cbd5e1",
        "figure.dpi": 150,
    })


def plot_fig5_silicon_and_c99(s2: dict, s3: dict) -> None:
    """Fig 5: (a) Real-Time Control Throughput (PyTorch vs Python vs C99 vs iCE40UP5K RTL);
              (b) Real Yosys 0.33 Lattice iCE40UP5K Silicon Resource Budget."""
    c99 = s3["stage_3_2_c99_baremetal"]
    rtl = s3["stage_3_3_verilog_rtl_ice40up5k"]["yosys_ice40up5k_synthesis"]
    lat_u = s2["benchmarks"]["uav_sead"]["single_thread_latency"]
    lat_n = s2["benchmarks"]["nanobench"]["single_thread_latency"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), gridspec_kw={"wspace": 0.34})

    # Panel (a): Real-time throughput (kHz, log scale)
    labels = [
        "Edge 1D-TCN FP32\n(UAV-SEAD, 63.7 KB)",
        "Edge 1D-TCN FP32\n(NanoBench, 66.4 KB)",
        "Track 3 Python\n(UAV-SEAD, 24 B)",
        "Track 3 v2 Bare-Metal C99\n(NanoBench, 3.6 KB ROM)",
        "Track 3 v2 Bare-Metal C99\n(UAV-SEAD, 3.6 KB ROM)",
        "Verilog RTL Q16.16 Core\n(iCE40UP5K @ 50 MHz)",
        "Bare-Metal C99 Q16.16\n(Scalar Core, 24 B)",
    ]
    c99_u_khz = c99["parity_and_throughput"]["uav_sead"]["c99_uav_v2_max_realtime_khz"]
    c99_n_khz = c99["parity_and_throughput"]["nanobench"]["c99_uav_v2_max_realtime_khz"]
    q16_ns = c99["parity_and_throughput"]["uav_sead"]["q16_core_ns_per_eval"]
    q16_khz = (1e6 / q16_ns)  # ns -> kHz (1e9 / ns / 1e3 = 1e6 / ns)
    rtl_khz = 50000.0 / 27.0  # 50 MHz / 27 max clocks = 1,851.9 kHz

    khz_vals = [
        lat_u["baseline_edge_tcn_fp32"]["max_realtime_hz_1thread"] / 1000.0,
        lat_n["baseline_edge_tcn_fp32"]["max_realtime_hz_1thread"] / 1000.0,
        lat_u["track3_werr_native_24b"]["max_realtime_hz_1thread"] / 1000.0,
        c99_n_khz,
        c99_u_khz,
        rtl_khz,
        q16_khz,
    ]
    colors = ["#64748b", "#94a3b8", "#34d399", "#10b981", "#059669", "#7c3aed", "#2563eb"]
    y = np.arange(len(labels))
    bars = ax1.barh(y, khz_vals, height=0.60, color=colors, edgecolor="#0f172a", linewidth=0.55)
    ax1.set_xscale("log")
    ax1.set_xlim(0.3, 4.5e5)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=8.0)
    ax1.set_xlabel("Real-Time Inference Rate (kHz, log scale)")
    ax1.set_title("a   Real-Time Edge Speed: PyTorch vs C99 vs RTL", loc="left", pad=9)
    ax1.grid(axis="x", which="both", linestyle="--", alpha=0.30)
    ax1.set_axisbelow(True)

    for b, v in zip(bars, khz_vals):
        lbl_v = f"{v/1000.0:.1f} MHz" if v >= 1000.0 else f"{v:.2f} kHz"
        ax1.text(v * 1.18, b.get_y() + b.get_height() / 2.0, lbl_v, va="center", ha="left", fontsize=7.9, fontweight="bold", color="#0f172a")

    # Compact parity callout in lower-right open space of Panel (a)
    u_diff = c99["parity_and_throughput"]["uav_sead"]["c99_vs_python_max_abs_diff"]
    n_diff = c99["parity_and_throughput"]["nanobench"]["c99_vs_python_max_abs_diff"]
    text_b = c99["object_footprint_Os"]["text_bytes"]
    ax1.text(
        0.97, 0.06,
        f"gcc -Os: {text_b:,} B .text | 0 B .data/.bss\n"
        f"Zero malloc | C99-Python diff: {max(u_diff, n_diff):.1f}\n"
        f"(5,776 real UAV windows verified)",
        transform=ax1.transAxes,
        ha="right", va="bottom", fontsize=7.4,
        bbox=dict(boxstyle="round,pad=0.30", facecolor="#f8fafc", edgecolor="#059669", lw=0.9),
    )

    # Panel (b): Real Yosys iCE40UP5K FPGA Resource Utilization (% of physical chip budget)
    top = rtl["werr_space_edge_top"]
    tmr = rtl["tmr_72b_voter"]
    crc = rtl["crc16_ieee_byte"]
    q16 = rtl["werr_q16_boundary_core"]

    res_names = [
        "SB_LUT4\n(Logic Cells)\nBudget: 5,280",
        "SB_DFF\n(Flip-Flops)\nBudget: 5,280",
        "SB_MAC16\n(16x16 DSPs)\nBudget: 8",
        "SB_RAM40_4K\n(Block RAM)\nBudget: 30",
    ]
    used_pct = [
        100.0 * top["SB_LUT4"] / 5280.0,
        100.0 * top["SB_DFF_total"] / 5280.0,
        100.0 * top["SB_MAC16_dsp"] / 8.0,
        100.0 * top["SB_RAM40_4K_bram"] / 30.0,
    ]
    used_abs = [
        f"{top['SB_LUT4']:,} / 5,280 ({used_pct[0]:.2f}%)",
        f"{top['SB_DFF_total']:,} / 5,280 ({used_pct[1]:.2f}%)",
        f"{top['SB_MAC16_dsp']} / 8 ({used_pct[2]:.1f}%)",
        f"{top['SB_RAM40_4K_bram']} / 30 (0.0%)",
    ]
    res_cols = ["#2563eb", "#0ea5e9", "#7c3aed", "#059669"]
    yr = np.arange(len(res_names))

    # Background 100% chip budget bars
    ax2.barh(yr, [100.0] * 4, height=0.55, color="#f1f5f9", edgecolor="#cbd5e1", linewidth=0.7, label="Free iCE40UP5K Chip Capacity")
    bars2 = ax2.barh(yr, used_pct, height=0.55, color=res_cols, edgecolor="#0f172a", linewidth=0.6)
    for b, pct, txt in zip(bars2, used_pct, used_abs):
        ax2.text(max(pct, 1.5) + 2.0, b.get_y() + b.get_height() / 2.0, txt, va="center", ha="left", fontsize=8.0, fontweight="bold", color="#0f172a")

    ax2.set_xlim(0, 108)
    ax2.set_yticks(yr)
    ax2.set_yticklabels(res_names, fontsize=8.1)
    ax2.invert_yaxis()
    ax2.set_xlabel("Lattice iCE40UP5K Physical Utilization (%)")
    ax2.set_title("b   Yosys 0.33 Synthesis: Full Top on $5 iCE40UP5K", loc="left", pad=9)
    ax2.grid(axis="x", linestyle="--", alpha=0.30)
    ax2.set_axisbelow(True)

    # Module breakdown box in open upper-right space of Panel (b) (zero bar/text touch)
    ax2.text(
        0.98, 0.62,
        f"Sub-module LUT4 breakdown:\n"
        f"  tmr_72b_voter: {tmr['SB_LUT4']} LUT4 | 0 DSP\n"
        f"  werr_q16_boundary_core: {q16['SB_LUT4']} LUT4 | {q16['SB_MAC16_dsp']} DSP\n"
        f"  crc16_ieee_byte: {crc['SB_LUT4']} LUT4 | {crc['SB_DFF_total']} DFF\n"
        f"iverilog PASS: 5/5 Lean4 | 576/576 TMR | 192/192 CRC",
        transform=ax2.transAxes,
        ha="right", va="center", fontsize=7.0,
        bbox=dict(boxstyle="round,pad=0.30", facecolor="#ffffff", edgecolor="#2563eb", alpha=0.97, lw=0.9),
        zorder=6,
    )

    fig.subplots_adjust(top=0.89, bottom=0.14, left=0.20, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig5_sprint3_silicon_and_c99_hardware.{ext}", dpi=300)
    plt.close(fig)


def plot_fig6_bootstrap_ci_and_seu_curves(s3: dict) -> None:
    """Fig 6: (a) 1,000-Resample Paired Bootstrap 95% CIs (Track 2 Hybrid minus Edge 1D-TCN);
              (b) 5-Point x 10-Trial Monte Carlo SRAM SEU Collapse Curves vs 72 B TMR."""
    s34 = s3["stage_3_4_multiseed_and_seu_curves"]
    c99 = s3["stage_3_2_c99_baremetal"]["parity_and_throughput"]["uav_sead"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.4), gridspec_kw={"wspace": 0.30})

    # Panel (a): Forest plot of Paired Bootstrap 95% CIs (Track 2 Hybrid minus Edge 1D-TCN)
    y = np.arange(len(REGIMES))
    offsets = [-0.15, +0.15]
    suites = [
        ("uav_sead", "UAV-SEAD (4,835 unseen-date windows)", "#7c3aed", "o", offsets[0]),
        ("nanobench", "NanoBench (941 unseen-flight windows)", "#059669", "s", offsets[1]),
    ]

    ax1.axvline(0.0, color="#475569", linestyle="--", linewidth=1.1, zorder=2)
    ax1.axvspan(0.0, 0.36, color="#ecfdf5", alpha=0.45, zorder=0)

    for skey, slbl, scol, smk, dy in suites:
        cis = s34[skey]["paired_bootstrap_95ci"]
        means = [cis[rk]["track2_minus_tcn"]["delta_auroc_mean"] for rk, _ in REGIMES]
        lo_err = [means[i] - cis[rk]["track2_minus_tcn"]["ci95_lo"] for i, (rk, _) in enumerate(REGIMES)]
        hi_err = [cis[rk]["track2_minus_tcn"]["ci95_hi"] - means[i] for i, (rk, _) in enumerate(REGIMES)]
        probs = [cis[rk]["track2_minus_tcn"]["prob_a_gt_b"] for rk, _ in REGIMES]

        ax1.errorbar(
            means, y + dy,
            xerr=[lo_err, hi_err],
            fmt=smk, color=scol, ecolor=scol, elinewidth=1.7, capsize=3.5, markersize=6.0,
            markeredgecolor="#0f172a", markeredgewidth=0.6, label=slbl, zorder=4,
        )
        for i, (m, hi, p) in enumerate(zip(means, hi_err, probs)):
            if p >= 0.999:
                ax1.text(m + hi + 0.008, y[i] + dy, f"{m:+.2f} (P=1.00)", va="center", ha="left", fontsize=7.1, fontweight="bold", color=scol)
            else:
                ax1.text(m + hi + 0.008, y[i] + dy, f"{m:+.2f}", va="center", ha="left", fontsize=7.0, color=scol)

    ax1.set_yticks(y)
    ax1.set_yticklabels([lbl for _, lbl in REGIMES], fontsize=8.3)
    ax1.invert_yaxis()
    ax1.set_xlim(-0.12, 0.39)
    ax1.set_xlabel(r"Paired Bootstrap $\Delta$AUROC (Track 2 Hybrid minus Edge 1D-TCN, 95% CI)")
    ax1.set_title("a   1,000-Resample Paired Bootstrap 95% CIs", loc="left", pad=9)
    ax1.legend(loc="lower right", fontsize=7.5)
    ax1.grid(axis="x", linestyle="--", alpha=0.30)

    # Panel (b): 5-Point x 10-Trial Monte Carlo SRAM SEU Curves
    bers = np.array([1e-6, 1e-5, 1e-4, 3e-4, 1e-3])
    ber_keys = ["1e-06", "1e-05", "1e-04", "3e-04", "1e-03"]

    u_mean = np.array([s34["uav_sead"]["tcn_sram_seu_mc_curve"][k]["auroc_mean"] for k in ber_keys])
    u_std  = np.array([s34["uav_sead"]["tcn_sram_seu_mc_curve"][k]["auroc_std"] for k in ber_keys])
    n_mean = np.array([s34["nanobench"]["tcn_sram_seu_mc_curve"][k]["auroc_mean"] for k in ber_keys])
    n_std  = np.array([s34["nanobench"]["tcn_sram_seu_mc_curve"][k]["auroc_std"] for k in ber_keys])

    # Analytical exact 72B TMR (192 triads) parameter survival across BER: (1 - 3p^2 + 2p^3)^192
    tmr_surv = (1.0 - 3.0 * bers**2 + 2.0 * bers**3) ** 192

    ax2.plot(bers, tmr_surv, color="#059669", marker="*", markersize=9.5, linewidth=2.2, label="WERR 72 B TMR Bit-Exact Survival (192 triads)", zorder=5)
    ax2.plot(bers, n_mean, color="#2563eb", marker="s", markersize=6.0, linewidth=2.0, label="NanoBench 1D-TCN (66.4 KB, 10 MC draws)", zorder=4)
    ax2.fill_between(bers, np.clip(n_mean - n_std, 0.2, 1.0), np.clip(n_mean + n_std, 0.2, 1.0), color="#2563eb", alpha=0.16, zorder=2)

    ax2.plot(bers, u_mean, color="#dc2626", marker="o", markersize=6.0, linewidth=2.0, label="UAV-SEAD 1D-TCN (63.7 KB, 10 MC draws)", zorder=4)
    ax2.fill_between(bers, np.clip(u_mean - u_std, 0.2, 1.0), np.clip(u_mean + u_std, 0.2, 1.0), color="#dc2626", alpha=0.16, zorder=2)

    ax2.axhline(0.50, color="#64748b", linestyle=":", linewidth=1.1, label="Random chance (AUROC = 0.50)")

    # Crisp non-overlapping callouts
    ax2.annotate(
        "72 B TMR: 99.94% survival @ BER=1e-3\n(100k MC forced flips: 1b 100%, 2b 99.7%, 3b 98.9%)",
        xy=(1e-3, tmr_surv[-1]),
        xytext=(3.2e-6, 1.06),
        fontsize=7.1,
        color="#065f46",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#ecfdf5", edgecolor="#059669", lw=0.85),
        arrowprops=dict(arrowstyle="-|>", color="#059669", lw=0.9, shrinkB=5),
    )
    ax2.annotate(
        f"TCN collapse @ BER=1e-3:\nUAV-SEAD {u_mean[-1]:.3f} (90% F1<0.05)\nNanoBench {n_mean[-1]:.3f} (70% F1<0.05)",
        xy=(1e-3, u_mean[-1]),
        xytext=(1.35e-3, 0.14),
        ha="right",
        va="bottom",
        fontsize=7.0,
        color="#991b1b",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#fef2f2", edgecolor="#dc2626", lw=0.85),
        arrowprops=dict(arrowstyle="-|>", color="#dc2626", lw=0.9, shrinkB=5),
    )

    ax2.set_xscale("log")
    ax2.set_xlim(7e-7, 1.7e-3)
    ax2.set_ylim(0.11, 1.18)
    ax2.set_xlabel("Hardware SRAM Bit Error Rate (BER, log scale)")
    ax2.set_ylabel("AUROC (1D-TCN) / Bit-Exact Recovery Rate (72 B TMR)")
    ax2.set_title("b   Monte Carlo SRAM SEU Collapse vs 72 B TMR", loc="left", pad=9)
    ax2.legend(loc="lower left", fontsize=6.7, framealpha=0.96)
    ax2.grid(True, which="both", linestyle="--", alpha=0.30)

    fig.subplots_adjust(top=0.89, bottom=0.14, left=0.125, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig6_sprint3_multiseed_ci_and_seu_curves.{ext}", dpi=300)
    plt.close(fig)


def main() -> None:
    setup_style()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    s2 = json.loads(SPRINT2_JSON.read_text(encoding="utf-8"))
    s3 = json.loads(SPRINT3_JSON.read_text(encoding="utf-8"))
    plot_fig5_silicon_and_c99(s2, s3)
    plot_fig6_bootstrap_ci_and_seu_curves(s3)
    print(f"[DONE] Saved 300 DPI Sprint 3 figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
