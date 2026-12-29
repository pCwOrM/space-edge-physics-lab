#!/usr/bin/env python3
"""Generate publication-grade 300 DPI PNG + PDF comparison figures for Sprint 1 (Sen2Fire)."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_JSON = REPO_ROOT / "results" / "sen2fire_3track_results.json"
FIG_DIR = REPO_ROOT / "results" / "figures"

REGIME_LABELS = [
    ("R0_clean", "R0: Clean\n(Unseen Scene 4)"),
    ("R1_exposure_shift", "R1: Exposure Shift\n(0.2x-5.0x Glint)"),
    ("R2_noise_cosmic", "R2: Sensor Noise\n+ Cosmic Spikes"),
    ("R3a_bandloss_aux50", "R3a: 50% Aux\nBand Dropout"),
    ("R3b_bandloss_any50", "R3b: 50% Random\nBand Dropout"),
    ("R4_res_10m_to_20m", "R4: Resolution\n(10m -> 20m)"),
]


def setup_pub_style() -> None:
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


def build_model_order(data: dict) -> list[tuple[str, str, str]]:
    mem = data["storage_footprint_bytes"]
    fp32_kb = mem["baseline_edge_cnn_fp32"] / 1024.0
    int8_kb = mem["baseline_edge_cnn_int8"] / 1024.0
    t1_b = mem["track1_linear_readout_fp32"]
    t2_b = mem["track2_linear_readout_fp32"] + mem["track2_tmr_lock_bytes"]
    t3_c = mem["track3_werr_native_core_bytes"]
    t3_t = mem["track3_werr_native_tmr_bytes"]
    return [
        ("baseline_edge_cnn_fp32", f"Edge CNN FP32 ({fp32_kb:.1f} KB)", "#64748b"),
        ("baseline_edge_cnn_int8", f"Edge CNN INT8 ({int8_kb:.1f} KB)", "#94a3b8"),
        ("track1_joint_readable_physics", f"Track 1: Joint Readable-Physics (0 B ops + {t1_b} B head)", "#2563eb"),
        ("track2_hybrid_fusion", f"Track 2: Hybrid Fusion ({t2_b} B w/ 72 B TMR)", "#7c3aed"),
        ("track3_werr_native_24b", f"Track 3: WERR Native ({t3_c} B core / {t3_t} B TMR)", "#059669"),
    ]


def plot_fig1_orbital_stress_matrix(data: dict) -> None:
    """Fig 1: Three-panel comparison across all 6 orbital stress regimes (Patch AUROC, Patch F1, Pixel F1)."""
    mat = data["results_matrix"]
    model_order = build_model_order(data)
    fig, axes = plt.subplots(3, 1, figsize=(11.8, 10.6), sharex=True, gridspec_kw={"hspace": 0.26})

    x = np.arange(len(REGIME_LABELS))
    width = 0.155
    offsets = (np.arange(len(model_order)) - (len(model_order) - 1) / 2.0) * width

    specs = [
        (axes[0], "patch_auroc", "Tile Early-Alert AUROC", "a   On-Board CubeSat Wildfire Tile Alerting (Patch AUROC across 6 Orbital Regimes)", (0.0, 1.08), 0.015),
        (axes[1], "patch_f1", "Tile Early-Alert F1", "b   On-Board CubeSat Wildfire Tile Alerting (Patch F1 at Val-Calibrated Threshold)", (0.0, 0.82), 0.014),
        (axes[2], "pixel_f1", "Pixel-Level Fire F1", "c   Native 512x512 Pixel Segmentation F1 (Coarse MODIS-Polygon Smoke/Fire Labels)", (0.0, 0.24), 0.005),
    ]

    for ax, metric, ylabel, title, ylim, dy in specs:
        for idx, (mkey, mlabel, mcol) in enumerate(model_order):
            vals = [mat[mkey][rkey][metric] for rkey, _ in REGIME_LABELS]
            bars = ax.bar(
                x + offsets[idx],
                vals,
                width=width * 0.92,
                label=mlabel,
                color=mcol,
                edgecolor="#1e293b",
                linewidth=0.45,
            )
            for b, v in zip(bars, vals):
                ax.text(
                    b.get_x() + b.get_width() / 2.0,
                    v + dy,
                    f"{v:.2f}",
                    ha="center",
                    va="bottom",
                    fontsize=6.8,
                    rotation=90,
                    color="#0f172a",
                )
        ax.set_ylabel(ylabel)
        ax.set_title(title, loc="left", pad=7)
        ax.set_ylim(*ylim)
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        ax.set_axisbelow(True)

    axes[2].set_xticks(x)
    axes[2].set_xticklabels([lbl for _, lbl in REGIME_LABELS], fontsize=9.0)
    axes[0].legend(loc="upper center", bbox_to_anchor=(0.5, 1.32), ncol=3, fontsize=8.3)

    fig.subplots_adjust(top=0.89, bottom=0.07, left=0.07, right=0.985)
    for ext in ("png", "pdf"):
        out = FIG_DIR / f"fig1_sen2fire_3track_orbital_stress.{ext}"
        fig.savefig(out, dpi=300)
    plt.close(fig)


def plot_fig2_footprint_seu_tradeoff(data: dict) -> None:
    """Fig 2: (a) Model SRAM Footprint vs Mean Stress AUROC (zero-overlap callouts); (b) LEO SEU Audit."""
    mat = data["results_matrix"]
    mem = data["storage_footprint_bytes"]
    seu = data["hardware_seu_audit"]
    lat = data["single_thread_edge_latency"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.0), gridspec_kw={"wspace": 0.27})

    stress_keys = [
        "R1_exposure_shift",
        "R2_noise_cosmic",
        "R3a_bandloss_aux50",
        "R3b_bandloss_any50",
        "R4_res_10m_to_20m",
    ]

    # Explicit non-overlapping data-coordinate text boxes with clean leader lines
    points = [
        (
            "track3_werr_native_24b",
            "Track 3: WERR Native\n24 B core / 72 B TMR",
            mem["track3_werr_native_tmr_bytes"],
            "#059669",
            "*",
            (16.0, 0.805),
        ),
        (
            "track2_hybrid_fusion",
            "Track 2: Hybrid Fusion\n72 B TMR + 224 B head (296 B)",
            mem["track2_linear_readout_fp32"] + mem["track2_tmr_lock_bytes"],
            "#7c3aed",
            "P",
            (550.0, 0.905),
        ),
        (
            "track1_joint_readable_physics",
            "Track 1: Joint Readable-Physics\n0 B ops + 224 B linear head",
            mem["track1_linear_readout_fp32"],
            "#2563eb",
            "^",
            (22.0, 0.505),
        ),
        (
            "baseline_edge_cnn_int8",
            f"Edge CNN INT8 ({mem['baseline_edge_cnn_int8']/1024.0:.1f} KB)",
            mem["baseline_edge_cnn_int8"],
            "#94a3b8",
            "D",
            (22000.0, 0.815),
        ),
        (
            "baseline_edge_cnn_fp32",
            f"Edge CNN FP32 ({mem['baseline_edge_cnn_fp32']/1024.0:.1f} KB)",
            mem["baseline_edge_cnn_fp32"],
            "#64748b",
            "s",
            (20000.0, 0.505),
        ),
    ]

    for mkey, lbl, b_sz, col, mk, (tx, ty) in points:
        mean_auroc = float(np.mean([mat[mkey][rk]["patch_auroc"] for rk in stress_keys]))
        clean_auroc = mat[mkey]["R0_clean"]["patch_auroc"]
        ms = lat[mkey]["single_thread_latency_ms_p50"]
        sz_m = 220 if mk == "*" else 115
        ax1.scatter(b_sz, mean_auroc, s=sz_m, color=col, marker=mk, edgecolor="#0f172a", linewidth=0.75, zorder=5)
        ax1.annotate(
            f"{lbl}\nStress={mean_auroc:.3f} | Clean={clean_auroc:.3f} | {ms:.0f} ms",
            xy=(b_sz, mean_auroc),
            xytext=(tx, ty),
            textcoords="data",
            fontsize=7.4,
            color="#0f172a",
            bbox=dict(boxstyle="round,pad=0.28", facecolor="white", edgecolor=col, alpha=0.95, lw=0.9),
            arrowprops=dict(arrowstyle="-|>", color=col, lw=0.95, shrinkA=2, shrinkB=6, connectionstyle="arc3,rad=0.08"),
            zorder=6,
        )

    ax1.set_xscale("log")
    ax1.set_xlim(14, 4.0e6)
    ax1.set_ylim(0.46, 0.99)
    ax1.set_xlabel("Model Parameter Footprint in SRAM (Bytes, log scale)")
    ax1.set_ylabel("Mean Patch AUROC across 5 Orbital Stress Regimes (R1-R4)")
    ax1.set_title("a   Memory Footprint vs Orbital Stress Resilience", loc="left", pad=8)
    ax1.grid(True, which="both", linestyle="--", alpha=0.30)

    # Panel (b): Hardware Radiation SEU Survival
    cats = [
        "Edge CNN\nClean",
        f"Edge CNN\nSEU 1e-4\n({seu['edge_cnn_sram_ber_1e4_flips']} flips)",
        f"Edge CNN\nSEU 1e-3\n({seu['edge_cnn_sram_ber_1e3_flips']} flips)",
        "Track 2/3\n72 B TMR\n(576/576 bits)",
        "Track 2/3\n24 B CRC-16\n(192/192 bits)",
    ]
    vals = [
        mat["baseline_edge_cnn_fp32"]["R0_clean"]["patch_auroc"],
        seu["edge_cnn_sram_ber_1e4_result"]["patch_auroc"],
        seu["edge_cnn_sram_ber_1e3_result"]["patch_auroc"],
        seu["orbital_24b_crc16_and_72b_tmr"]["tmr_recovery_rate"],
        seu["orbital_24b_crc16_and_72b_tmr"]["crc16_catch_rate"],
    ]
    cols = ["#64748b", "#f59e0b", "#dc2626", "#7c3aed", "#059669"]
    bars = ax2.bar(np.arange(len(cats)), vals, width=0.56, color=cols, edgecolor="#0f172a", linewidth=0.6)
    ax2.axhline(0.50, color="#94a3b8", linestyle=":", linewidth=1.0, label="Random chance (AUROC = 0.50)")
    for b, v in zip(bars, vals):
        ax2.text(b.get_x() + b.get_width() / 2.0, v + 0.022, f"{v:.3f}", ha="center", va="bottom", fontsize=8.4, fontweight="bold")
    ax2.set_xticks(np.arange(len(cats)))
    ax2.set_xticklabels(cats, fontsize=8.0)
    ax2.set_ylim(0.0, 1.15)
    ax2.set_ylabel("Patch AUROC (CNN) / Exact Single-Bit SEU Rate (TMR & CRC-16)")
    ax2.set_title("b   LEO Radiation Single-Event Upset (SEU) Audit", loc="left", pad=8)
    ax2.legend(loc="upper left", fontsize=7.6)
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.set_axisbelow(True)

    fig.subplots_adjust(top=0.89, bottom=0.17, left=0.065, right=0.985)
    for ext in ("png", "pdf"):
        out = FIG_DIR / f"fig2_sen2fire_footprint_and_seu.{ext}"
        fig.savefig(out, dpi=300)
    plt.close(fig)


def main() -> None:
    setup_pub_style()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    plot_fig1_orbital_stress_matrix(data)
    plot_fig2_footprint_seu_tradeoff(data)
    print(f"[DONE] Saved 300 DPI PNG + PDF figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
