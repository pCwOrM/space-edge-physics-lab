# Space-Edge Mission Cockpit: Live UX, Ergonomics & Responsive Verification Report

**Date:** 2026-12-31  
**Live GitHub Pages URL:** `https://pcworm.github.io/space-edge-physics-lab/` *(served strictly from static `demo/` assets on `gh-pages`; private source code and internal docs remain isolated on `main`)*  
**Offline Entrypoint:** [`demo/index.html`](../demo/index.html)  
**User Manual & 60s Partner Pitch Guide (TR/EN):** [`docs/COCKPIT_USER_GUIDE_TR_EN.md`](../docs/COCKPIT_USER_GUIDE_TR_EN.md)  
**Real Sealed Data Exporter:** [`demo/export_real_cockpit_data.py`](../demo/export_real_cockpit_data.py) (`demo/cockpit_data.js`, `726.1 KB`)

---

## 1. Real Data Provenance (Zero Synthetic Mockups)

Every visual map, telemetry curve, bit-flip error count, and binary frame inside `demo/cockpit_data.js` was generated directly on `pcworm-root` from the sealed Sprint 2, Sprint 4, and Sprint 5 pipelines:
- **LEO Wildfire (`WildfireSpreadTS`, Zenodo `8006177`):** 3 unseen blind `2021` US wildfire events (`fire_2021_39`, `fire_2021_40`, `fire_2021_20`) evaluated with the exact 40-epoch `247,172 B` `EdgeFireSpreadUNet` (`SEED=20261230`), Track 1 (`0 B` ops + `148 B` head), Track 2 (`456 B` Full-Weight 3x TMR + `[WerrSoma]` sibling healing + `24 B CRC-16`), and Track 3 (`24 B` core / `72 B` TMR) across all 6 stress regimes (`R0-R4`), 4 real IEEE-754 bit-flipped U-Net SEU states (`21`, `221`, `601`, `1,971` flips), and 4 X-Ray physical fields (`shape2_bowl`, `shape2_shear`, `lag1_grad_consensus`, `along2_fnn_neg`).
- **UAV Avionics (`NanoBench`, arXiv `2603.09908`):** 64 consecutive 100 Hz windows (`[96:160]`, containing `25/64` real Vicon-verified onboard EKF divergence windows `> 0.20 m`) comparing `EdgeFlightTCN` (`66.4 KB`) against Track 2 Full-TMR (`1,068 B`) and Track 3 (`24 B`) across nominal flight, `5x` IMU drift, rotor EMI, `50%` sensor bus loss, and `BER = 1e-3` SRAM SEU.
- **$5 Silicon Die & Bare-Metal C99 (`Sprint 4`, SHA-256 `83c05f55...`):** Exact `Yosys 0.33` cell counts on Lattice `iCE40UP5K` (`1,436 / 5,280 SB_LUT4 [27.2%]`, `4/8 SB_MAC16`, `0/30 BRAM`) and `gcc 13.3 -Os` zero-malloc C99 throughput (`9,968 B` total ROM, `0 B` `.data/.bss`, up to `89.1 kHz`).

---

## 2. Two-Round Live Browser UX & Ergonomics Audit

Automated + visual interactive audits were executed in a live Chromium webview across **Desktop (`1440x900`)**, **Tablet (`768x1024`)**, and **Mobile (`390x844`)** in both **English (`EN`)** and **Turkish (`TR`)**.

### Round 1 Findings Fixed Before Release
1. **Desktop wildfire canvas aspect distortion (`652.5 x 438 px`):** Fixed `.canvas-stage` from `width: 100%; max-height: 440px` to `width: min(100%, 440px); aspect-ratio: 1 / 1`, locking exact `1:1` square satellite geometry (`438 x 438 px`).
2. **Mobile `390x844` topbar tablist right-edge clipping (`"$5 Silico"`):** Upgraded `.domain-nav` at `<= 720px` to a 3-column equal CSS grid with 2-line label wrapping (`112.3 x 44 px` per tab, `0` clipping in both `EN` and `TR`).
3. **Mobile touch target heights (`< 44 px`):** Raised mobile touch targets to `44-46 px` (`#btn-wf-storm: 46 px`, tabs/stress presets/UAV controls: `44 px`, 24-byte hex cells: `42 px`, `EN`/`TR` & tour buttons: `40 px`).
4. **Desktop C99 bar-label ellipsis truncation:** Widened desktop label column (`245 px`) and tightened unit text (`"Track 1 C99 (6.2 KB, 1-ULP)"`), eliminating all truncation.
5. **Mobile UAV timeline vertical compression (`315 x 111.6 px`):** Adapted backing canvas width to `640 x 340` at `<= 720px` (`315 x 167.3 px` rendered) with HTML legend row for crisp Y-axis readability.

### Round 2 Final Verification Scorecard (All PASS)

| Check / Viewport | Verified Result |
| :--- | :--- |
| **Console & Uncaught Page Errors** | **`0`** across all 3 domains, 6 stress regimes, SEU injection, CRC-16 flips, and 6-step guided tour |
| **Desktop (`1440x900`) Layout & Parity** | `0 px` horizontal overflow (`body.x = 0`), single-line `60 px` header, exact `438 x 438 px` `1:1` wildfire maps, `0` C99 label truncations |
| **Tablet (`768x1024`) Layout** | `0 px` horizontal overflow across all 3 domains, clean 2-row header (`113.5 px`) |
| **Mobile (`390x844`, `EN` & `TR`)** | `0 px` horizontal overflow across all 3 domains, `3/3` tabs unclipped (`112.3 x 44 px` each), `6x4` hex byte grid (`42 px`), `#canvas-uav` `315 x 167.3 px` |
| **Interactive Functional Suite (7/7)** | Solar storm (`1,971` flips -> U-Net `COLLAPSED` `AP 0.011 / F1 0.000` vs Track 2 `0.440` TMR Locked), `50%` band loss (`10.6` healed), X-Ray `shape2_bowl`, `24 B CRC-16` live flip catch (`0xD8D2 != 0xBC12`) & 3x TMR repair, `EN/TR` toggle, UAV SEU (`1D-TCN 0.00` vs Track 2 `1.00`), `$5` FPGA `FITS (72.8% free)` vs `OVERFLOW`, and `60s Guided Demo` (`6/6` steps) |
| **Repo Compliance Gates** | `werr_term_guard.py --mode repo`: **`0` violations** · `IMAGE_LINK_AUDIT`: **`ok=33, missing=0`** · `EM_DASH_CHECK`: **`[]`** |
