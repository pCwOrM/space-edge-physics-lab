#!/usr/bin/env python3
"""Generate publication-grade 300 DPI PNG + PDF comparison figures for Sprint 2 (UAV-SEAD + NanoBench)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_JSON = REPO_ROOT / "results" / "sprint2_uav_3track_results.json"
FIG_DIR = REPO_ROOT / "results" / "figures"

REGIMES = [
    ("R0_clean", "R0: Clean\n(Unseen Dates/Flights)"),
    ("R1_sensor_scale_drift", "R1: Scale Drift\n(0.2x-5.0x Gain)"),
    ("R2_vibration_emi_spikes", "R2: Rotor Noise\n+ EMI Spikes"),
    ("R3a_channel_loss_50_aux", "R3a: 50% Aux\nChannel Loss"),
    ("R3b_channel_loss_50_any", "R3b: 50% Random\nChannel Loss"),
    ("R4_rate_halving_2x", "R4: 2x Rate\nHalving"),
]


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.2,
        "axes.titlesize": 10.6,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": True,
        "legend.framealpha": 0.94,
        "legend.edgecolor": "#cbd5e1",
        "figure.dpi": 150,
    })


def build_models(suite_data: dict) -> list[tuple[str, str, str]]:
    mem = suite_data["storage_footprint_bytes"]
    fp32_kb = mem["baseline_edge_tcn_fp32"] / 1024.0
    int8_kb = mem["baseline_edge_tcn_int8"] / 1024.0
    t1_b = mem["track1_linear_readout_fp32"]
    t2_b = mem["track2_linear_readout_fp32"] + mem["track2_tmr_lock_bytes"]
    t3_c = mem["track3_werr_native_core_bytes"]
    t3_t = mem["track3_werr_native_tmr_bytes"]
    return [
        ("baseline_edge_tcn_fp32", f"Edge 1D-TCN FP32 ({fp32_kb:.1f} KB)", "#64748b"),
        ("baseline_edge_tcn_int8", f"Edge 1D-TCN INT8 ({int8_kb:.1f} KB)", "#94a3b8"),
        ("track1_joint_readable_physics", f"Track 1: Joint 1D Physics (0 B ops + {t1_b} B)", "#2563eb"),
        ("track2_hybrid_fusion", f"Track 2: Hybrid Fusion ({t2_b} B w/ 72 B TMR)", "#7c3aed"),
        ("track3_werr_native_24b", f"Track 3: WERR Native ({t3_c} B core / {t3_t} B TMR)", "#059669"),
    ]


def plot_fig3_uav_sead_and_nanobench_stress(data: dict) -> None:
    """Fig 3: Two-row AUROC stress comparison across 6 regimes for (a) UAV-SEAD & (b) NanoBench."""
    uav = data["benchmarks"]["uav_sead"]
    nb = data["benchmarks"]["nanobench"]
    models = build_models(uav)

    fig, axes = plt.subplots(2, 1, figsize=(11.8, 8.6), sharex=True, gridspec_kw={"hspace": 0.28})
    x = np.arange(len(REGIMES))
    width = 0.155
    offsets = (np.arange(len(models)) - (len(models) - 1) / 2.0) * width

    for ax, suite_d, title in [
        (axes[0], uav, "a   UAV-SEAD (1,255 Real PX4 Flights, Unseen Dates): Window AUROC across 6 Edge Stress Regimes"),
        (axes[1], nb, "b   NanoBench (107 Real 27g Crazyflie Flights, Vicon EKF > 0.20 m): Window AUROC across 6 Stress Regimes"),
    ]:
        mat = suite_d["results_matrix"]
        for idx, (mkey, mlabel, mcol) in enumerate(models):
            vals = [mat[mkey][rkey]["auroc"] for rkey, _ in REGIMES]
            bars = ax.bar(x + offsets[idx], vals, width=width * 0.92, label=mlabel, color=mcol, edgecolor="#1e293b", linewidth=0.45)
            for b, v in zip(bars, vals):
                ax.text(
                    b.get_x() + b.get_width() / 2.0,
                    min(1.03, v + 0.015),
                    f"{v:.2f}",
                    ha="center",
                    va="bottom",
                    fontsize=6.8,
                    rotation=90,
                    color="#0f172a",
                )
        ax.set_ylabel("Anomaly Detection AUROC")
        ax.set_title(title, loc="left", pad=7)
        ax.set_ylim(0.0, 1.12)
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        ax.set_axisbelow(True)

    axes[1].set_xticks(x)
    axes[1].set_xticklabels([lbl for _, lbl in REGIMES], fontsize=9.0)
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, 1.25), ncol=3, fontsize=8.3)
    fig.subplots_adjust(top=0.87, bottom=0.10, left=0.07, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig3_sprint2_uav_stress_matrix.{ext}", dpi=300)
    plt.close(fig)


def plot_fig4_uav_latency_footprint_seu(data: dict) -> None:
    """Fig 4: (a) UAV-SEAD Stress AUROC vs Memory & Real-Time Control Rate; (b) Hardware SRAM SEU Audit."""
    uav = data["benchmarks"]["uav_sead"]
    nb = data["benchmarks"]["nanobench"]
    mat_u = uav["results_matrix"]
    mem_u = uav["storage_footprint_bytes"]
    lat_u = uav["single_thread_latency"]
    seu_u = uav["hardware_seu_audit"]
    seu_n = nb["hardware_seu_audit"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.1), gridspec_kw={"wspace": 0.28})
    stress_keys = [r for r, _ in REGIMES if r != "R0_clean"]

    # Compute exact y-coords so we can place callout boxes dynamically without overlap
    pts = [
        ("track3_werr_native_24b", "Track 3: WERR Native\n24 B core / 72 B TMR", mem_u["track3_werr_native_tmr_bytes"], "#059669", "*"),
        ("track2_hybrid_fusion", f"Track 2: Hybrid Fusion\n72 B TMR + {mem_u['track2_linear_readout_fp32']} B head", mem_u["track2_linear_readout_fp32"] + 72, "#7c3aed", "P"),
        ("track1_joint_readable_physics", f"Track 1: Joint 1D Physics\n0 B ops + {mem_u['track1_linear_readout_fp32']} B head", mem_u["track1_linear_readout_fp32"], "#2563eb", "^"),
        ("baseline_edge_tcn_int8", f"Edge 1D-TCN INT8 ({mem_u['baseline_edge_tcn_int8']/1024.0:.1f} KB)", mem_u["baseline_edge_tcn_int8"], "#94a3b8", "D"),
        ("baseline_edge_tcn_fp32", f"Edge 1D-TCN FP32 ({mem_u['baseline_edge_tcn_fp32']/1024.0:.1f} KB)", mem_u["baseline_edge_tcn_fp32"], "#64748b", "s"),
    ]
    # Non-overlapping anchor slots in (log-bytes, y-axis) space
    box_pos = {
        "track3_werr_native_24b": (16.0, 0.94),
        "track2_hybrid_fusion": (480.0, 0.94),
        "track1_joint_readable_physics": (22.0, 0.49),
        "baseline_edge_tcn_int8": (4000.0, 0.85),
        "baseline_edge_tcn_fp32": (3500.0, 0.49),
    }

    for mkey, lbl, b_sz, col, mk in pts:
        mean_st = float(np.mean([mat_u[mkey][rk]["auroc"] for rk in stress_keys]))
        clean_a = mat_u[mkey]["R0_clean"]["auroc"]
        us = lat_u[mkey]["latency_us_p50"]
        hz = lat_u[mkey]["max_realtime_hz_1thread"]
        sz_m = 220 if mk == "*" else 115
        ax1.scatter(b_sz, mean_st, s=sz_m, color=col, marker=mk, edgecolor="#0f172a", linewidth=0.75, zorder=5)
        tx, ty = box_pos[mkey]
        ax1.annotate(
            f"{lbl}\nStress={mean_st:.3f} | Clean={clean_a:.3f}\n{us:.0f} us ({hz:.0f} Hz 1-thr)",
            xy=(b_sz, mean_st),
            xytext=(tx, ty),
            textcoords="data",
            fontsize=7.2,
            color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor=col, alpha=0.95, lw=0.9),
            arrowprops=dict(arrowstyle="-|>", color=col, lw=0.95, shrinkA=2, shrinkB=6, connectionstyle="arc3,rad=0.07"),
            zorder=6,
        )

    ax1.set_xscale("log")
    ax1.set_xlim(14, 3.0e5)
    ax1.set_ylim(0.42, 1.05)
    ax1.set_xlabel("Model Parameter Footprint in SRAM (Bytes, log scale)")
    ax1.set_ylabel("Mean AUROC across 5 UAV-SEAD Stress Regimes (R1-R4)")
    ax1.set_title("a   UAV-SEAD Footprint, Stress Resilience & Real-Time Hz", loc="left", pad=8)
    ax1.grid(True, which="both", linestyle="--", alpha=0.30)

    # Panel (b): Hardware Radiation / EMI SEU Audit across BOTH UAV-SEAD & NanoBench
    cats = [
        "UAV-SEAD\nTCN Clean",
        f"UAV-SEAD\nSEU 1e-4\n({seu_u['edge_tcn_sram_ber_1e4_flips']} flips)",
        f"UAV-SEAD\nSEU 1e-3\n({seu_u['edge_tcn_sram_ber_1e3_flips']} flips)",
        f"NanoBench\nSEU 1e-3\n({seu_n['edge_tcn_sram_ber_1e3_flips']} flips)",
        "Track 2/3\n72 B TMR\n(576/576)",
        "Track 2/3\n24 B CRC\n(192/192)",
    ]
    vals = [
        mat_u["baseline_edge_tcn_fp32"]["R0_clean"]["auroc"],
        seu_u["edge_tcn_sram_ber_1e4_result"]["auroc"],
        seu_u["edge_tcn_sram_ber_1e3_result"]["auroc"],
        seu_n["edge_tcn_sram_ber_1e3_result"]["auroc"],
        seu_u["orbital_24b_crc16_and_72b_tmr"]["tmr_recovery_rate"],
        seu_u["orbital_24b_crc16_and_72b_tmr"]["crc16_catch_rate"],
    ]
    cols = ["#64748b", "#f59e0b", "#dc2626", "#b91c1c", "#7c3aed", "#059669"]
    bars = ax2.bar(np.arange(len(cats)), vals, width=0.58, color=cols, edgecolor="#0f172a", linewidth=0.6)
    ax2.axhline(0.50, color="#94a3b8", linestyle=":", linewidth=1.0, label="Random chance (AUROC = 0.50)")
    for b, v in zip(bars, vals):
        ax2.text(b.get_x() + b.get_width() / 2.0, v + 0.022, f"{v:.3f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold")
    ax2.set_xticks(np.arange(len(cats)))
    ax2.set_xticklabels(cats, fontsize=7.6)
    ax2.set_ylim(0.0, 1.15)
    ax2.set_ylabel("AUROC (1D-TCN) / Exact Single-Bit SEU Rate (TMR & CRC-16)")
    ax2.set_title("b   Hardware SRAM SEU Audit (UAV-SEAD & NanoBench)", loc="left", pad=8)
    ax2.legend(loc="upper left", fontsize=7.5)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.set_axisbelow(True)

    fig.subplots_adjust(top=0.89, bottom=0.18, left=0.065, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig4_sprint2_uav_footprint_and_seu.{ext}", dpi=300)
    plt.close(fig)


def main() -> None:
    setup_style()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    plot_fig3_uav_sead_and_nanobench_stress(data)
    plot_fig4_uav_latency_footprint_seu(data)
    print(f"[DONE] Saved 300 DPI Sprint 2 figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
