#!/usr/bin/env python3
"""Generate publication-grade 300 DPI PNG + PDF figures for Sprint 5 (`WildfireSpreadTS` 2D+Time):
  - Fig 9: Full-Scene AP & Anti-Tautology Newly-Burned Frontier AP across 6 Orbital/Atmospheric Stress Regimes
  - Fig 10: Top Readable Physical Drivers (shape/along/Lag-1/Advection) & 5-Point Monte Carlo SRAM SEU Curves
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
S5_JSON = REPO_ROOT / "results" / "sprint5" / "sprint5_wildfirespreadts_results.json"
FIG_DIR = REPO_ROOT / "results" / "figures"

REGIMES = [
    ("R0_clean", "R0: Clean\n(Unseen 2021)"),
    ("R1_sensor_scale_drift", "R1: Scale Drift\n(0.2x-5.0x)"),
    ("R2_noise_and_viirs_glitches", "R2: Noise +\nVIIRS Glitches"),
    ("R3a_weather_outage_50", "R3a: 50% Met/\nGFS Outage"),
    ("R3b_random_band_loss_50", "R3b: 50% Random\nBand Loss"),
    ("R4_spatial_coarsening_2x", "R4: 2x Coarse\n(375m -> 750m)"),
]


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


def plot_fig9_wsts_stress_and_frontier(data: dict) -> None:
    mem = data["storage_footprint_bytes"]
    mat = data["results_matrix"]
    u_kb = mem["baseline_edge_unet_fp32"] / 1024.0
    t1_b = mem["track1_folded_head_fp32"]
    t2_b = mem["track2_full_weight_tmr_bytes"]

    models = [
        ("persistence_ring_diagnostic", "Persistence Ring Diagnostic (0 B)", "#cbd5e1"),
        ("baseline_edge_unet_fp32", f"Edge Spatiotemporal U-Net FP32 ({u_kb:.0f} KB)", "#64748b"),
        ("track1_spatiotemporal_physics", f"Track 1: Joint 2D+T Physics (0 B ops + {t1_b} B)", "#2563eb"),
        ("track2_hybrid_fusion_tmr", f"Track 2: Hybrid + Full TMR ({t2_b} B)", "#7c3aed"),
        ("track3_werr_native_24b", "Track 3: Pure WERR Native (24 B / 72 B TMR)", "#059669"),
    ]

    fig, axes = plt.subplots(2, 1, figsize=(12.2, 8.6), sharex=True, gridspec_kw={"hspace": 0.28})
    x = np.arange(len(REGIMES))
    width = 0.155
    offsets = (np.arange(len(models)) - (len(models) - 1) / 2.0) * width

    n_te = data["dataset_manifest"]["splits"]["test"]["n_triplets"]
    n_fi = data["dataset_manifest"]["splits"]["test"]["n_fires"]

    for ax, metric, ylabel, title in [
        (axes[0], "ap", "Full-Scene Next-Day Fire AP",
         f"a   WildfireSpreadTS Blind 2021 Season ({n_fi} Fires, {n_te} Multi-Day Triplets): Full-Scene Next-Day AP"),
        (axes[1], "frontier_ap", "Newly-Burned Frontier AP (fire_t = 0)",
         "b   Anti-Tautology Newly-Burned Expansion Frontier AP (Strictly Outside Today's Fire Perimeter)"),
    ]:
        ymax = 0.0
        for idx, (mkey, mlbl, mcol) in enumerate(models):
            vals = [mat[mkey][rk][metric] for rk, _ in REGIMES]
            ymax = max(ymax, max(vals))
            bars = ax.bar(x + offsets[idx], vals, width=width * 0.92, label=mlbl, color=mcol, edgecolor="#1e293b", linewidth=0.45)
            for b, v in zip(bars, vals):
                ax.text(
                    b.get_x() + b.get_width() / 2.0,
                    v + max(0.008, ymax * 0.02),
                    f"{v:.2f}",
                    ha="center", va="bottom", fontsize=6.7, rotation=90, color="#0f172a",
                )
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", pad=7)
        ax.set_ylim(0.0, min(1.08, ymax * 1.28 + 0.04))
        ax.grid(axis="y", linestyle="--", alpha=0.32)
        ax.set_axisbelow(True)

    axes[1].set_xticks(x)
    axes[1].set_xticklabels([lbl for _, lbl in REGIMES], fontsize=8.8)
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, 1.24), ncol=3, fontsize=8.0)
    fig.subplots_adjust(top=0.87, bottom=0.10, left=0.075, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig9_sprint5_wsts_spatiotemporal_stress.{ext}", dpi=300)
    plt.close(fig)


def plot_fig10_wsts_drivers_and_seu(data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.3), gridspec_kw={"wspace": 0.30})

    # Panel (a): Top 10 Readable Physical Weights (signed)
    top_f = data["top_interpretable_physical_weights"][:10]
    names = [d["name"] for d in top_f]
    wts = [d["folded_weight"] for d in top_f]
    cols = ["#059669" if w >= 0 else "#dc2626" for w in wts]
    y = np.arange(len(names))
    bars = ax1.barh(y, wts, height=0.62, color=cols, edgecolor="#0f172a", lw=0.5)
    ax1.axvline(0.0, color="#475569", lw=1.0)
    lim = max(abs(w) for w in wts) * 1.32 + 0.2
    ax1.set_xlim(-lim, lim)
    for b, w in zip(bars, wts):
        dx = lim * 0.03 if w >= 0 else -lim * 0.03
        ha = "left" if w >= 0 else "right"
        ax1.text(w + dx, b.get_y() + b.get_height() / 2.0, f"{w:+.2f}", va="center", ha=ha, fontsize=7.5, fontweight="bold", color="#0f172a")
    ax1.set_yticks(y)
    ax1.set_yticklabels(names, fontsize=8.0)
    ax1.invert_yaxis()
    ax1.set_xlabel("Folded Linear Readout Weight (Green = Spread Driver, Red = Barrier)")
    ax1.set_title("a   Top 10 Readable Spatiotemporal Physical Drivers", loc="left", pad=9)
    ax1.grid(axis="x", linestyle="--", alpha=0.30)
    ax1.set_axisbelow(True)

    # Panel (b): 5-Point Monte Carlo Hardware SRAM SEU Audit
    seu = data["hardware_sram_seu_mc_curves"]
    mem = data["storage_footprint_bytes"]
    bers = np.array([1e-6, 1e-5, 1e-4, 3e-4, 1e-3])
    bkeys = ["1e-06", "1e-05", "1e-04", "3e-04", "1e-03"]

    u_ap = np.array([seu[k]["edge_unet_fp32"]["ap_mean"] for k in bkeys])
    t1_ap = np.array([seu[k]["track1_bare"]["ap_mean"] for k in bkeys])
    t2_ap = np.array([seu[k]["track2_full_tmr"]["ap_mean"] for k in bkeys])

    ax2.plot(bers, t2_ap, color="#7c3aed", marker="P", markersize=7.5, lw=2.4,
             label=f"Track 2 Full-Weight 3x TMR ({mem['track2_full_weight_tmr_bytes']} B)", zorder=5)
    ax2.plot(bers, t1_ap, color="#2563eb", marker="^", markersize=6.5, lw=1.9, linestyle="--",
             label=f"Track 1 Bare SRAM ({mem['track1_folded_head_fp32']+4} B, No TMR)", zorder=4)
    ax2.plot(bers, u_ap, color="#dc2626", marker="o", markersize=6.5, lw=2.1,
             label=f"Edge Spatiotemporal U-Net ({mem['baseline_edge_unet_fp32']/1024:.0f} KB)", zorder=4)

    u_col = seu["1e-03"]["edge_unet_fp32"]["collapse_rate"] * 100.0
    t1_col = seu["1e-03"]["track1_bare"]["collapse_rate"] * 100.0
    t2_ex = seu["1e-03"]["track2_full_tmr"]["exact_survival"] * 100.0
    t2_col = seu["1e-03"]["track2_full_tmr"]["collapse_rate"] * 100.0
    t3_ex = seu["1e-03"]["track3_72b_tmr"]["exact_survival"] * 100.0

    ax2.text(
        0.97, 0.38,
        f"At BER = 1e-3 (LEO radiation):\n"
        f"  T2 Full TMR: {t2_ap[-1]:.3f} AP ({t2_ex:.0f}% exact, {t2_col:.0f}% col.)\n"
        f"  T3 72 B TMR: {t3_ex:.0f}% exact bit survival\n"
        f"  T1 Bare: {t1_ap[-1]:.3f} AP ({t1_col:.0f}% collapse)\n"
        f"  Edge U-Net: {u_ap[-1]:.3f} AP ({u_col:.0f}% collapse)",
        transform=ax2.transAxes,
        ha="right", va="center", fontsize=6.8,
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#f8fafc", edgecolor="#7c3aed", alpha=0.96, lw=0.9),
        zorder=6,
    )

    ymax_b = max(float(np.max(t2_ap)), float(np.max(t1_ap)), float(np.max(u_ap)))
    ax2.set_xscale("log")
    ax2.set_xlim(7e-7, 1.5e-3)
    ax2.set_ylim(-0.02, max(0.65, ymax_b * 1.45))
    ax2.set_xlabel("Hardware SRAM Bit Error Rate (BER, log scale)")
    ax2.set_ylabel("Mean Next-Day Spread AP under SRAM Bit-Flips")
    ax2.set_title("b   WildfireSpreadTS 5-Point Monte Carlo SRAM SEU Audit", loc="left", pad=9)
    ax2.legend(loc="upper right", fontsize=7.2)
    ax2.grid(True, which="both", linestyle="--", alpha=0.30)

    fig.subplots_adjust(top=0.89, bottom=0.14, left=0.16, right=0.985)
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"fig10_sprint5_wsts_interpretability_and_seu.{ext}", dpi=300)
    plt.close(fig)


def main() -> None:
    setup_style()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(S5_JSON.read_text(encoding="utf-8"))
    plot_fig9_wsts_stress_and_frontier(data)
    plot_fig10_wsts_drivers_and_seu(data)
    print(f"[DONE] Saved 300 DPI Sprint 5 figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
