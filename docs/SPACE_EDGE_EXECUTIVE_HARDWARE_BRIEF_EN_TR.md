# Executive Hardware & Aerospace Brief: Dual-Tier Radiation-Hard Space-Edge Physics & Neuromorphic Reflex Architecture (EN / TR)

**Prepared for Technical Collaboration & Hardware Integration Discussions:**  
`ISERA (TURQ NPU)` · `Plan-S / CubeSat Ecosystem` · `Neuromorphic Edge & Space Avionics Reviewers`  
**Research Team:** Kamer Ali Yuksel (`AGINora`), Volkan Dagli (`Anadolu University`, `ITouch Systems, Cukurova University Technopark`), Daghan Dagli (`Toros University`)  
**Repository:** `https://github.com/pCwOrM/space-edge-physics-lab`  
**IP & NDA Boundary:** Strictly restricted to open aerospace datasets (`CC BY 4.0` / `BSD-3-Clause`), joint readable-physics operators (`[Readable-Physics / EPC-GF180-V1]`), `[NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]` 24-byte CRC-16 framing, and the publicly released Zenodo v2.0.0 algorithmic interface (`DOI: 10.5281/zenodo.25570131`) of `[WerrSoma / SomaOrbit]`. Confidential patent fabrication claims (`TR 2026/016633`) are excluded and reserved strictly for NDA-covered hardware transfer.

---

## 1. Executive Summary (English)

Modern orbital wildfire satellites (e.g., 6U/8U LEO CubeSats running edge CNNs on `10-20 W` Jetson-class modules) and autonomous UAV flight controllers face three simultaneous hardware bottlenecks:
1. **Radiometric / Sensor Calibration Drift (`0.2x-5.0x`):** Sun glint, thermal drift, or uncalibrated sensor gain collapses standard deep CNNs and 1D-TCNs toward random chance.
2. **Partial Sensor Bus Failure (`50%` Channel / Band Dropout) & Rotor EMI:** Missing spectral bands or dead IMU/actuator channels corrupt standard convolutional filters.
3. **Radiation-Induced SRAM Single-Event Upsets (SEU):** Megabyte- or tens-of-kilobyte FP32 weight memories suffer catastrophic collapse (`70-90%` failure rate at `BER = 1e-3`) under LEO proton/heavy-ion bit flips.

Across **five verified engineering sprints** spanning **four real aerospace benchmarks** (`2,466` Sentinel-2/5P wildfire tiles in `Sen2Fire`, `1,255` real PX4 flights in `UAV-SEAD`, `107` real 27-gram Crazyflie 2.1 flights in `NanoBench`, and `333` multi-day 23-channel `WildfireSpreadTS` 2D+Time wildfire & atmospheric cubes across 2018-2021), we benchmarked a **three-track architecture** from Python all the way to **zero-malloc bare-metal C99** and **real Yosys 0.33 silicon synthesis on a $5 Lattice `iCE40UP5K` FPGA**.

### Verified End-to-End Hardware & Aerospace Scorecard

| Metric / Capability | Edge Deep Baseline (`CNN` / `1D-TCN`) | **Track 1: Joint Readable Physics** (`[Readable-Physics]`) | **Track 2: Hybrid Fusion + Full TMR** (`Track 1 + WerrSoma + CRC-16`) | **Track 3: Pure WERR Native** (`24 B` Core / `72 B` TMR) | **Unified Dual-Tier Chip** (`Tier A Track 3 + Tier B Track 2`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Sprint 1: `Sen2Fire` Stress AUROC (`R1-R4`)** | `0.705` (`238.4 KB`) | `0.663` (`224 B`) | **`0.725`** (`296 B`) | `0.699` (`24 B`, `#1` AP `6/6`) | Tier B `0.725` + Tier A reflex |
| **Sprint 2A: `UAV-SEAD` Stress AUROC (`R1-R4`)** | `0.615` (`63.7 KB`) | `0.626` (`292 B`) | **`0.640`** (`364 B`, `R1 P=1.00`) | `0.623` (`24 B`, `#1` EMI F1) | Tier B `0.640` + Tier A reflex |
| **Sprint 2B: `NanoBench` Stress AUROC (`R1-R4`)** | `0.809` (`66.4 KB`) | `0.844` (`348 B`) | **`0.958`** (`420 B`, **4/4 `P=1.00`**) | `0.789` (`24 B`, `#1` EMI `0.946`) | Tier B `0.958` + Tier A reflex |
| **Sprint 5: `WildfireSpreadTS` 2D+Time Stress (`Full / Frontier AP`)** | `0.251 / 0.157` (`247.2 KB` U-Net, `100%` SEU col.) | `0.411 / 0.212` (`148 B`, `shape`/`along`/`Lag-1`) | **`0.426 / 0.227`** (`456 B` Full TMR, **`0%` SEU col.**) | `0.410 / 0.219` (`24 B`, `#1` R2 glitch & `0.970` AUROC) | Tier B `0.426` + Tier A `11.95 ms` reflex |
| **Bare-Metal C99 (`gcc -Os`, 0 B `.data/.bss`)** | PyTorch runtime (`MBs`) | `6,209 B` `.text` (T1+T2) | `6,209 B` `.text` (0 `malloc`) | **`3,759 B` `.text`** (0 `malloc`) | `9,968 B` total flash (`< 10 KB`) |
| **C99 Single-Core Speed (`UAV-SEAD` / `NanoBench`)** | `0.97 / 0.89 kHz` (PyTorch) | `23.03 / 8.15 kHz` | `20.42 / 6.77 kHz` (`14.4 / 5.9` @ 50% drop) | **`89.12 / 47.41 kHz`** (`23 ns` Q16) | `20-89 kHz` dual-rate MCU |
| **C99 vs Python Numerical Parity (`5,776` windows)** | N/A | `<= 8.9e-8` (1 ULP) | `<= 8.9e-8` (incl. 50% drop) | **`0.0`** (exact bit-for-bit) | Verified bit-exact / 1-ULP |
| **$5 Lattice `iCE40UP5K` FPGA (`Yosys 0.33`)** | Does not fit (`BRAM/DSP`) | `471 LUT4` (`8.9%`), `1/8` DSP, `0` BRAM | `665 LUT4` (`12.6%`), `1/8` DSP, `0` BRAM | `999 LUT4` (`18.9%`), `3/8` DSP, `0` BRAM | **`1,436 LUT4` (`27.2%`), `4/8` DSP, `0` BRAM** |
| **Hardware SRAM SEU @ `BER = 1e-3` (Collapse Rate)** | **`70-90%` collapse** (`F1 0.02-0.04`) | `4-6%` collapse (bare SRAM) | **`0.0%` collapse (`100%` exact TMR, `900-1,068 B`)** | **`99.94%` exact (`72 B` TMR)** | **Zero collapse (`100%` TMR + `192/192` CRC)** |

![All-3-Tracks Zero-Malloc C99 Speed and Unified Dual-Tier iCE40UP5K FPGA Matrix](../results/figures/fig7_sprint4_all3_c99_and_dual_tier_fpga.png)

![Full-Weight 3x TMR vs Bare SRAM and Edge 1D-TCN Radiation SEU Curves](../results/figures/fig8_sprint4_full_tmr_seu_all_tracks.png)

![Sprint 5 WildfireSpreadTS 2D+Time Full-Scene and Anti-Tautology Frontier Stress Matrix](../results/figures/fig9_sprint5_wsts_spatiotemporal_stress.png)

### Proposed Integration Paths (NDA-Ready)
1. **CubeSat / Satellite Wildfire Payload (`Plan-S` / `OroraTech`-Class LEO Missions):** Deploy the **Unified Dual-Tier RTL (`1,436 SB_LUT4`, `0` BRAM)** on a milliwatt-class companion FPGA (`iCE40UP5K` or `180 nm GF180MCU` ASIC) in front of the primary thermal/SWIR sensor to reject sun-glint and radiation glitches (`Lag-1` + `Patch P6`) and emit `24-byte <IffffBBH CRC-16` downlink alert frames (`> 3,000x` bandwidth compression vs raw imagery).
2. **Edge NPU & UAV Flight Controller Integration (`ISERA TURQ NPU` / `STM32F4` / PX4):** Compile the zero-malloc `< 10 KB` C99 engine (`werr_track12_c99.c` + `werr_space_edge_core.c`) directly onto the host MCU or companion NPU for `6.8-89 kHz` real-time flight anomaly guarding with full-weight 3x TMR SRAM immunity and `50%` sensor-channel dropout healing.

---

## 2. Yönetici Özeti (Türkçe)

Alçak yörüngedeki orman yangını uyduları (`10-20 W` Jetson sınıfı modüller) ve otonom İHA uçuş bilgisayarları sahada üç temel donanım darboğazıyla karşılaşır: **sensör kalibrasyon/parlaklık kayması (`0.2x-5.0x`)**, **sensör kanallarının yarısının aniden kopması (`%50` kayıp) + motor EMI paraziti** ve **radyasyon kaynaklı SRAM bit hataları (SEU)**.

Beş mühendislik sprinti boyunca **dört gerçek havacılık-uzay verisi** (`Sen2Fire` 2.466 uydu karosu, `UAV-SEAD` 1.255 gerçek PX4 uçuşu, `NanoBench` 107 gerçek 27 gramlık Crazyflie uçuşu ve `WildfireSpreadTS` 2018-2021 23 kanallı çok-günlü 2B+Zaman orman yangını yayılım küpleri) üzerinde üç kulvarlı mimarimizi Python'dan çıkarıp **sıfır-`malloc` bare-metal C99** ve **gerçek 5 dolarlık `Lattice iCE40UP5K` FPGA silisyum sentezine** kadar uçtan uca doğruladık:

1. **Tek 5 Dolarlık FPGA'da Çift Katmanlı Uzay-Kenar Çipi (`werr_dual_tier_avionics_top`):**
   - Gerçek `Yosys 0.33` sentezinde **Katman A (Kulvar 3: `24 B` / `72 B` TMR Q16.16 refleks)** ile **Katman B (Kulvar 1+2: `Lag-1` EMI filtresi + bölmesiz `Patch P6` ölçekleyici + `%50` kanal-onarım + akan 3x ağırlık TMR + `24 B` CRC-16)** birlikte tek bir 5 dolarlık `iCE40UP5K` çipinin yalnızca **`%27,20` mantık hücresini (`1.436 / 5.280 SB_LUT4`)**, **`4 / 8` DSP çarpıcısını (%50)** ve **`0 / 30` Blok RAM'ini (%0)** kullanıyor. Çipin **%72,8'i ve tüm dahili belleği boş kalıyor**.
2. **Sıfır-`malloc` Bare-Metal C99 (`< 10 KB` Flash, `0 B` Statik RAM):**
   - 5.776 gerçek İHA test penceresinde (temiz + `%50` sensör kaybı dahil) Python ile **`<= 8,9e-8` (1 ULP / `0.0`)** sayısal eşitlik doğrulandı.
   - Tek çekirdekte Kulvar 1 **`23,03 kHz`**, tam-TMR Kulvar 2 **`20,42 kHz`** (`%50` onarımda `14,39 kHz`), Kulvar 3 **`89,12 kHz`** (`UAV-SEAD`) hıza ulaşarak PyTorch 1B-TCN'den (`0,97 kHz`) **21 ile 92 kat hızlı** çalıştı.
3. **Radyasyon (SRAM SEU) Kanıtı (`BER = 1e-3`):**
   - `64-66 KB` klasik 1B-TCN denemelerin **`%70-90`'ında** tamamen çökerken (`AUROC ~ 0,49`, `F1 = 0,02-0,04`) ve korumasız Kulvar 1 ağırlıkları (`296-352 B`) **`%4-6`** oranında çöküş yaşarken; **Tam-Ağırlık 3x TMR Korumalı Kulvar 2 (`900-1.068 B`, TCN'den 60-71 kat küçük)** 50 Monte Carlo deneyinin **50'sinde de (`%100,0`) tek bit kayıpsız** ayakta kaldı (`%0,0` çöküş, `NanoBench AUROC = 0,972`, `F1 = 0,961`).

### Somut İş Birliği Önerileri (NDA Çerçevesinde)
* **Plan-S / Uydu Orman Yangını Hattı:** 3U/6U CubeSat görevlerinde miliwatt sınıfı yardımcı FPGA üzerinde `24-bayt CRC-16` yangın refleks ve güneş parlaması eleme katmanı (`TRL-4 -> TRL-7`).
* **ISERA (`TURQ NPU`) / Dr. M. Umut Demirezen / İHA Uçuş Kontrolcüleri:** `< 10 KB` sıfır-`malloc` C99 + `471-1.436 LUT4` RTL ön-işleme ve radyasyon-bağışık güvenlik refleksi ortak entegrasyonu (`TÜBİTAK 1507 / ESA BIC / NATO DIANA`).
