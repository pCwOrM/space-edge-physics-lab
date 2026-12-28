# space-edge-physics-lab

**Three-Track Orbital Wildfire, UAV Reflex & Neuromorphic Space-Edge Benchmark Lab**  
*(Private collaborative research workspace: Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli)*

[![Track 1](https://img.shields.io/badge/Track%201-Joint%20Readable--Physics-2563eb?style=flat)](track1_joint_readable_physics/)
[![Track 2](https://img.shields.io/badge/Track%202-Hybrid%20Fusion-7c3aed?style=flat)](track2_hybrid_fusion/)
[![Track 3](https://img.shields.io/badge/Track%203-WERR%20Native-059669?style=flat)](track3_werr_native/)

---

## 1. Purpose & Three-Track Architecture

This repository benchmarks lightweight, radiation-tolerant, and interpretable physics/neuromorphic edge algorithms on real satellite wildfire imagery (**Sprint 1: Sen2Fire / WildfireSpreadTS**) and real UAV flight anomaly logs (**Sprint 2: UAV-SEAD / NanoBench**), targeting space-edge CubeSat payloads (OroraTech-class thermal/multispectral wildfire alerting) and domestic neuromorphic / edge NPU accelerators (`ISERA TURQ NPU`, `Plan-S` CubeSat constellations, `iCE40UP5K` FPGA, `180 nm GF180MCU`).

All three tracks run on the **exact same datasets, identical scene-grouped train/validation/test splits, and identical orbital stress tests** under [`benchmarks/`](benchmarks/):

| Track | Folder | Technology Scope & Attribution |
| :---: | :--- | :--- |
| **Track 1** | [`track1_joint_readable_physics/`](track1_joint_readable_physics/) | **Joint Readable-Physics (`K.A.Y. + V.D. + D.D.`):** Weight-free readable 2D local geometry & spectral operators, exposure-invariant **`Patch P6` RMS** (`0.2x-5.0x` sun-glint/radiometric shift shield), **`Lag-1` noise/glitch shield**, resolution-shortcut audit (CAMELS protocol), `180 nm GF180MCU` / `iCE40UP5K` silicon path, and Core Lean 4.21.0 proofs. |
| **Track 2** | [`track2_hybrid_fusion/`](track2_hybrid_fusion/) | **Hybrid Fusion (Joint + NASA Space Apps + WerrSoma):** Track 1 physical operators fused with **`[NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]`** (`24-byte <IffffBBH CRC-16` SEU-checked orbital alert packet + Sentinel-2/SAR framing) and **`[WerrSoma / SomaOrbit]`** (`24-byte` Constant-Storage $O(1)$ / `72-byte` TMR radiation lock + `50%` spectral/channel dropout reflex; public Zenodo v2.0.0 interface only). |
| **Track 3** | [`track3_werr_native/`](track3_werr_native/) | **Pure WERR Native (`100%` Independent WERR Stack):** Pure **`[WerrSoma / SomaOrbit]`** Constant-Storage ($O(1)$ / `24-Byte`) Procedural Neural Synthesis (`Q16.16` integer arithmetic, Complex Quadratic Boundary Dynamics $\partial\mathcal{M}$, $\mathbb{Z}/9\mathbb{Z}$ Modular Residue Ring, refractory + GABAergic homeostasis) + **`[NASA Space Apps 2026: OrbitalSAR Reflex]`** `24-byte CRC-16` binary protocol. |

---

## 2. Master Roadmap & Strategy Documents

- **[`docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md`](docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md)**: Complete Turkish/technical strategic analysis of OroraTech, ISERA (`TURQ NPU`), Dr. M. Umut Demirezen, Dr. Umut A. Yildiz (`Plan-S`), `UAV-SEAD`, `NanoBench`, `LifeLens`, and `GEMOT`, with explicit source attribution for all prior NASA Space Apps 2026 and WerrSoma synergies, plus the 4-sprint roadmap.
- **[`docs/IP_AND_TRACK_BOUNDARIES.md`](docs/IP_AND_TRACK_BOUNDARIES.md)**: Explicit three-track attribution, `WERR-STD-2026-REV4.1` terminology rules, and `TR 2026/016633` patent boundaries (no confidential hardware/electrode fabrication claims in code).

---

## 3. Sprint 1 Live Scoreboard (`Sen2Fire`: 2,466 Real Sentinel-2 + Sentinel-5P Patches)

*Sprint 1 benchmark is currently running on `pcworm-root` (40-thread Xeon, 251 GiB RAM). Verified metrics, 300 DPI figures, and SHA-256 receipts will populate here upon completion.*

| Model / Track | Clean Patch AUROC / F1 | Clean Pixel F1 / AP | `0.2x-5.0x` Exposure Shift | Sensor Noise + SEU Glitch | `50%` Band Loss | Resolution (`10m -> 20m`) | Weight SRAM | CPU Latency |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline: Quantized Edge CNN** | *running* | *running* | *running* | *running* | *running* | *running* | pending | pending |
| **Track 1: Joint Readable-Physics** | *running* | *running* | *running* | *running* | *running* | *running* | `0 B` (operators) | pending |
| **Track 2: Hybrid Fusion (`T1 + OrbitalSAR + WerrSoma`)** | *running* | *running* | *running* | *running* | *running* | *running* | `72 B` (TMR) | pending |
| **Track 3: Pure WERR Native (`WerrSoma + 24B CRC-16`)** | *running* | *running* | *running* | *running* | *running* | *running* | `24 B` (`72 B` TMR) | pending |

---

## 4. Türkçe Özet

Bu özel çalışma reposu, uydu orman yangını tespiti (**Sprint 1: `Sen2Fire`**), İHA durum kestirimi anomalisi (**Sprint 2: `UAV-SEAD` & `NanoBench`**) ve uzayda çalışan düşük güçlü nöromorfik/edge hızlandırıcılar (`ISERA TURQ NPU`, `Plan-S` CubeSat, `iCE40UP5K` FPGA, `180 nm GF180MCU`) için **üç ayrı kulvarı birebir aynı veri ve aynı yörünge stres testlerinde** adilce kıyaslar:

1. **Kulvar 1 (`track1_joint_readable_physics/`):** Kamer Ali ile birlikte geliştirilen ağırlıksız okunabilir fizik operatörleri, `Patch P6`, `Lag-1` ve çözünürlük kısayolu protokolü.
2. **Kulvar 2 (`track2_hybrid_fusion/`):** Kulvar 1 + önceki NASA Space Apps (`OrbitalSAR Reflex`, `AegisSat`) `24-bayt CRC-16` yörünge alarm paketi + `WerrSoma / SomaOrbit` (`72-bayt` TMR SEU kilidi + `%50` kanal kaybında kararlı refleks) hibrit birleşimi.
3. **Kulvar 3 (`track3_werr_native/`):** Yalnızca kendi WERR / `WerrSoma` (Sabit-Depolamalı 24-Bayt $O(1)$ Prosedürel Sentez, Karmaşık Kuadratik Sınır Dinamikleri $\partial\mathcal{M}$, $\mathbb{Z}/9\mathbb{Z}$ Modüler Kalan Halkası) + `24-bayt CRC-16` hattımız.

Detaylı stratejik analiz ve 4 sprintlik yol haritası için: [`docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md`](docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md).
