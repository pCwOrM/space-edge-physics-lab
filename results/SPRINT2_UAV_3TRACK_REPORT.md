# Sprint 2 Report: Three-Track UAV State-Estimation & Nano-Quadrotor Edge Reflex (`UAV-SEAD` + `NanoBench`)

**Repository:** `space-edge-physics-lab`  
**Datasets:**
- **Sprint 2A:** Official `UAV-SEAD` (Kabaoglu et al., *arXiv:2602.13900*, CC BY 4.0): `1,255` categorized real PX4 UAV flights across `140` distinct flight dates (`2018-2023`), `20` 100%-coverage continuous physical channels (`W = 32`).
- **Sprint 2B:** Official `NanoBench` (Ullah & Baca, *arXiv:2603.09908*, BSD-3-Clause): `107` real 27-gram Crazyflie 2.1 nano-quadrotor flights (`435,394` synchronized 100 Hz rows), `27` onboard sensor channels ONLY (`W = 64`), detecting real mm-accurate Vicon-verified onboard EKF divergence (`> 0.20 m`).

**Sealed Ledger:** [`sprint2_uav_3track_results.json`](sprint2_uav_3track_results.json)  
**SHA-256 Receipt:** `1c617ed09e43f87457c6e26e94b1264123cb512dab3e48df93ddad0df67a2a79`  
**Target Hardware Context:** `ISERA TURQ NPU`, `STM32F4 / Cortex-M` UAV flight controllers, `iCE40UP5K` FPGA, and `WerrSoma` Phase 1 (`SomaReflex`).

---

## 1. Zero-Leakage Protocol & Three-Track Architecture

- **`UAV-SEAD` Date-Grouped Stratified Split (Zero Same-Day Leakage):**
  - `train`: `84` dates / `825` flights / `17,409` windows (`1,874` real anomaly windows)
  - `val`: `28` dates / `215` flights / `4,736` windows (`559` anomaly windows)
  - Blind `test`: `28` unseen dates / `215` flights / `4,835` windows (`530` anomaly windows across `External Position`, `Altitude`, `Mechanical`, and `Global Position` faults)
- **`NanoBench` Flight-Grouped Stratified Split (Zero Trajectory Leakage, Zero Vicon Inputs):**
  - `train`: `65` flights / `2,849` windows (`286` EKF-divergent)
  - `val`: `21` flights / `924` windows (`84` EKF-divergent)
  - Blind `test`: `21` unseen flights / `941` windows (`65` real Vicon-verified EKF-divergent windows `> 0.20 m`)

### Contenders & Explicit Source Attribution

1. **Baseline: Compact Edge 1D-TCN (`EdgeFlightTCN`, FP32 & INT8-sim)** (`benchmarks/uav_sead/baseline_edge_tcn.py`): 3-stage dilated depthwise-separable 1D Temporal Convolutional Network (`15,921` params / `62.2 KB` FP32 on `UAV-SEAD`; `16,593` params / `64.8 KB` FP32 on `NanoBench`).
2. **Track 1: Joint 1D Readable Flight Physics** (`track1_joint_readable_physics/readable_uav_operators.py`, origin: `[Readable-Physics / EPC-GF180-V1]`): `0 B` operator weights + `292 B` (`UAV-SEAD`) / `348 B` (`NanoBench`) linear head, `Patch P6` cross-channel relative log-RMS, `Lag-1` temporal consensus EMI shield, and rigid-body kinematic/control consistency.
3. **Track 2: Hybrid Fusion** (`track2_hybrid_fusion/hybrid_uav_core.py`, origin: Track 1 + `[WerrSoma / SomaOrbit]` public Zenodo v2.0.0 interface `DOI: 10.5281/zenodo.25570131` + `[NASA Space Apps 2026: OrbitalSAR Reflex]` `24-byte CRC-16`): Adds autonomous intra-group `50%` sensor-channel dropout healing, GABAergic soft-shunt clamping, val-calibrated `72-byte` TMR lock (`364 B` / `420 B` total), and `24-byte CRC-16` telemetry framing.
4. **Track 3: Pure WERR Native** (`track3_werr_native/uav_werr_native.py`, origin: `100%` independent `[WerrSoma / SomaOrbit]` Zenodo v2.0.0 core + `[NASA Space Apps 2026: OrbitalSAR Reflex]` `24-byte CRC-16`; zero Track 1/2 imports verified via AST): `24-byte` Constant-Storage ($O(1)$) Q16.16 Complex Quadratic Boundary Dynamics ($\partial\mathcal{M}$) + $\mathbb{Z}/9\mathbb{Z}$ modular gating + biophysical E/I GABAergic homeostasis + 3-tap refractory spike filter (`72 B` TMR).

---

## 2. Benchmark 2A Results: `UAV-SEAD` (`1,255` Real PX4 Flights, Blind `28` Unseen Dates)

| Model / Track | R0 Clean (`AUROC / AP / F1`) | R1 Scale Drift `0.2x-5.0x` | R2 Rotor Noise + EMI Spikes | R3a `50%` Aux Loss | R3b `50%` Random Loss | R4 `2x` Rate Halving | Mean Stress AUROC (R1-R4) | Weight SRAM | 1-Thread `p50` (`Hz`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Edge 1D-TCN FP32** | **`0.707 / 0.321 / 0.369`** | `0.540 / 0.136 / 0.197` | `0.623 / 0.200 / 0.241` | `0.585 / 0.206 / 0.228` | `0.594 / 0.221 / 0.258` | **`0.731 / 0.342 / 0.338`** | `0.615` | `63,684 B` (`62.2 KB`) | `1,030 us` (`971 Hz`) |
| **Edge 1D-TCN INT8** | `0.706 / 0.321 / 0.366` | `0.540 / 0.135 / 0.197` | `0.623 / 0.198 / 0.240` | `0.585 / 0.206 / 0.226` | `0.593 / 0.220 / 0.257` | `0.731 / 0.342 / 0.337` | `0.614` | `15,921 B` (`15.5 KB`) | `1,058 us` (`945 Hz`) |
| **Track 1: Joint 1D Physics** | `0.694 / 0.277 / 0.328` | **`0.691 / 0.269 / 0.319`** | **`0.687`** `/ 0.243 / 0.284` | `0.521 / 0.123 / 0.200` | `0.536 / 0.124 / 0.198` | `0.693 / 0.271 / 0.306` | `0.626` | `0 B` ops (`292 B` head) | `1,783 us` (`561 Hz`) |
| **Track 2: Hybrid Fusion** | `0.675 / 0.238 / 0.303` | `0.671 / 0.231 / 0.290` | `0.671 / 0.196 / 0.292` | **`0.595`** `/ 0.151 / 0.223` | `0.583 / 0.137 / 0.222` | `0.682 / 0.254 / 0.294` | **`0.640`** | `364 B` (`72 B` TMR) | `1,932 us` (`518 Hz`) |
| **Track 3: Pure WERR (`24 B`)** | `0.646 / 0.205 / 0.279` | `0.646 / 0.205 / 0.279` | `0.669 /` **`0.258 / 0.332`** | `0.566 / 0.160 / 0.209` | `0.584 / 0.162 / 0.215` | `0.652 / 0.206 / 0.282` | `0.623` | **`24 B`** (`72 B` TMR) | **`628 us` (`1,593 Hz`)** |

---

## 3. Benchmark 2B Results: `NanoBench` (`107` Real 27g Crazyflie Flights, Vicon EKF `> 0.20 m`)

| Model / Track | R0 Clean (`AUROC / AP / F1`) | R1 Scale Drift `0.2x-5.0x` | R2 Rotor Noise + EMI Spikes | R3a `50%` Aux Loss | R3b `50%` Random Loss | R4 `2x` Rate Halving | Mean Stress AUROC (R1-R4) | Weight SRAM | 1-Thread `p50` (`Hz`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Edge 1D-TCN FP32** | `0.956 / 0.872 / 0.841` | `0.761 / 0.413 / 0.234` | `0.706 / 0.425 / 0.151` | `0.795 / 0.560 / 0.211` | `0.828 / 0.573 / 0.227` | `0.956 / 0.872 / 0.841` | `0.809` | `66,372 B` (`64.8 KB`) | `1,120 us` (`893 Hz`) |
| **Edge 1D-TCN INT8** | `0.957 / 0.871 / 0.825` | `0.761 / 0.412 / 0.240` | `0.707 / 0.425 / 0.151` | `0.797 / 0.561 / 0.217` | `0.830 / 0.574 / 0.231` | `0.957 / 0.871 / 0.825` | `0.810` | `16,593 B` (`16.2 KB`) | `1,086 us` (`921 Hz`) |
| **Track 1: Joint 1D Physics** | `0.968 /` **`0.958 / 0.969`** | `0.967 /` **`0.958 / 0.961`** | `0.902 / 0.516 / 0.150` | `0.712 / 0.288 / 0.168` | `0.670 / 0.225 / 0.148` | `0.967 /` **`0.958 / 0.969`** | `0.844` | `0 B` ops (`348 B` head) | `1,753 us` (`570 Hz`) |
| **Track 2: Hybrid Fusion** | **`0.972`** `/ 0.958 / 0.961` | **`0.971`** `/ 0.957 / 0.952` | `0.922 /` **`0.565`** `/ 0.168` | **`0.958 / 0.801 / 0.755`** | **`0.968 / 0.746 / 0.635`** | **`0.971`** `/ 0.958 / 0.968` | **`0.958`** | `420 B` (`72 B` TMR) | `2,018 us` (`496 Hz`) |
| **Track 3: Pure WERR (`24 B`)** | `0.935 / 0.404 / 0.472` | `0.935 / 0.404 / 0.472` | **`0.946`** `/ 0.474 /` **`0.365`** | `0.582 / 0.076 / 0.176` | `0.545 / 0.073 / 0.167` | `0.935 / 0.412 / 0.473` | `0.789` | **`24 B`** (`72 B` TMR) | **`697 us` (`1,435 Hz`)** |

![Sprint 2 UAV Stress Matrix](figures/fig3_sprint2_uav_stress_matrix.png)

![Sprint 2 UAV Footprint and Hardware SEU Audit](figures/fig4_sprint2_uav_footprint_and_seu.png)

---

## 4. Hardware Radiation / EMI SEU Audit & Key Findings

- **SRAM SEU Collapse vs TMR/CRC-16 Immunity:** At hardware SRAM `BER = 1e-3` (`501` flips on `UAV-SEAD`, `554` flips on `NanoBench`), `EdgeFlightTCN` dies completely (`AUROC = 0.500`, `F1 = 0.000` on BOTH benchmarks). Track 2 and Track 3 achieve **`576/576` (`100%`)** bit-exact single-bit recovery on `72-byte` TMR and **`192/192` (`100%`)** single-bit catch rate on the `24-byte CRC-16` telemetry packet (`106.7x` window compression on `UAV-SEAD`, `288.0x` on `NanoBench`).
- **Track 2 Hybrid Wins #1 Mean Stress AUROC Across All 3 Benchmarks (Sprint 1 + Sprint 2A + Sprint 2B):**
  - On `NanoBench`, Track 2 achieves **`0.958` mean stress AUROC** (`+14.8 pp` above `64.8 KB` Edge 1D-TCN `0.809` and `+11.4 pp` above standalone Track 1 `0.844`) with **`0.755` F1 under `50%` aux channel loss** (`3.6x` TCN) and **`0.635` F1 under `50%` random loss** (`2.8x` TCN), at `158x` smaller SRAM (`420 B`).
  - On `UAV-SEAD`, Track 2 leads mean stress AUROC (**`0.640`** vs `0.615` TCN, at `175x` smaller SRAM), rescuing `+7.4 pp` (`R3a`) and `+4.7 pp` (`R3b`) over unprotected Track 1.
- **Track 3 Pure WERR Native (`24 B` Core) Leads Control-Loop Speed & EMI Spike Resilience:** Runs at **`1,593 Hz` (`628 us`)** on `UAV-SEAD` and **`1,435 Hz` (`697 us`)** on `NanoBench` on 1 CPU thread (`1.6x` faster than Edge TCN, `2,654x` smaller core), beats `62.2 KB` Edge TCN in mean stress AUROC on `UAV-SEAD` (`0.623` vs `0.615`), and wins **#1 EMI Spike F1 on BOTH benchmarks** (`0.332` on `UAV-SEAD`, `0.365` + #1 `0.946` AUROC on `NanoBench`).
- **Exact `7.5x` Scale Drift Audit:** `EdgeFlightTCN` drifts by `0.9890` (`UAV-SEAD`) and `0.9997` (`NanoBench`). On `NanoBench`, Track 1 (`2.13e-6`), Track 2 (`6.05e-6`), and Track 3 (`1.70e-5`) stay invariant to float32 precision. On `UAV-SEAD` window 0, Track 3 drifts `1.09e-4`; Track 2 showed `0.133` on that specific window only because a quiet channel (`rms ~ 5e-7`) crossed the `1e-6` dead-channel detector under `7.5x` scaling, while across all `4,835` windows in `R1` its AUROC shifted by only `0.0036` (`0.6746 -> 0.6710`) vs TCN's `-0.1666` collapse.
- **Honest Limitation (Track 3 Heterogeneous Bus Units on `NanoBench`):** On `NanoBench`, raw 16-bit motor PWM counts (`~40,000`) live on the same unscaled vector as IMU acceleration (`~1.0 g`) and battery voltage (`~3.7 V`). Without Track 2's intra-group channel-healing substitution, dropping `50%` of channels randomly shifts Track 3's single global `bus_rms` by orders of magnitude (`AUROC 0.935 -> 0.545`), whereas Track 2's intra-group healing keeps `AUROC = 0.968`. Adding lightweight per-group RMS scaling to Track 3 in Sprint 3 is a clear, minimal next improvement.

---

## 5. Türkçe Yönetici Özeti

- **Çift Gerçek 2026 İHA Verisi:** Sprint 2, hem `UAV-SEAD` (`1.255` gerçek PX4 uçuşu, `28` hiç görülmemiş gelecek/ayrı uçuş gününde `4.835` pencere) hem `NanoBench` (`107` gerçek 27 gram Crazyflie 2.1 uçuşu, Vicon referansıyla doğrulanmış gerçek kart-üstü EKF sapması) üzerinde sınandı.
- **Kulvar 2 (Hibrit Birleşim) 3/3 Genel Stres Şampiyonu:** Sprint 1 (`Sen2Fire` uydu) sonrası Sprint 2A (`UAV-SEAD`: `0.640` vs TCN `0.615`) ve Sprint 2B'de (`NanoBench`: **`0.958`** vs TCN `0.809`) yine 5 stres rejimi ortalamasında **tüm modellerin 1.'si** oldu. `NanoBench`'te sensörlerin yarısı rastgele koptuğunda (`R3b`) `0.968` AUROC (`F1 = 0.635`, TCN `0.227`'ye düşerken) ile `420 bayt` bellekte olağanüstü dayanıklılık verdi.
- **Kulvar 1 (Ortak 1B Okunabilir Fizik):** `NanoBench` temiz uçuşta **`F1 = 0.969` (`P = %98.4`, `R = %95.4`)** ile `64.8 KB` derin TCN'i (`0.841`) **`+12.8 puan`** geçti; sensör ölçeği 5 kat kaydığında `0.961` F1'de kaldı (TCN `0.234`'e çöktü). `UAV-SEAD` ölçek kaymasında da (`0.691` AUROC) birinci geldi.
- **Kulvar 3 (Saf `24 bayt` WERR):** Her iki İHA verisinde de **en yüksek gerçek zamanlı uçuş kontrol hızına (`1.593 Hz` / `628 us` ve `1.435 Hz` / `697 us`)** ve **EMI parazit/vuruş altında en yüksek F1 skoruna (`0.332` `UAV-SEAD`, `0.365` + #1 `0.946` AUROC `NanoBench`)** ulaştı; donanım SEU testinde TCN `BER = 1e-3`'te sıfırlanırken (`0.000` F1) `576/576` TMR ve `192/192` CRC-16 korumasını sağladı.
