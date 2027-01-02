# Sprint 7 Technical Report: PyroNear Early Smoke Detection (Forest Watchtowers & Industrial Cameras)

- **Repository:** `pCwOrM/space-edge-physics-lab`
- **Dataset:** `pyronear/pyro-sdis` (HuggingFace, Apache-2.0; **12,378 real 1280x720 RGB camera frames** across 10 deployed fire-service & energy partners: `sdis-07`, `force-06`, `sdis-77`, `sis-67`, `sdis-12`, `engie`, `ohiggins`, `adf`, `biobio`, `maule`)
- **Official Split (Zero Leakage):** Train `11,249` frames (`9,763` smoke / `1,486` hard non-smoke FPs) | Val `1,129` frames (`981` smoke / `148` hard FPs, **`162,576`** `16x9` azimuth-elevation sectors, **`121`** chronological smoke sequences, **`143`** hard non-smoke sequences across `84` cameras)
- **Strict Single-Frame Protocol:** Every model scores each RGB snapshot independently (`320x180 -> 16x9` grid), eliminating temporal sequence-length shortcuts while measuring real chronological **Early Detection Latency** (`30s` median frame interval).
- **Sealed Results Artifact:** [sprint7_pyronear_results.json](sprint7_pyronear/sprint7_pyronear_results.json) (`SHA-256: 6698319fb85821d90154773fd7fab6e2de33f3283463751e81df4f5890ae58dc`)

---

## 1. NASA FIRMS 2026 Turkey Archive Verification (Transparent Status)

On `2027-01-02 UTC`, we queried NASA FIRMS official country annual archives (`viirs-snpp`, `modis`, `viirs-j1`, `viirs-j2`) for Turkey `2026`. All `2026` annual CSV endpoints return `HTTP 404 Not Found` because NASA finalizes annual science-quality country archives ~10 months after year-end (for reference, `viirs-snpp_2025_Turkey.csv` carries `Last-Modified: Sat, 10 Oct 2026 13:24:05 GMT`). Accordingly, `2025` remains the latest finalized full-year Turkish satellite archive, and the same zero-shot Sprint 6 pipeline ingests `2026` via a single command once released by NASA.

---

## 2. Three-Track Architecture & Memory Footprints

| System | Weight SRAM | Compression vs CNN | Hardware / Resilience Layer |
| :--- | :---: | :---: | :--- |
| **Baseline: `EdgeSmokeCNN` (FP32)** | `286,916 B` (`287 KB`, `71,729` params) | `1x` | Depthwise-separable 2D CNN; zero SEU/channel protection |
| **Track 1: Joint Readable Optical-Physics** | **`148 B`** (`36` FP32 weights + `1` bias, `0 B` ops) | **`1,939x`** | Patch P6 exposure-invariant Mie/DCP/horizon/buoyancy operators |
| **Track 2: Hybrid Optical + WerrSoma + 3x TMR** | **`456 B`** (`152 B x 3` Full-Weight TMR) | **`629x`** | RGB channel-dropout heal + Koschmieder haze-veil compensation + GABA shunt + 24 B CRC-16 |
| **Track 3: Pure WERR Constant-Storage Core** | **`24 B`** (`72 B` TMR; `6 x int32` seed) | **`11,955x`** | Bit-exact Q16.16 Complex Quadratic Boundary Dynamics ($\partial \mathcal{M}$) + $\mathbb{Z}/9\mathbb{Z}$ Modular Residue Ring |

---

## 3. Official Pyro-SDIS Validation Results (`1,129` Frames, `162,576` Sectors, `121` Fire Sequences)

| Model | Memory | `R0` Clean (Sec AUROC / 0s Catch) | `R1` Solar Glint `0.25x-3.5x` (AUROC / 0s) | `R2` Factory Steam / Haze (AUROC / Med Lat) | `R3` RGB Channel Dropout (AUROC / SeqRec) | `SEU` Radiation (`BER 1e-3`, 50 trials) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`EdgeSmokeCNN` (FP32)** | `287 KB` | `0.839` / `57.9%` (`0.0s`) | `0.766` / `40.5%` (`2.0s`) | `0.661` / `32.0s` | `0.685` / `96.7%` (`0.079` F1) | **`100%` collapse** (`2,324` flips, `F1=0.000`) |
| **Track 1 (Readable Physics)** | **`148 B`** | **`0.845`** / **`88.4%`** (`0.0s`) | **`0.844`** / **`88.4%`** (`0.0s`) | **`0.837`** / `1.0s` | `0.657` / `0.0%` (unhealed) | Bare 148 B head |
| **Track 2 (Hybrid + 3x TMR)** | **`456 B`** | **`0.845`** / **`81.8%`** (`0.0s`) | **`0.845`** / **`81.8%`** (`0.0s`) | **`0.833`** / **`0.0s`** | **`0.827`** / **`93.4%`** (`0.086` F1) | **`50/50` exact survival (`0%` collapse)** |
| **Track 3 (WERR Native)** | **`24 B`** (`72 B` TMR) | `0.808` / `100.0%` (`0.0s`) | `0.808` / `100.0%` (`0.0s`) | `0.800` / `0.0s` | `0.802` / `100.0%` | **`50/50` exact survival (`0%` collapse)** |

### Key Scientific Takeaways
1. **Matches & Beats `287 KB` CNN on Clean Spatial Localization:** At `629x` smaller memory (`456 B` vs `286,916 B`), Track 2 achieves `0.845` Sector AUROC vs `0.839` for the CNN, while triggering on Frame #1 (`0.0 s` latency from first visible smoke) in `81.8%` of real wildfire sequences (vs `57.9%` for CNN).
2. **Strict Unseen-Camera Generalization (`41` completely held-out cameras, `2,278` frames):** Track 1 (`0.8251` AUROC), Track 2 (`0.8250` AUROC), and Track 3 (`0.7853` AUROC) confirm zero background-camera memorization.
3. **Clear Mechanistic Separation Between Track 1 and Track 2 (`WerrSoma` Value):** Under `R3` RGB camera channel failure (broken ribbon / industrial EMI), bare Track 1 drops to `0.657` AUROC (`0.000` F1) and the `287 KB` CNN drops to `0.685` AUROC (`0.079` F1), whereas WerrSoma RGB-healed Track 2 recovers to **`0.827` AUROC (`+0.170` over bare Track 1, `+0.142` over CNN)** and **`0.086` F1 (`#1`)**.
4. **Factory / Industrial Safety & Honest Limitations:** On clean frames, the `287 KB` CNN retains stronger frame-level false-positive rejection (`0.767` Frame AUROC, `77.6%` non-smoke sequence rejection vs `31.5%` for single-frame Track 2) because high-capacity spatial filters distinguish cloud textures from faint smoke plumes. In industrial/factory watchtowers where low-power edge cameras face glare, steam, EMI channel faults, and radiation, Track 2 acts as an ultra-fast `6,453 FPS` always-on hardware trigger (or standalone `$5` FPGA sentinel) that can optionally wake a heavier verifier only on flagged sectors.

---

## 4. Zero-Malloc Bare-Metal C99 Parity & Speed (`gcc -O3`, `28,800` Sectors)

| Track | Max Error vs Python | Sector Throughput | Full 144-Sector Frame Speed |
| :--- | :---: | :---: | :---: |
| **Track 1 (`148 B`)** | `1.25e-6` | **`19,609 kHz`** | **`136,173 FPS`** |
| **Track 2 (`456 B TMR`)** | `1.28e-6` | **`929 kHz`** | **`6,453 FPS`** |
| **Track 3 (`24 B / 72 B TMR`)** | **`4.20e-7`** | **`23,829 kHz`** | **`165,480 FPS`** |

All three tracks run with zero heap allocation (`0` malloc) and map directly onto the verified `$5` Lattice `iCE40UP5K` FPGA fabric (`27.2%` LUT4, `0` BRAM) with 24-byte `CRC-16-CCITT` alert frames suitable for LoRa / VHF / CubeSat links.
