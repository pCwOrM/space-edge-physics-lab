# Sprint 6: Cross-Continent Zero-Shot Turkey Summer 2025 Wildfires (NASA FIRMS + ERA5 + SRTM)

**Sealed Results JSON:** [turkey_firms_2025_results.json](sprint6_turkey_firms/turkey_firms_2025_results.json)  
**SHA-256:** `4ba7152218edd80f104e7b7c1a8d92e544b9b1e633f9ac5fc1221a46ae6cb80c`  
**Live Executive & Rector Presentation Cockpit:** `https://pcworm.github.io/space-edge-physics-lab/executive.html`  
**Turkish Summary:** [Türkçe Özet (SPRINT6_TURKEY_FIRMS_2025_SUMMARY_TR.md)](SPRINT6_TURKEY_FIRMS_2025_SUMMARY_TR.md)  
**Reproduction Script:** [benchmarks/turkey_firms/run_turkey_firms_2025_benchmark.py](../benchmarks/turkey_firms/run_turkey_firms_2025_benchmark.py)

---

## 1. Zero-Shot Cross-Continent Protocol & Real Data Provenance

All four contenders from Sprint 5 (`247 KB` `EdgeFireSpreadUNet`, `148 B` Track 1 Readable-Physics, `456 B` Track 2 Hybrid Fusion + GABA + 3x TMR + 24 B CRC-16, and `24 B` Track 3 WERR Q16.16 Native) were trained **strictly on US 2018-2020 `WildfireSpreadTS` fires** (`0` Turkish training pixels) and evaluated **zero-shot** on **7 major Summer 2025 Turkish forest wildfires** assembled from three real public data sources:

- **Active Fire (`375 m` VIIRS):** Official NASA FIRMS VIIRS-SNPP 2025 Turkey Country Archive (`viirs-snpp_2025_Turkey.csv`, `39,421` detections).
- **Meteorology:** Open-Meteo ERA5 Reanalysis historical daily weather (`Tmax`, `Tmin`, `10m` max wind speed, dominant wind direction, minimum relative humidity, specific humidity via Clausius-Clapeyron, precipitation).
- **Topography:** Open-Meteo SRTM/Copernicus 90m Digital Elevation Model (`10x10` queried per `48 km x 48 km` fire box, bicubic-gridded to `128x128` at `375 m/px` to compute real terrain slope and uphill aspect).

Across the 7 megafires (`Izmir Cesme/Seferihisar`, `Canakkale/Tekirdag Gelibolu/Sarkoy`, `Sakarya/Bilecik Tarakli/Geyve`, `Bilecik Osmaneli Wave 2`, `Karabuk Safranbolu/Ovacik`, `Bursa Orhaneli/Harmancik`, and `Izmir Odemis/Beydag`), we evaluated `11` consecutive multi-day transitions (`180,224` total `375 m` pixels, `1,122` active pixels at day `t`, `508` at day `t+1`, and `404` newly burned expansion pixels; rare-event base rate `0.28%`).

---

## 2. Sealed Zero-Shot Scoreboard (Turkey Summer 2025)

| Model / Track | Weight SRAM | R0 Clean (`AUROC / AP / F1`) | R1 Solar Glint `0.2x-5.0x` (`AUROC / AP`) | R2 Smoke + Glitches (`AUROC / AP`) | R3a `50%` Weather Outage (`AUROC / AP`) | Hardware SRAM SEU (`BER = 1e-3`, 50 trials) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Baseline: Edge U-Net FP32** | `247,172 B` | `0.834 / 0.050 / 0.000` | `0.690 / 0.006` (`-88%` AP) | `0.849 / 0.048` | `0.853 / 0.077` | **`50/50` collapse** (`AP 0.0024, F1 0.000`) |
| **Track 1: Joint Readable-Physics** | `148 B` (`0 B` ops) | `0.957 / 0.070 / 0.146` | `0.957 / 0.070` (`11.7x` U-Net) | `0.956 / 0.069` | **`0.960 / 0.083`** (`#1`) | Weight-free ops, bare `148 B` head |
| **Track 2: Hybrid Fusion (3x TMR)** | **`456 B`** | **`0.957 / 0.072 / 0.150`** (`#1`) | **`0.957 / 0.072`** (**`12.0x`** U-Net) | **`0.956 / 0.071`** (`#1`) | `0.957 / 0.072` | **`50/50` exact survival** (`0%` collapse) |
| **Track 3: Pure WERR Native** | **`24 B`** (`72 B` TMR) | `0.951 / 0.059 / 0.127` | `0.951 / 0.059` (`9.8x` U-Net) | `0.951 / 0.057` | `0.951 / 0.058` | **`50/50` exact survival** (`0%` collapse) |

### Key Findings
1. **Cross-Continent Generalization Without Retraining:** The `247 KB` US-trained U-Net fails threshold calibration (`F1 = 0.000`, `AUROC = 0.834`) when transferred zero-shot to Mediterranean/Turkish VIIRS fire geometry, whereas all three byte-scale physics/WERR tracks generalize cleanly (`0.951-0.957 AUROC`, `+18%` to `+44%` higher AP, and `0.804` anti-tautology newly-burned frontier AUROC for Track 2 vs `0.686` for U-Net).
2. **12x Resilience Under Solar Glint & Calibration Drift:** Under `0.2x-5.0x` gain drift, U-Net collapses `-88%` in AP (`0.050 -> 0.006`), while `Patch P6` keeps Track 2 (`0.072` AP, `0.957` AUROC) and Track 1 (`0.070` AP) invariant.
3. **Radiation & Autonomous Aircraft Readiness:** At `BER = 1e-3`, `1,957` bit-flips destroy the `247 KB` U-Net in `50/50` Monte Carlo trials, while Full-Weight 3x TMR preserves Track 2 (`456 B`) and Track 3 (`72 B`) in `50/50` trials with verified `24-byte CRC-16` alert packets.
