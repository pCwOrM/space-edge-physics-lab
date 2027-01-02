# space-edge-physics-lab

**Three-Track Orbital Wildfire, UAV Reflex & Neuromorphic Space-Edge Benchmark Lab**  
*(Private collaborative research workspace: Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli)*

[![Track 1](https://img.shields.io/badge/Track%201-Joint%20Readable--Physics-2563eb?style=flat)](track1_joint_readable_physics/)
[![Track 2](https://img.shields.io/badge/Track%202-Hybrid%20Fusion-7c3aed?style=flat)](track2_hybrid_fusion/)
[![Track 3](https://img.shields.io/badge/Track%203-WERR%20Native-059669?style=flat)](track3_werr_native/)
[![Sprint 1](https://img.shields.io/badge/Sprint%201-Sen2Fire%20SEALED-059669?style=flat)](results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md)
[![Sprint 2](https://img.shields.io/badge/Sprint%202-UAV--SEAD%20%2B%20NanoBench%20SEALED-059669?style=flat)](results/SPRINT2_UAV_3TRACK_REPORT.md)
[![Sprint 3](https://img.shields.io/badge/Sprint%203-C99%20%2B%20iCE40UP5K%20RTL%20SEALED-059669?style=flat)](results/SPRINT3_HARDWARE_SILICON_REPORT.md)
[![Sprint 4](https://img.shields.io/badge/Sprint%204-All--3%20C99%20%2B%20Dual--Tier%20FPGA%20SEALED-059669?style=flat)](results/SPRINT4_ALL3_HARDWARE_SILICON_REPORT.md)
[![Sprint 5](https://img.shields.io/badge/Sprint%205-WildfireSpreadTS%202D%2BTime%20SEALED-059669?style=flat)](results/SPRINT5_WILDFIRESPREADTS_REPORT.md)
[![Sprint 6](https://img.shields.io/badge/Sprint%206-Turkey%202025%20FIRMS%20Zero--Shot%20SEALED-059669?style=flat)](results/SPRINT6_TURKEY_FIRMS_2025_REPORT.md)
[![Sprint 7](https://img.shields.io/badge/Sprint%207-PyroNear%20Early%20Smoke%20SEALED-059669?style=flat)](results/SPRINT7_PYRONEAR_EARLY_SMOKE_REPORT.md)
[![Live Cockpit](https://img.shields.io/badge/Live%20Demo-Engineering%20Cockpit-38bdf8?style=flat)](https://pcworm.github.io/space-edge-physics-lab/)
[![Executive TR 2025](https://img.shields.io/badge/Live%20Briefing-Turkey%202025%20Executive%20Mode-0369a1?style=flat)](https://pcworm.github.io/space-edge-physics-lab/executive.html)

---

## 1. Purpose & Three-Track Architecture

This repository benchmarks lightweight, radiation-tolerant, and interpretable physics/neuromorphic edge algorithms across **four real aerospace benchmarks** under identical zero-leakage splits and orbital/field stress tests:
- **Sprint 1 (`Sen2Fire`, Satellite Wildfire):** `2,466` real Sentinel-2 + Sentinel-5P tiles (Zenodo `10881058`), blind test on unseen `scene4` (`504` tiles).
- **Sprint 2A (`UAV-SEAD`, Full-Scale PX4 UAVs):** `1,255` real categorized PX4 flights across `140` dates (*arXiv:2602.13900*), blind test on `28` unseen flight dates (`215` flights, `4,835` windows).
- **Sprint 2B (`NanoBench`, 27g Crazyflie 2.1 Nano-Quadrotors):** `107` real flights (`435,394` 100 Hz rows, *arXiv:2603.09908*), blind test on `21` unseen flights detecting real mm-accurate Vicon-verified onboard EKF divergence (`> 0.20 m`) from onboard sensors only.
- **Sprint 3 (Bare-Metal C99, Lattice `iCE40UP5K` Silicon RTL & 5-Seed / SEU Rigor):** Zero-malloc C99 (`3,759 B` `.text`, `0 B` `.data/.bss`, **`102.34 kHz`**, `0.0` bit-exact diff vs Python across `5,776` UAV windows), real `Yosys 0.33` synthesis onto a $5 Lattice `iCE40UP5K` FPGA (**`999 SB_LUT4` [`18.92%`], `3/8` DSPs, `0` BRAM, `iverilog PASS`**), `5`-seed TCN + `1,000`-resample paired bootstrap `95%` CIs (`P = 1.000` on severe stress), and `5`-point Monte Carlo SRAM SEU curves (`BER = 1e-6..1e-3`).
- **Sprint 4 (All-3-Tracks Zero-Malloc C99, Full-Weight 3x TMR SEU & Unified Dual-Tier $5 FPGA):** Brings **Track 1 & Track 2** into `< 10 KB` total zero-malloc C99 (`23.03 / 20.42 / 89.12 kHz` on `UAV-SEAD`, `<= 8.9e-8` parity across `5,776` windows), proves **`100.0%` exact survival / `0.0%` collapse** for Full-Weight 3x TMR Track 2 (`900-1,068 B`) at `BER = 1e-3` (vs `4-6%` bare Track 1 and `70-90%` 1D-TCN), and synthesizes **ALL 3 TRACKS + Unified Dual-Tier Avionics Top (`1,436 SB_LUT4` [`27.2%`], `4/8` DSPs, `0` BRAM)** onto ONE $5 `iCE40UP5K` FPGA (`iverilog PASS`).
- **Sprint 5 (`WildfireSpreadTS`, Official 2018-2021 Spatiotemporal 2D+Time Wildfire & Atmospheric Spread):** `333` multi-day 23-channel `375 m` VIIRS + GridMET + GFS + terrain triplets (`Zenodo 8006177`), blind test on unseen **2021** wildfire season (`14` fires, `82` triplets, `1.34M` exact pixels), auditing both Full-Scene AP and **Anti-Tautology Newly-Burned Expansion Frontier AP (`fire_t == 0`)** against a strong 40-epoch `247 KB` `EdgeFireSpreadUNet` (`0.429` clean AP). Track 2 (`456 B` Full 3x TMR) wins **#1 overall (`0.440` clean / `0.426` mean stress Full AP; `0.233` clean / `0.227` mean stress Frontier AP)**, Track 1 (`148 B`) exposes verbatim `shape(g)`/`along(g)`/`Lag-1` as the top learned physical spread drivers, and Track 3 (`24 B`) wins `R2` glitch stress (`0.403` AP), global AUROC (`0.970`), and speed (`11.95 ms`, `4.34x` faster than U-Net).
- **Sprint 6 (Turkey Summer 2025 Zero-Shot Cross-Continent Wildfire Briefing):** Zero-shot transfer of US-trained models onto `7` real Summer 2025 Turkish megafires (`NASA FIRMS VIIRS-SNPP 2025` + `Open-Meteo ERA5` + `SRTM DEM`, `180,224` pixels, `0` Turkish training pixels; `2026` annual NASA FIRMS Turkey CSV verified `HTTP 404` as of Jan 2, 2027). Track 2 (`456 B`) leads clean (`0.957` AUROC / `0.072` AP), beats U-Net `12.0x` on solar glint, and survives `50/50` SEU trials. Full report: [`results/SPRINT6_TURKEY_FIRMS_2025_REPORT.md`](results/SPRINT6_TURKEY_FIRMS_2025_REPORT.md) · Türkçe Özet: [`results/SPRINT6_TURKEY_FIRMS_2025_SUMMARY_TR.md`](results/SPRINT6_TURKEY_FIRMS_2025_SUMMARY_TR.md).
- **Sprint 7 (`PyroNear / Pyro-SDIS`, Early Smoke Camera Detection for Forest Watchtowers & Industrial Safety):** Strict single-frame evaluation on `12,378` real 1280x720 RGB camera frames (`11,249` train / `1,129` val, `162,576` 16x9 sectors, `121` chronological smoke sequences, `143` hard non-smoke sequences including `ENGIE` industrial cameras). Track 2 (`456 B` Full 3x TMR) achieves **`0.845` Sector AUROC** (`629x` smaller than `287 KB` `EdgeSmokeCNN`'s `0.839`), **`81.8%` Frame-1 (`0.0s` median latency)** early detection, **`0.825` AUROC** on `41` unseen cameras, **`0.827` AUROC** under RGB channel dropout (`+0.142` over CNN, `+0.170` over bare Track 1), **`6,453 FPS`** zero-malloc C99 speed (`165,480 FPS` for 24 B Track 3), and **`50/50` SEU survival**. Full report: [`results/SPRINT7_PYRONEAR_EARLY_SMOKE_REPORT.md`](results/SPRINT7_PYRONEAR_EARLY_SMOKE_REPORT.md) · Türkçe Özet: [`results/SPRINT7_PYRONEAR_EARLY_SMOKE_SUMMARY_TR.md`](results/SPRINT7_PYRONEAR_EARLY_SMOKE_SUMMARY_TR.md).

| Track | Folder | Technology Scope & Explicit Source Attribution |
| :---: | :--- | :--- |
| **Track 1** | [`track1_joint_readable_physics/`](track1_joint_readable_physics/) | **Joint Readable-Physics (`[Readable-Physics / EPC-GF180-V1]`):** Weight-free readable 2D/1D physical operators (`0 B` operator weights + `224-348 B` linear head), exposure/scale-invariant **`Patch P6` RMS**, **`Lag-1` noise/glitch shield**, and resolution/rate-shortcut checks. |
| **Track 2** | [`track2_hybrid_fusion/`](track2_hybrid_fusion/) | **Hybrid Fusion (Joint + NASA Space Apps + WerrSoma):** Track 1 physical operators fused with **`[NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]`** (`24-byte <IffffBBH CRC-16` SEU-checked binary alert packet) and **`[WerrSoma / SomaOrbit]`** (`72-byte` TMR radiation lock + autonomous `50%` channel-dropout healing reflex; public Zenodo v2.0.0 interface only). |
| **Track 3** | [`track3_werr_native/`](track3_werr_native/) | **Pure WERR Native (`100%` Independent, zero Track 1/2 imports):** Pure **`[WerrSoma / SomaOrbit]`** Constant-Storage ($O(1)$ / `24-Byte` core, `72-Byte` TMR) Procedural Neural Synthesis (`Q16.16` integer arithmetic, Complex Quadratic Boundary Dynamics $\partial\mathcal{M}$, $\mathbb{Z}/9\mathbb{Z}$ Modular Residue Ring, GABAergic E/I homeostasis) + **`[NASA Space Apps 2026: OrbitalSAR Reflex]`** `24-byte CRC-16` packet. |

---

## 2. Cross-Benchmark Headline Summary (4/4 Real Aerospace Benchmarks)

| Real Benchmark | Best Mean Stress Metric (R1-R4) | Edge Deep Baseline Mean Stress | Fastest 1-Thread Edge Latency | Hardware SRAM SEU (`BER = 1e-3`) |
| :--- | :---: | :---: | :---: | :---: |
| **Sprint 1: `Sen2Fire` Satellite Wildfire** | **Track 2 Hybrid (`0.725` AUROC)** (`296 B`) | Edge CNN FP32 (`0.705`, `232.8 KB`) | **Track 3 (`79.7 ms`)** (`24 B` core) | Edge CNN `0.000` F1 vs **TMR `576/576`, CRC `192/192`** |
| **Sprint 2A: `UAV-SEAD` (1,255 PX4 Flights)** | **Track 2 Hybrid (`0.640` AUROC)** (`364 B`) | Edge 1D-TCN FP32 (`0.615`, `62.2 KB`) | **Track 3 C99 (`11.2 us / 89.1 kHz`)** (`24 B`) | Edge TCN `70-90%` col. vs **T2 Full TMR `0%` (50/50)** |
| **Sprint 2B: `NanoBench` (107 Crazyflie 2.1)** | **Track 2 Hybrid (`0.958` AUROC)** (`420 B`) | Edge 1D-TCN FP32 (`0.809`, `64.8 KB`) | **Track 3 C99 (`21.1 us / 47.4 kHz`)** (`24 B`) | Edge TCN `70-90%` col. vs **T2 Full TMR `0%` (50/50)** |
| **Sprint 5: `WildfireSpreadTS` (2D+Time 2021)** | **Track 2 Hybrid (`0.426` Full / `0.227` Frontier AP)** (`456 B`) | Edge U-Net FP32 (`0.251 / 0.157`, `247.2 KB`) | **Track 3 (`11.95 ms / 83.7 Hz`)** (`24 B`) | Edge U-Net **`100%` col. (`F1=0.000`)** vs **T2 Full TMR `0%` (50/50)** |
| **Sprint 6: Turkey 2025 Zero-Shot (`NASA FIRMS`)** | **Track 2 Hybrid (`0.957` AUROC / `0.072` AP, `12x` glint)** (`456 B`) | Edge U-Net FP32 (`0.834 / 0.050` clean; `0.690 / 0.006` glint) | **Track 3 (`24 B`, `0.951` AUROC)** | Edge U-Net **`50/50` col. (`F1=0.000`)** vs **T2/T3 TMR `50/50` survival** |
| **Sprint 7: `Pyro-SDIS` Early Smoke Cameras** | **Track 2 Hybrid (`0.845` clean / `0.827` RGB-fault AUROC, `0.0s` lat)** (`456 B`) | Edge Smoke CNN (`0.839` clean / `0.685` RGB / `0.661` haze, `287 KB`) | **Track 3 C99 (`165,480 FPS`)** / **T2 (`6,453 FPS`)** | Edge CNN **`50/50` col. (`F1=0.000`)** vs **T2/T3 TMR `50/50` survival** |

---

## 3. Sprint 1 Sealed Scoreboard (`Sen2Fire`, Blind Held-Out `scene4`, 504 Tiles)

Full report: [`results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md`](results/SPRINT1_SEN2FIRE_3TRACK_REPORT.md) · Plain-language TR: [`results/SPRINT1_PLAIN_LANGUAGE_SUMMARY_TR.md`](results/SPRINT1_PLAIN_LANGUAGE_SUMMARY_TR.md) · JSON: [`results/sen2fire_3track_results.json`](results/sen2fire_3track_results.json) (`SHA-256: adee1ec0...`)

| Model / Track | R0 Clean (`AUROC / AP / F1`) | R1 Exposure `0.2x-5.0x` | R2 Noise + Proton Spikes | R3a `50%` Aux Loss | R3b `50%` Random Loss | R4 `10m -> 20m` | Mean Stress AUROC | Weight SRAM | 1-Thread `p50` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline: Edge CNN FP32** | `0.732 / 0.541 / 0.521` | `0.678 / 0.397 / 0.350` | `0.703 / 0.486 / 0.382` | `0.739 / 0.453 / 0.489` | `0.680 / 0.380 / 0.421` | `0.726 / 0.524 / 0.478` | `0.705` | `238,436 B` | `115.8 ms` |
| **Baseline: Edge CNN INT8** | `0.732 / 0.540 / 0.510` | `0.676 / 0.396 / 0.350` | `0.704 / 0.489 / 0.381` | `0.738 / 0.451 / 0.489` | `0.679 / 0.379 / 0.417` | `0.725 / 0.523 / 0.479` | `0.704` | `59,609 B` | `107.7 ms` |
| **Track 1: Joint Readable-Physics** | **`0.751`** `/ 0.524 / 0.480` | **`0.751`** `/ 0.524 / 0.480` | `0.715 / 0.489 / 0.399` | `0.561 / 0.296 / 0.288` | `0.527 / 0.211 / 0.320` | **`0.760`** `/ 0.535 / 0.466` | `0.663` | `0 B` ops (`224 B`) | `107.9 ms` |
| **Track 2: Hybrid Fusion** | `0.750 / 0.521 / 0.480` | `0.750 / 0.521 / 0.480` | **`0.721`** `/ 0.499 / 0.416` | `0.736 / 0.482 / 0.440` | `0.657 / 0.377 / 0.353` | `0.758 / 0.533 / 0.462` | **`0.725`** | `296 B` (`72 B` TMR) | `134.0 ms` |
| **Track 3: Pure WERR Native** | `0.723 /` **`0.586 / 0.590`** | `0.723 /` **`0.586 / 0.590`** | `0.690 /` **`0.576 / 0.590`** | `0.702 /` **`0.586 / 0.531`** | `0.660 /` **`0.440`** `/ 0.380` | `0.719 /` **`0.580 / 0.600`** | `0.699` | **`24 B`** (`72 B` TMR) | **`79.7 ms`** |

![Sprint 1 Orbital Stress Comparison](results/figures/fig1_sen2fire_3track_orbital_stress.png)

![Sprint 1 Footprint vs Resilience and LEO SEU Audit](results/figures/fig2_sen2fire_footprint_and_seu.png)

---

## 4. Sprint 2 Sealed Scoreboard (`UAV-SEAD` & `NanoBench`, Real UAV Flights)

Full report: [`results/SPRINT2_UAV_3TRACK_REPORT.md`](results/SPRINT2_UAV_3TRACK_REPORT.md) · Plain-language TR: [`results/SPRINT2_PLAIN_LANGUAGE_SUMMARY_TR.md`](results/SPRINT2_PLAIN_LANGUAGE_SUMMARY_TR.md) · JSON: [`results/sprint2_uav_3track_results.json`](results/sprint2_uav_3track_results.json) (`SHA-256: 1c617ed0...`)

### 4A. `UAV-SEAD` (`1,255` Real PX4 Flights, Blind `28` Unseen Dates = `4,835` Windows)

| Model / Track | R0 Clean (`AUROC / AP / F1`) | R1 Scale Drift `0.2x-5.0x` | R2 Rotor Noise + EMI | R3a `50%` Aux Loss | R3b `50%` Random Loss | R4 `2x` Rate Halving | Mean Stress AUROC | Weight SRAM | 1-Thread `p50` (`Hz`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Edge 1D-TCN FP32** | **`0.707 / 0.321 / 0.369`** | `0.540 / 0.136 / 0.197` | `0.623 / 0.200 / 0.241` | `0.585 / 0.206 / 0.228` | `0.594 / 0.221 / 0.258` | **`0.731 / 0.342 / 0.338`** | `0.615` | `63,684 B` | `1,030 us` (`971 Hz`) |
| **Edge 1D-TCN INT8** | `0.706 / 0.321 / 0.366` | `0.540 / 0.135 / 0.197` | `0.623 / 0.198 / 0.240` | `0.585 / 0.206 / 0.226` | `0.593 / 0.220 / 0.257` | `0.731 / 0.342 / 0.337` | `0.614` | `15,921 B` | `1,058 us` (`945 Hz`) |
| **Track 1: Joint 1D Physics** | `0.694 / 0.277 / 0.328` | **`0.691 / 0.269 / 0.319`** | **`0.687`** `/ 0.243 / 0.284` | `0.521 / 0.123 / 0.200` | `0.536 / 0.124 / 0.198` | `0.693 / 0.271 / 0.306` | `0.626` | `0 B` ops (`292 B`) | `1,783 us` (`561 Hz`) |
| **Track 2: Hybrid Fusion** | `0.675 / 0.238 / 0.303` | `0.671 / 0.231 / 0.290` | `0.671 / 0.196 / 0.292` | **`0.595`** `/ 0.151 / 0.223` | `0.583 / 0.137 / 0.222` | `0.682 / 0.254 / 0.294` | **`0.640`** | `364 B` (`72 B` TMR) | `1,932 us` (`518 Hz`) |
| **Track 3: Pure WERR Native** | `0.646 / 0.205 / 0.279` | `0.646 / 0.205 / 0.279` | `0.669 /` **`0.258 / 0.332`** | `0.566 / 0.160 / 0.209` | `0.584 / 0.162 / 0.215` | `0.652 / 0.206 / 0.282` | `0.623` | **`24 B`** (`72 B` TMR) | **`628 us` (`1,593 Hz`)** |

### 4B. `NanoBench` (`107` Real 27g Crazyflie Flights, Blind `21` Unseen Flights = `941` Windows)

| Model / Track | R0 Clean (`AUROC / AP / F1`) | R1 Scale Drift `0.2x-5.0x` | R2 Rotor Noise + EMI | R3a `50%` Aux Loss | R3b `50%` Random Loss | R4 `2x` Rate Halving | Mean Stress AUROC | Weight SRAM | 1-Thread `p50` (`Hz`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Edge 1D-TCN FP32** | `0.956 / 0.872 / 0.841` | `0.761 / 0.413 / 0.234` | `0.706 / 0.425 / 0.151` | `0.795 / 0.560 / 0.211` | `0.828 / 0.573 / 0.227` | `0.956 / 0.872 / 0.841` | `0.809` | `66,372 B` | `1,120 us` (`893 Hz`) |
| **Edge 1D-TCN INT8** | `0.957 / 0.871 / 0.825` | `0.761 / 0.412 / 0.240` | `0.707 / 0.425 / 0.151` | `0.797 / 0.561 / 0.217` | `0.830 / 0.574 / 0.231` | `0.957 / 0.871 / 0.825` | `0.810` | `16,593 B` | `1,086 us` (`921 Hz`) |
| **Track 1: Joint 1D Physics** | `0.968 /` **`0.958 / 0.969`** | `0.967 /` **`0.958 / 0.961`** | `0.902 / 0.516 / 0.150` | `0.712 / 0.288 / 0.168` | `0.670 / 0.225 / 0.148` | `0.967 /` **`0.958 / 0.969`** | `0.844` | `0 B` ops (`348 B`) | `1,753 us` (`570 Hz`) |
| **Track 2: Hybrid Fusion** | **`0.972`** `/ 0.958 / 0.961` | **`0.971`** `/ 0.957 / 0.952` | `0.922 /` **`0.565`** `/ 0.168` | **`0.958 / 0.801 / 0.755`** | **`0.968 / 0.746 / 0.635`** | **`0.971`** `/ 0.958 / 0.968` | **`0.958`** | `420 B` (`72 B` TMR) | `2,018 us` (`496 Hz`) |
| **Track 3: Pure WERR Native** | `0.935 / 0.404 / 0.472` | `0.935 / 0.404 / 0.472` | **`0.946`** `/ 0.474 /` **`0.365`** | `0.582 / 0.076 / 0.176` | `0.545 / 0.073 / 0.167` | `0.935 / 0.412 / 0.473` | `0.789` | **`24 B`** (`72 B` TMR) | **`697 us` (`1,435 Hz`)** |

![Sprint 2 UAV Stress Matrix](results/figures/fig3_sprint2_uav_stress_matrix.png)

![Sprint 2 UAV Footprint and Hardware SEU Audit](results/figures/fig4_sprint2_uav_footprint_and_seu.png)

---

## 5. Sprint 3 Sealed Silicon, Bare-Metal C99 & Statistical Rigor Scoreboard

Full report: [`results/SPRINT3_HARDWARE_SILICON_REPORT.md`](results/SPRINT3_HARDWARE_SILICON_REPORT.md) · Plain-language TR: [`results/SPRINT3_PLAIN_LANGUAGE_SUMMARY_TR.md`](results/SPRINT3_PLAIN_LANGUAGE_SUMMARY_TR.md) · JSON: [`results/sprint3/sprint3_master_results.json`](results/sprint3/sprint3_master_results.json) (`SHA-256: cf3e6271...`)

| Verification Pillar | Key Sealed Measurement (`pcworm-root`) | Source Code |
| :--- | :--- | :--- |
| **Bare-Metal C99 (`gcc 13.3.0`)** | **`3,759 B` `.text`, `0 B` `.data/.bss`** (zero `malloc`); **`max_abs_diff = 0.0`** vs Python (`5,776` windows); **`102.34 kHz` (`9.77 us`)** on `UAV-SEAD` (`105x` faster than TCN), **`43.78 kHz` (`22.84 us`)** on `NanoBench`; raw Q16.16 core **`22.4-23.3 ns/eval`** | [`hardware/c_embedded/`](hardware/c_embedded/) |
| **Verilog-2001 RTL + `iCE40UP5K` FPGA (`iverilog` + `Yosys 0.33`)** | `iverilog` **`PASS`** (`5/5` Lean 4 Q16.16 vectors, `576/576` TMR, `192/192` CRC-16); Full top `werr_space_edge_top`: **`999 / 5,280 SB_LUT4` (`18.92%`)**, **`174` DFF (`3.30%`)**, **`3 / 8 SB_MAC16` DSP (`37.5%`)**, **`0 / 30` BRAM (`0.0%`)**, **`0.54 us` @ `50 MHz`** | [`hardware/rtl/`](hardware/rtl/) |
| **5-Seed TCN + 1,000-Bootstrap 95% CIs** | Track 2 Hybrid beats `EdgeFlightTCN` with **`P = 1.000`** on all 4 severe `NanoBench` stress regimes (`R1 +0.211`, `R2 +0.216`, `R3a +0.162`, `R3b +0.140`) and on `UAV-SEAD` `R1` (`+0.131`, `P=1.000`) & `R2` (`+0.048`, `P=1.000`) | [`benchmarks/sprint3_hardware_and_robustness/`](benchmarks/sprint3_hardware_and_robustness/) |
| **5-Point x 10-Trial MC SRAM SEU Curves (`BER = 1e-6..1e-3`)** | `EdgeFlightTCN` collapses `70-90%` of draws at `BER = 1e-3` (`AUROC 0.488-0.496`, `F1 0.019-0.041`), starting at `10%` collapse by `BER = 1e-5` (~5 flips) on `UAV-SEAD`; **`72 B` TMR retains `99.94%` bit-exact survival at `BER = 1e-3`** (100k forced MC flips: 1b `100.0%`, 2b `99.66%`, 3b `98.89%`) | [`results/sprint3/sprint3_master_results.json`](results/sprint3/sprint3_master_results.json) |

![Sprint 3 C99 Speed and iCE40UP5K Silicon Synthesis](results/figures/fig5_sprint3_silicon_and_c99_hardware.png)

![Sprint 3 Paired Bootstrap CIs and Monte Carlo SEU Curves](results/figures/fig6_sprint3_multiseed_ci_and_seu_curves.png)

---

## 6. Sprint 4 Sealed All-3-Tracks Bare-Metal C99, Full-Weight TMR & Unified Dual-Tier FPGA

Full report: [`results/SPRINT4_ALL3_HARDWARE_SILICON_REPORT.md`](results/SPRINT4_ALL3_HARDWARE_SILICON_REPORT.md) · Plain-language TR: [`results/SPRINT4_PLAIN_LANGUAGE_SUMMARY_TR.md`](results/SPRINT4_PLAIN_LANGUAGE_SUMMARY_TR.md) · Executive Partner Brief (EN/TR): [`docs/SPACE_EDGE_EXECUTIVE_HARDWARE_BRIEF_EN_TR.md`](docs/SPACE_EDGE_EXECUTIVE_HARDWARE_BRIEF_EN_TR.md) · JSON: [`results/sprint4/sprint4_all3_hardware_results.json`](results/sprint4/sprint4_all3_hardware_results.json) (`SHA-256: 83c05f55...`)

| Track / Hardware Target | Zero-Malloc C99 Speed (`UAV-SEAD` / `NanoBench`, Parity) | $5 Lattice `iCE40UP5K` FPGA (`Yosys 0.33`) | Hardware SRAM SEU @ `BER = 1e-3` (Collapse / Exact) |
| :--- | :---: | :---: | :---: |
| **Baseline: `EdgeFlightTCN` (`63.7-66.4 KB`)** | `0.97 / 0.89 kHz` (PyTorch) | Does not fit (`BRAM/DSP`) | **`70-90%` collapse** (`AUROC 0.488-0.496`) |
| **Track 1: Joint 1D Physics (`296-352 B`)** | **`23.03 / 8.15 kHz`** (`<= 8.9e-8`) | **`471 LUT4` (`8.9%`), `1/8` DSP, `0` BRAM** | `4-6%` collapse (bare SRAM, no TMR) |
| **Track 2: Hybrid + Full 3x TMR (`900-1,068 B`)** | **`20.42 / 6.77 kHz`** (`14.4 / 5.9` @ 50% drop, `<= 8.9e-8`) | **`665 LUT4` (`12.6%`), `1/8` DSP, `0` BRAM** | **`0.0%` collapse (`100.0%` exact, 50/50)** |
| **Track 3: Pure WERR Native (`24 B` / `72 B` TMR)** | **`89.12 / 47.41 kHz`** (**`0.0`** diff) | **`999 LUT4` (`18.9%`), `3/8` DSP, `0` BRAM** | **`0.0%` collapse (`100.0%` exact, 50/50)** |
| **Unified Dual-Tier Chip (`Tier A + Tier B`)** | `9,968 B` total ROM (`0 B` `.data/.bss`, `0` malloc) | **`1,436 LUT4` (`27.2%`), `4/8` DSP, `0` BRAM (`72.8%` free)** | **Full TMR + `192/192` CRC-16 (`iverilog PASS`)** |

![Sprint 4 All-3-Tracks C99 Speed and Dual-Tier FPGA Matrix](results/figures/fig7_sprint4_all3_c99_and_dual_tier_fpga.png)

![Sprint 4 Full-Weight TMR vs Bare SRAM SEU Curves Across All Tracks](results/figures/fig8_sprint4_full_tmr_seu_all_tracks.png)

---

## 7. Sprint 5 Sealed Spatiotemporal 2D+Time Wildfire & Atmospheric Spread (`WildfireSpreadTS`, Blind 2021)

Full report: [`results/SPRINT5_WILDFIRESPREADTS_REPORT.md`](results/SPRINT5_WILDFIRESPREADTS_REPORT.md) · Plain-language TR: [`results/SPRINT5_PLAIN_LANGUAGE_SUMMARY_TR.md`](results/SPRINT5_PLAIN_LANGUAGE_SUMMARY_TR.md) · JSON: [`results/sprint5/sprint5_wildfirespreadts_results.json`](results/sprint5/sprint5_wildfirespreadts_results.json) (`SHA-256: c2118be4...`)

| Model / Track | R0 Clean 2021 (`Full AP / Frontier AP`) | R1 Scale Drift (`0.2x-5.0x`) | R2 Noise + VIIRS Glitches | R3a `50%` Met Outage | R3b `50%` Random Loss | R4 `2x` Coarse (`375m->750m`) | Mean Stress (`Full / Frontier AP`) | Weight SRAM | 1-Thread `p50` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Persistence Ring (`0 B`)** | `0.395 / 0.222` | `0.395 / 0.222` | `0.373 / 0.219` | `0.395 / 0.222` | `0.395 / 0.222` | `0.392 / 0.219` | `0.390 / 0.221` | `0 B` | N/A |
| **Edge U-Net FP32 (`62K`)** | `0.429 / 0.202` | `0.040 / 0.089` | `0.230 / 0.160` | `0.417 / 0.207` | `0.392 / 0.181` | `0.178 / 0.147` | `0.251 / 0.157` | `247,172 B` | `51.90 ms` |
| **Track 1: Joint 2D+T Physics** | `0.439 / 0.229` | `0.439 / 0.229` | `0.382 / 0.202` | `0.436 / 0.219` | `0.361 / 0.179` | `0.437 / 0.232` | `0.411 / 0.212` | `0 B` ops (`148 B`) | `21.31 ms` |
| **Track 2: Hybrid + Full TMR** | **`0.440 / 0.233`** | **`0.440 / 0.233`** | `0.373 / 0.200` | **`0.439 / 0.232`** | **`0.439 / 0.235`** | **`0.439 / 0.237`** | **`0.426 / 0.227`** | `456 B` (3x TMR) | `28.41 ms` |
| **Track 3: Pure WERR Native** | `0.417 / 0.224` | `0.417 / 0.224` | **`0.403 / 0.219`** | `0.422 / 0.221` | `0.399 / 0.211` | `0.411 / 0.221` | `0.410 / 0.219` (`AUROC 0.970`) | **`24 B`** (`72 B` TMR) | **`11.95 ms`** |

![Sprint 5 WildfireSpreadTS Full-Scene and Anti-Tautology Frontier Stress Matrix](results/figures/fig9_sprint5_wsts_spatiotemporal_stress.png)

![Sprint 5 Top Readable Physical Spread Drivers and Monte Carlo SRAM SEU Curves](results/figures/fig10_sprint5_wsts_interpretability_and_seu.png)

---

## 8. Interactive Space-Edge Mission Cockpit, Master Documents & Unit Tests

- **Live Web Cockpit (GitHub Pages):** https://pcworm.github.io/space-edge-physics-lab/ · Offline local entrypoint: [`demo/index.html`](demo/index.html) · Live Desktop/Tablet/Mobile QA Report: [`results/COCKPIT_UX_VERIFICATION_REPORT.md`](results/COCKPIT_UX_VERIFICATION_REPORT.md). Built on **100% real sealed Sprint 5 blind 2021 `WildfireSpreadTS` heatmaps**, real IEEE-754 SRAM SEU bit-flipped `EdgeFireSpreadUNet` outputs, X-Ray physical lenses (`shape2_bowl`, `shape2_shear`, `lag1_grad_consensus`, `along2_fnn_neg`), interactive `24-byte CRC-16` single-bit SEU verifier, real 27g Crazyflie `NanoBench` flight playback, and an interactive `$5` Lattice `iCE40UP5K` die floorplan (`1,436 LUT4`, `0` BRAM) + `89.1 kHz` C99 meter (`EN / TR` bilingual + `60s Guided Demo`).
- **[`docs/COCKPIT_USER_GUIDE_TR_EN.md`](docs/COCKPIT_USER_GUIDE_TR_EN.md):** Bilingual user manual, keyboard shortcuts, mobile ergonomics guide, and 60-second live partner pitch choreography (`ISERA`, `Plan-S`, `OroraTech`).
- **[`docs/SPACE_EDGE_EXECUTIVE_HARDWARE_BRIEF_EN_TR.md`](docs/SPACE_EDGE_EXECUTIVE_HARDWARE_BRIEF_EN_TR.md)**: NDA-safe 2-page bilingual executive brief for `ISERA (TURQ NPU)`, `Plan-S`, and aerospace hardware partners.
- **[`docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md`](docs/STEP2_STRATEGIC_ANALYSIS_AND_ROADMAP_TR.md)**: Strategic analysis of OroraTech, ISERA (`TURQ NPU`), Dr. M. Umut Demirezen, Dr. Umut A. Yildiz (`Plan-S`), `UAV-SEAD`, `NanoBench`, `LifeLens`, and `GEMOT`.
- **[`docs/IP_AND_TRACK_BOUNDARIES.md`](docs/IP_AND_TRACK_BOUNDARIES.md)**: Explicit three-track attribution, `WERR-STD-2026-REV4.1` terminology rules, and `TR 2026/016633` patent guardrails (public Zenodo v2.0.0 interface only).
- **Unit & Invariance Tests:** Run `python tests/test_three_tracks_unit.py` (Sprint 1), `python tests/test_sprint2_uav_unit.py` (Sprint 2), `python tests/test_sprint3_unit.py` (Sprint 3), `python tests/test_sprint4_unit.py` (Sprint 4), and `python tests/test_sprint5_unit.py` (Sprint 5).
