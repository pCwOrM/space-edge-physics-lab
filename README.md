# space-edge-physics-lab

**Three-Track Orbital Wildfire, UAV Reflex & Neuromorphic Space-Edge Benchmark Lab**  
*(Private collaborative research workspace: Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli)*

[![Track 1](https://img.shields.io/badge/Track%201-Joint%20Readable--Physics-2563eb?style=flat)](track1_joint_readable_physics/)
[![Track 2](https://img.shields.io/badge/Track%202-Hybrid%20Fusion-7c3aed?style=flat)](track2_hybrid_fusion/)
[![Track 3](https://img.shields.io/badge/Track%203-WERR%20Native-059669?style=flat)](track3_werr_native/)
[![Sprint 1](https://img.shields.io/badge/Sprint%201-Sen2Fire%20SEALED-059669?style=flat)](results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md)

---

## 1. Purpose & Three-Track Architecture

This repository benchmarks lightweight, radiation-tolerant, and interpretable physics/neuromorphic edge algorithms on real satellite wildfire imagery (**Sprint 1: Sen2Fire**, 2,466 real Sentinel-2 + Sentinel-5P patches, Zenodo `10881058`) and real UAV flight anomaly logs (**Sprint 2: UAV-SEAD / NanoBench**), targeting space-edge CubeSat payloads (OroraTech-class thermal/multispectral wildfire alerting) and domestic neuromorphic / edge NPU accelerators (`ISERA TURQ NPU`, `Plan-S` CubeSat constellations, `iCE40UP5K` FPGA, `180 nm GF180MCU`).

All three tracks plus an OroraTech-style depthwise-separable MobileNet-UNet (`EdgeFireNet`, `59,609` params) run on the **exact same official scene-grouped split** (`train`: `scene1+2` [1,458], `val`: `scene3` [504], blind `test`: `scene4` [504]) and **identical 6 orbital stress regimes** under [`benchmarks/sen2fire/`](benchmarks/sen2fire/):

| Track | Folder | Technology Scope & Attribution |
| :---: | :--- | :--- |
| **Track 1** | [`track1_joint_readable_physics/`](track1_joint_readable_physics/) | **Joint Readable-Physics (`K.A.Y. + V.D. + D.D.`):** Weight-free readable 2D local geometry & spectral operators (`0 B` operator weights + `224 B` linear head), exposure-invariant **`Patch P6` RMS** (`0.2x-5.0x` sun-glint shield), **`Lag-1` noise/cosmic-ray shield**, and CAMELS-style resolution-shortcut audit (`10m -> 20m`). |
| **Track 2** | [`track2_hybrid_fusion/`](track2_hybrid_fusion/) | **Hybrid Fusion (Joint + NASA Space Apps + WerrSoma):** Track 1 physical operators fused with **`[NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]`** (`24-byte <IffffBBH CRC-16` SEU-checked orbital alert packet, `567,979x` downlink reduction) and **`[WerrSoma / SomaOrbit]`** (`72-byte` TMR radiation lock + autonomous `50%` spectral band-dropout healing reflex; public Zenodo v2.0.0 interface only). |
| **Track 3** | [`track3_werr_native/`](track3_werr_native/) | **Pure WERR Native (`100%` Independent WERR Stack, zero Track 1 imports):** Pure **`[WerrSoma / SomaOrbit]`** Constant-Storage ($O(1)$ / `24-Byte` core, `72-Byte` TMR) Procedural Neural Synthesis (`Q16.16` integer arithmetic, Complex Quadratic Boundary Dynamics $\partial\mathcal{M}$, $\mathbb{Z}/9\mathbb{Z}$ Modular Residue Ring, biophysical GABAergic E/I homeostasis) + **`[NASA Space Apps 2026: OrbitalSAR Reflex]`** `24-byte CRC-16` packet. |

---

## 2. Sprint 1 Sealed Scoreboard (`Sen2Fire` Blind Held-Out `scene4`, 504 Real 512x512 Tiles)

Full analysis, physical formula inspection, and honest limitations: **[`results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md`](results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md)**  
Machine-readable sealed ledger: [`results/sen2fire_3track_results.json`](results/sen2fire_3track_results.json) (`SHA-256: adee1ec048271a8fcad1195583a50f482533065e6183f46cfcd1c0744f39a782`)

### 2A. On-Board CubeSat Tile Early-Alerting (`Patch AUROC / Patch AP / Patch F1`) & Footprint

| Model / Track | R0 Clean (`AUROC / AP / F1`) | R1 Exposure `0.2x-5.0x` | R2 Noise + Cosmic Spikes | R3a `50%` Aux Band Loss | R3b `50%` Random Band Loss | R4 `10m -> 20m` Resolution | Mean Stress AUROC (R1-R4) | Weight SRAM | 1-Thread CPU (`p50`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline: Edge CNN FP32** | `0.732 / 0.541 / 0.521` | `0.678 / 0.397 / 0.350` | `0.703 / 0.486 / 0.382` | `0.739 / 0.453 / 0.489` | `0.680 / 0.380 / 0.421` | `0.726 / 0.524 / 0.478` | `0.705` | `238,436 B` (`232.8 KB`) | `115.8 ms` |
| **Baseline: Edge CNN INT8** | `0.732 / 0.540 / 0.510` | `0.676 / 0.396 / 0.350` | `0.704 / 0.489 / 0.381` | `0.738 / 0.451 / 0.489` | `0.679 / 0.379 / 0.417` | `0.725 / 0.523 / 0.479` | `0.704` | `59,609 B` (`58.2 KB`) | `107.7 ms` |
| **Track 1: Joint Readable-Physics** | **`0.751`** `/ 0.524 / 0.480` | **`0.751`** `/ 0.524 / 0.480` | `0.715 / 0.489 / 0.399` | `0.561 / 0.296 / 0.288` | `0.527 / 0.211 / 0.320` | **`0.760`** `/ 0.535 / 0.466` | `0.663` | `0 B` ops (`224 B` head) | `107.9 ms` |
| **Track 2: Hybrid Fusion (`T1 + OrbitalSAR + WerrSoma`)** | `0.750 / 0.521 / 0.480` | `0.750 / 0.521 / 0.480` | **`0.721`** `/ 0.499 / 0.416` | `0.736 / 0.482 / 0.440` | `0.657 / 0.377 / 0.353` | `0.758 / 0.533 / 0.462` | **`0.725`** | `296 B` (`72 B` TMR) | `134.0 ms` |
| **Track 3: Pure WERR Native (`24 B` core / `72 B` TMR)** | `0.723 /` **`0.586 / 0.590`** | `0.723 /` **`0.586 / 0.590`** | `0.690 /` **`0.576 / 0.590`** | `0.702 /` **`0.586 / 0.531`** | `0.660 /` **`0.440`** `/ 0.380` | `0.719 /` **`0.580 / 0.600`** | `0.699` | **`24 B`** (`72 B` TMR) | **`79.7 ms`** |

### 2B. Hardware LEO Radiation Single-Event Upset (SEU) & 7.5x Exposure Invariance Audit

- **Edge CNN FP32 SRAM (`238,436 B`):** At realistic LEO unshielded SRAM `BER = 1e-4` (`166` bit-flips), `Patch AUROC` collapses from `0.732 -> 0.477` (below random chance) and `Pixel F1` collapses `0.125 -> 0.005` (`-95.8%`). At `BER = 1e-3` (`1,908` flips), output is completely dead (`0.500` AUROC / `0.000` F1).
- **Track 2 & Track 3 (`[OrbitalSAR Reflex]` + `[WerrSoma]`):** Exhaustive single-bit flip verification catches **`192/192` (`100.0%`)** flips in the `24-byte <IffffBBH CRC-16` alert frame and bit-exactly recovers **`576/576` (`100.0%`)** single-bit flips in the `72-byte` TMR core lock, while compressing raw `13.6 MB` tiles down to `24 bytes` (**`567,979x`** downlink bandwidth reduction).
- **Exact `7.5x` Exposure Shift Numerical Drift:** Edge CNN drifts by `0.3898`, while Track 1 (`2.6e-7`), Track 2 (`2.7e-7`), and Track 3 (`1.8e-7`) remain invariant to single-precision machine epsilon.
- **Honest Limitation (Coarse Pixel Segmentation):** Because `Sen2Fire` pixel masks derive from coarse 1 km MODIS polygons overlaid onto smoke-occluded 10 m scenes, the `59.6K`-param Edge CNN retains higher clean native `Pixel F1` (`0.125` vs `0.058` Track 1/2 and `0.044` Track 3), though it drops to `0.069` under exposure shift and `0.005` under LEO SRAM SEU. On orbit, Track 2 / Track 3 provide ultra-reliable, radiation-hard tile triage and `24-byte` alert framing without risking SRAM-induced mission failure.

![Sprint 1 Orbital Stress Comparison](results/figures/fig1_sen2fire_3track_orbital_stress.png)

![Sprint 1 Footprint vs Resilience and LEO SEU Audit](results/figures/fig2_sen2fire_footprint_and_seu.png)

---

## 3. Master Documents & Reproducibility

- **[`docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md`](docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md)**: Strategic analysis of OroraTech, ISERA (`TURQ NPU`), Dr. M. Umut Demirezen, Dr. Umut A. Yildiz (`Plan-S`), `UAV-SEAD`, `NanoBench`, `LifeLens`, and `GEMOT`, with explicit attribution to prior NASA Space Apps 2026 and WerrSoma work.
- **[`docs/IP_AND_TRACK_BOUNDARIES.md`](docs/IP_AND_TRACK_BOUNDARIES.md)**: Explicit three-track attribution, `WERR-STD-2026-REV4.1` terminology rules, and `TR 2026/016633` patent guardrails (public Zenodo v2.0.0 interface only).
- **[`results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md`](results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md)**: Full English + Turkish Sprint 1 empirical report.
- **[`results/SPRINT1_PLAIN_LANGUAGE_SUMMARY_TR.md`](results/SPRINT1_PLAIN_LANGUAGE_SUMMARY_TR.md)**: Plain-language Turkish summary of the Sprint 1 orbital wildfire benchmark findings.
- **Unit & Invariance Verification:** Run `python tests/test_three_tracks_unit.py` (verifies Track 3 AST independence, `192/192` CRC-16, `576/576` TMR, `7.5x` exposure invariance, and Lean 4 `Q16.16` parity).

---

## 4. Türkçe Özet (Sprint 1 Bulguları)

Bu çalışma reposu, uydu orman yangını tespiti (**Sprint 1: `Sen2Fire`**, 2.466 gerçek Sentinel-2 + Sentinel-5P yaması) ve İHA anomali refleksi (**Sprint 2: `UAV-SEAD` & `NanoBench`**) için üç kulvarı birebir aynı resmi sahne bölünmesi (`scene1+2` eğitim, `scene3` doğrulama, kör `scene4` test) ve aynı 6 yörünge stres testinde kıyaslar:

1. **Kulvar 1 (`track1_joint_readable_physics/`):** Ağırlıksız okunabilir fizik operatörleri + `Patch P6` + `Lag-1`. Temiz `scene4` üzerinde `0.751` Patch AUROC ile `232.8 KB` Edge CNN'i (`0.732`) geçti; `0.2x-5.0x` parlaklık kaymasında sıfır kayıp verdi (`2.6e-7` sapma) ve `10m -> 20m` çözünürlük testinde `0.760` AUROC ile kısayol taşımadığını kanıtladı. Ancak `%50` spektral bant kaybında korumasız ham oranlar `0.561` AUROC'a düştü.
2. **Kulvar 2 (`track2_hybrid_fusion/`):** Kulvar 1 + `[NASA Space Apps 2026: OrbitalSAR Reflex]` `24-bayt CRC-16` paketi + `[WerrSoma / SomaOrbit]` `72-bayt` TMR kilidi ve otonom `%50` bant kaybı iyileştirme refleksi. `%50` yardımcı bant kaybında Kulvar 1'i **`+17.5 puan`** kurtararak `0.736` AUROC'a taşıdı ve **5 stres rejiminin ortalamasında tüm modeller arasında 1. (`0.725` AUROC)** oldu (`296 bayt`, Edge CNN'den `805 kat` küçük).
3. **Kulvar 3 (`track3_werr_native/`):** Kulvar 1'den %100 bağımsız (sıfır ortak import), yalnızca **`24 bayt` çekirdek (`72 bayt` TMR)** boyutunda Sabit-Depolamalı $O(1)$ `WerrSoma-Core` (`Q16.16` Karmaşık Kuadratik Sınır Dinamikleri $\partial\mathcal{M}$, $\mathbb{Z}/9\mathbb{Z}$ Modüler Kalan Halkası, GABAerjik E/I homeostazı) + `24-bayt CRC-16` paketi. **6 yörünge rejiminin 6'sında da en yüksek `Patch AP` (`0.440-0.586`)**, 5/6 rejimde en yüksek `Patch F1` (`0.590-0.600`, Edge CNN parlaklık/kozmik ışın altında `0.350-0.382`'ye düşerken), **en hızlı tek çekirdek gecikmesi (`79.7 ms`)** ve `9.935 kat` küçük çekirdek belleğiyle (radyasyon SEU testinde Edge CNN `BER=1e-4`'te `0.477` AUROC ile çökerken `576/576` TMR kurtarma + `192/192` CRC-16 yakalama) yörünge erken uyarısında öne çıktı.
