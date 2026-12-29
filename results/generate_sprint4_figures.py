#!/usr/bin/env python3
"""Generate publication-grade 300 DPI PNG + PDF figures for Sprint 4:
  - Fig 7: All-3-Tracks Zero-Malloc C99 Real-Time Speed + Unified Dual-Tier Lattice iCE40UP5K FPGA Matrix
  - Fig 8: All-4-Contenders 5-Point Monte Carlo SRAM SEU Curves (TCN vs Bare Track 1 vs Full-TMR Track 2 vs Track 3)
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
S2_JSON = REPO_ROOT / "results" / "sprint2_uav_3track_results.json"
S3_JSON = REPO_ROOT / "results" / "sprint3" / "sprint3_master_results.json"
S4_JSON = REPO_ROOT / "results" / "sprint4" / "sprint4_all3_hardware_results.json"
FIG_DIR = REPO_ROOT / "results" / "figures"


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.9,
        "axes.titlesize": 10.2,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": True,
        "legend.framealpha": 0.96,
        "legend.edgecolor": "#cbd5e1",
        "figure.dpi": 150,
    })


def plot_fig7_all3_c99_and_fpga(s2: dict, s4: dict) -> None:
    """Fig 7: (a) All-3-Tracks Bare-Metal C99 Speed vs PyTorch 1D-TCN;
              (b) Real Yosys 0.33 Lattice iCE40UP5K FPGA Matrix (Track 1, Track 2, Track 3, Unified Dual-Tier)."""
    c99_u = s4["stage_4_1_and_4_2_c99_all3_and_seu"]["benchmarks"]["uav_sead"]
    c99_n = s4["stage_4_1_and_4_2_c99_all3_and_seu"]["benchmarks"]["nanobench"]
    foot = s4["stage_4_1_and_4_2_c99_all3_and_seu"]["object_footprints_Os"]
    lat_u = s2["benchmarks"]["uav_sead"]["single_thread_latency"]
    lat_n = s2["benchmarks"]["nanobench"]["single_thread_latency"]
    rtl = s4["stage_4_3_all3_and_dual_tier_ice40up5k"]["yosys_ice40up5k_all_tracks"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), gridspec_kw={"wspace": 0.32})

    # Panel (a): Grouped horizontal bars (UAV-SEAD & NanoBench) comparing 1-thread kHz (log scale)
    cats = [
        "Edge 1D-TCN\n(PyTorch FP32)",
        "Track 1: Joint Physics\n(Bare-Metal C99)",
        "Track 2: Hybrid + TMR\n(Bare-Metal C99)",
        "Track 2: 50% Dropout\n(Bare-Metal C99)",
        "Track 3: Pure WERR\n(Bare-Metal C99)",
    ]
    u_khz = [
        lat_u["baseline_edge_tcn_fp32"]["max_realtime_hz_1thread"] / 1000.0,
        c99_u["c99_1thread_throughput"]["track1_khz"],
        c99_u["c99_1thread_throughput"]["track2_clean_khz"],
        c99_u["c99_1thread_throughput"]["track2_r3b_khz"],
        c99_u["c99_1thread_throughput"]["track3_v2_khz"],
    ]
    n_khz = [
        lat_n["baseline_edge_tcn_fp32"]["max_realtime_hz_1thread"] / 1000.0,
        c99_n["c99_1thread_throughput"]["track1_khz"],
        c99_n["c99_1thread_throughput"]["track2_clean_khz"],
        c99_n["c99_1thread_throughput"]["track2_r3b_khz"],
        c99_n["c99_1thread_throughput"]["track3_v2_khz"],
    ]

    y = np.arange(len(cats))
    h = 0.34
    b1 = ax1.barh(y - h / 2.0, u_khz, height=h, color="#2563eb", edgecolor="#0f172a", linewidth=0.5, label="UAV-SEAD (20 ch x 32)")
    b2 = ax1.barh(y + h / 2.0, n_khz, height=h, color="#059669", edgecolor="#0f172a", linewidth=0.5, label="NanoBench (27 ch x 64)")

    for bars in (b1, b2):
        for b in bars:
            v = b.get_width()
            ax1.text(v * 1.15, b.get_y() + b.get_height() / 2.0, f"{v:.1f} kHz", va="center", ha="left", fontsize=7.3, fontweight="bold", color="#0f172a")

    ax1.set_xscale("log")
    ax1.set_xlim(0.4, 420.0)
    ax1.set_yticks(y)
    ax1.set_yticklabels(cats, fontsize=8.0)
    ax1.invert_yaxis()
    ax1.set_xlabel("Single-Core Real-Time Inference Rate (kHz, log scale)")
    ax1.set_title("a   All-3-Tracks Zero-Malloc C99 vs PyTorch 1D-TCN", loc="left", pad=9)
    ax1.legend(loc="center right", bbox_to_anchor=(0.99, 0.44), fontsize=7.5)
    ax1.grid(axis="x", which="both", linestyle="--", alpha=0.30)
    ax1.set_axisbelow(True)

    # Compact footprint + parity box in upper-right empty space (row 0 is only ~1 kHz!)
    t12_rom = foot["track1_and_track2_Os"]["text_bytes"]
    t3_rom = foot["track3_werr_core_Os"]["text_bytes"]
    max_d = max(
        c99_u["parity_max_abs_diff"]["track1_clean"],
        c99_u["parity_max_abs_diff"]["track2_clean"],
        c99_u["parity_max_abs_diff"]["track2_r3b_50pct_dropout"],
        c99_n["parity_max_abs_diff"]["track1_clean"],
        c99_n["parity_max_abs_diff"]["track2_clean"],
        c99_n["parity_max_abs_diff"]["track2_r3b_50pct_dropout"],
    )
    ax1.text(
        0.98, 0.96,
        f"gcc -Os ROM (0 B .data/.bss, 0 malloc):\n"
        f"  Track 1+2: {t12_rom:,} B | Track 3: {t3_rom:,} B\n"
        f"Max C99-Python diff (clean + 50% drop):\n"
        f"  {max_d:.2e} across 5,776 real windows",
        transform=ax1.transAxes,
        ha="right", va="top", fontsize=7.1,
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#f8fafc", edgecolor="#2563eb", lw=0.85),
    )

    # Panel (b): Yosys 0.33 Lattice iCE40UP5K Physical Utilization across ALL 3 Tracks + Unified Dual-Tier
    mods = [
        ("track1_readable_physics_top", "Track 1\nReadable Physics"),
        ("track2_hybrid_space_edge_top", "Track 2\nHybrid + TMR"),
        ("werr_space_edge_top", "Track 3\nPure WERR"),
        ("werr_dual_tier_avionics_top", "Unified Dual-Tier\n(Tier A + Tier B)"),
    ]
    x = np.arange(len(mods))
    w = 0.25
    lut_pcts = [rtl[m]["ice40up5k_lut_pct"] for m, _ in mods]
    dsp_pcts = [rtl[m]["ice40up5k_dsp_pct"] for m, _ in mods]
    dff_pcts = [rtl[m]["ice40up5k_dff_pct"] for m, _ in mods]

    r1 = ax2.bar(x - w, lut_pcts, width=w * 0.92, color="#2563eb", edgecolor="#0f172a", lw=0.55, label="SB_LUT4 (% of 5,280)")
    r2 = ax2.bar(x,     dsp_pcts, width=w * 0.92, color="#7c3aed", edgecolor="#0f172a", lw=0.55, label="SB_MAC16 DSP (% of 8)")
    r3 = ax2.bar(x + w, dff_pcts, width=w * 0.92, color="#0ea5e9", edgecolor="#0f172a", lw=0.55, label="SB_DFF (% of 5,280)")

    for i, (m, _) in enumerate(mods):
        ax2.text(x[i] - w - 0.02, lut_pcts[i] + 1.5, f"{rtl[m]['SB_LUT4']}\n{lut_pcts[i]:.1f}%", ha="center", va="bottom", fontsize=6.5, fontweight="bold", color="#1e3a8a")
        ax2.text(x[i],            dsp_pcts[i] + 1.5, f"{rtl[m]['SB_MAC16_dsp']}/8", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color="#5b21b6")
        ax2.text(x[i] + w + 0.02, dff_pcts[i] + 1.5, f"{rtl[m]['SB_DFF_total']}", ha="center", va="bottom", fontsize=6.8, color="#0369a1")

    ax2.axhline(100.0, color="#dc2626", linestyle=":", linewidth=1.0, label="iCE40UP5K Physical Limit (100%)")
    ax2.set_xticks(x)
    ax2.set_xticklabels([lbl for _, lbl in mods], fontsize=8.0)
    ax2.set_ylim(0, 82)
    ax2.set_ylabel("Lattice iCE40UP5K Utilization (%)")
    ax2.set_title("b   Yosys 0.33 Synthesis: All Tracks & Dual-Tier on $5 FPGA", loc="left", pad=9)
    ax2.legend(loc="upper left", fontsize=7.3)
    ax2.grid(axis="y", linestyle="--", alpha=0.30)
    ax2.set_axisbelow(True)

    dt = rtl["werr_dual_tier_avionics_top"]
    ax2.text(
        0.98, 0.96,
        f"ALL 4 TARGETS FIT $5 iCE40UP5K\n"
        f"BRAM used: 0 / 30 (0.0% on all 4)\n"
        f"Dual-Tier free LUTs: {100.0 - dt['ice40up5k_lut_pct']:.1f}%\n"
        f"iverilog Dual-Tier TB: PASS",
        transform=ax2.transAxes,
        ha="right", va="top", fontsize=7.1, color="#065f46",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#ecfdf5", edgecolor="#059669", lw=0.9),
    )

    fig.subplots_adjust(top=0.89, bottom=0.14, left=0.14, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig7_sprint4_all3_c99_and_dual_tier_fpga.{ext}", dpi=300)
    plt.close(fig)


def plot_fig8_full_tmr_seu_all_tracks(s3: dict, s4: dict) -> None:
    """Fig 8: 5-Point Monte Carlo Hardware SRAM SEU Curves comparing:
              Edge 1D-TCN (64-66 KB) vs Bare Track 1 (296-352 B) vs Full-TMR Track 2 (900-1,068 B) vs Track 3 (72 B TMR)."""
    s34 = s3["stage_3_4_multiseed_and_seu_curves"]
    c99_all = s4["stage_4_1_and_4_2_c99_all3_and_seu"]["benchmarks"]

    bers = np.array([1e-6, 1e-5, 1e-4, 3e-4, 1e-3])
    bkeys = ["1e-06", "1e-05", "1e-04", "3e-04", "1e-03"]

    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.2), gridspec_kw={"wspace": 0.24})

    for ax, skey, title in [
        (axes[0], "uav_sead", "a   UAV-SEAD (4,835 Windows): Full-Weight TMR vs Bare SRAM SEU"),
        (axes[1], "nanobench", "b   NanoBench (941 Windows): Full-Weight TMR vs Bare SRAM SEU"),
    ]:
        tcn_d = s34[skey]["tcn_sram_seu_mc_curve"]
        s4_d = c99_all[skey]["seu_mc_50draws"]
        t2_bytes = c99_all[skey]["track2_full_tmr_bytes"]
        t1_bytes = c99_all[skey]["folded_head_bytes"] - 4

        tcn_auc = np.array([tcn_d[k]["auroc_mean"] for k in bkeys])
        t1_auc  = np.array([s4_d[k]["track1_bare"]["auroc_mean"] for k in bkeys])
        t2_auc  = np.array([s4_d[k]["track2_full_tmr"]["auroc_mean"] for k in bkeys])

        ax.plot(bers, t2_auc, color="#7c3aed", marker="P", markersize=7.5, lw=2.4,
                label=f"Track 2 Full-Weight 3x TMR ({t2_bytes} B, 50 MC)", zorder=5)
        ax.plot(bers, t1_auc, color="#2563eb", marker="^", markersize=6.5, lw=1.9, linestyle="--",
                label=f"Track 1 Bare SRAM, No TMR ({t1_bytes} B, 50 MC)", zorder=4)
        ax.plot(bers, tcn_auc, color="#dc2626", marker="o", markersize=6.2, lw=2.1,
                label="Edge 1D-TCN FP32 (64-66 KB, 10 MC)", zorder=4)

        ax.axhline(0.50, color="#64748b", linestyle=":", lw=1.0, label="Random chance (AUROC = 0.50)")

        t2_surv_1e3 = s4_d["1e-03"]["track2_full_tmr"]["exact_survival"] * 100.0
        t2_col_1e3  = s4_d["1e-03"]["track2_full_tmr"]["collapse_rate"] * 100.0
        t1_col_1e3  = s4_d["1e-03"]["track1_bare"]["collapse_rate"] * 100.0
        t3_surv_1e3 = s4_d["1e-03"]["track3_72b_tmr"]["exact_survival"] * 100.0
        tcn_col_1e3 = tcn_d["1e-03"]["collapse_rate_f1_lt_0_05"] * 100.0

        # Non-overlapping summary callout in guaranteed empty white space
        if skey == "uav_sead":
            x_box, y_box, ha_box, va_box = 0.98, 0.96, "right", "top"
        else:
            x_box, y_box, ha_box, va_box = 0.03, 0.56, "left", "center"
        ax.text(
            x_box, y_box,
            f"At BER = 1e-3 (severe LEO radiation):\n"
            f"  Track 2 Full TMR: {t2_auc[-1]:.3f} AUROC ({t2_surv_1e3:.0f}% exact, {t2_col_1e3:.0f}% collapse)\n"
            f"  Track 3 72 B TMR: {t3_surv_1e3:.0f}% exact bit survival\n"
            f"  Track 1 Bare (No TMR): {t1_auc[-1]:.3f} AUROC ({t1_col_1e3:.0f}% collapse)\n"
            f"  Edge 1D-TCN: {tcn_auc[-1]:.3f} AUROC ({tcn_col_1e3:.0f}% collapse)",
            transform=ax.transAxes,
            ha=ha_box, va=va_box, fontsize=6.8,
            bbox=dict(boxstyle="round,pad=0.28", facecolor="#f8fafc", edgecolor="#7c3aed", alpha=0.96, lw=0.9),
            zorder=6,
        )

        ax.set_xscale("log")
        ax.set_xlim(7e-7, 1.5e-3)
        ax.set_ylim(0.32, 1.07)
        ax.set_xlabel("Hardware SRAM Bit Error Rate (BER, log scale)")
        ax.set_ylabel("Mean Test AUROC under Random SRAM Bit-Flips")
        ax.set_title(title, loc="left", pad=9)
        ax.legend(loc="lower left", fontsize=7.1)
        ax.grid(True, which="both", linestyle="--", alpha=0.30)

    fig.subplots_adjust(top=0.89, bottom=0.14, left=0.06, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig8_sprint4_full_tmr_seu_all_tracks.{ext}", dpi=300)
    plt.close(fig)


def main() -> None:
    setup_style()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    s2 = json.loads(S2_JSON.read_text(encoding="utf-8"))
    s3 = json.loads(S3_JSON.read_text(encoding="utf-8"))
    s4 = json.loads(S4_JSON.read_text(encoding="utf-8"))
    plot_fig7_all3_c99_and_fpga(s2, s4)
    plot_fig8_full_tmr_seu_all_tracks(s3, s4)
    print(f"[DONE] Saved 300 DPI Sprint 4 figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
