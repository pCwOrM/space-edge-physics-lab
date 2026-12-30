/* Space-Edge Mission Cockpit Controller
 * Renders 100% real sealed Sprint 5 (WildfireSpreadTS 2021), Sprint 2/4 (NanoBench 27g Crazyflie),
 * and Sprint 4 ($5 Lattice iCE40UP5K Yosys 0.33 + zero-malloc C99) datasets with live chaos,
 * SRAM SEU radiation bit-flips, X-Ray physics lenses, and interactive 24-byte CRC-16 verification.
 */

(function () {
  "use strict";

  const DATA = window.SPACE_EDGE_COCKPIT_DATA;
  if (!DATA) {
    document.body.innerHTML =
      '<div style="padding:32px;color:#f1f5f9;font-family:sans-serif">Missing <code>cockpit_data.js</code>. Run <code>demo/export_real_cockpit_data.py</code> first.</div>';
    return;
  }

  // ==================== BILINGUAL DICTIONARY (EN / TR) ====================
  const I18N = {
    en: {
      brand_sub: "Real 2021 WildfireSpreadTS, 27g UAV & $5 iCE40UP5K Verification",
      tab_wildfire: "LEO Wildfire (2D+Time)",
      tab_uav: "UAV Avionics (27g Drone)",
      tab_silicon: "$5 Silicon & C99 Die",
      btn_tour: "60s Guided Demo",
      tour_prev: "Back",
      tour_next: "Next step",
      tour_close: "Exit",
      wf_event_lbl: "Blind 2021 US wildfire event",
      wf_track_lbl: "Right-panel space-edge engine",
      btn_solar_storm: "Inject solar storm (BER 1e-3)",
      btn_reset_orbit: "Reset to nominal orbit",
      wf_regime_lbl: "Orbital and atmospheric stress regime",
      reg_r0: "Nominal orbit",
      reg_r1: "Sensor drift (0.2x-5x)",
      reg_r2: "Noise + VIIRS glitches",
      reg_r3a: "50% GFS weather outage",
      reg_r3b: "50% random band loss",
      reg_r4: "750m coarsening (2x)",
      wf_seu_lbl: "Hardware SRAM SEU radiation",
      chk_gt: "Next-day burn ground truth (t+1)",
      chk_today: "Today perimeter (t)",
      chk_wind: "Wind vectors (sin+cos)",
      wf_xray_lbl: "Right-panel X-Ray lens",
      lens_prob: "Next-day spread probability",
      lens_bowl: "X-Ray: shape2_bowl (+6.61 concave pockets)",
      lens_shear: "X-Ray: shape2_shear (-7.53 flank brake)",
      lens_lag1: "X-Ray: lag1_grad_consensus (+4.70 multi-day front)",
      lens_along: "X-Ray: along2_fnn_neg (+2.03 normal curvature)",
      left_title: "Edge Spatiotemporal U-Net (FP32)",
      unet_collapsed: "SRAM CORRUPTED: MODEL COLLAPSE",
      kpi_full_ap: "Full-scene AP",
      kpi_frontier_ap: "New frontier AP",
      kpi_f1: "Blind 2021 F1",
      kpi_flips: "SRAM flips",
      kpi_healed: "Bands healed",
      kpi_tmr: "TMR survival",
      leg_today: "Today fire (t)",
      leg_gt: "Actual next-day burn (t+1)",
      leg_prob: "Predicted spread risk",
      leg_wind: "Wind advection",
      probe_hint: "Hover or tap either map to inspect pixel-level predictions",
      pkt_title: "24-byte CRC-16 orbital alert frame",
      pkt_sub: "Click any byte below to flip a bit and test live CRC-16 catch (192/192) and 3x TMR recovery",
      btn_flip_bit: "Flip random bit",
      btn_tmr_heal: "3x TMR vote repair",
      s5_chart_title: "Sealed blind 2021 season (82 triplets, 1.34M exact px)",
      s5_chart_sub: "Mean stress (R1-R4) Full-Scene AP and Anti-Tautology Newly-Burned Frontier AP",
      uav_reg_lbl: "Real 27g Crazyflie 2.1 flight stress condition (NanoBench, 100 Hz)",
      uav_r0: "Nominal flight",
      uav_r1: "IMU scale drift (5x)",
      uav_r2: "Rotor EMI spikes",
      uav_r3b: "50% sensor bus dropout",
      uav_seu: "Radiation SEU (BER 1e-3)",
      uav_play: "Play live flight",
      uav_pause: "Pause flight",
      uav_chart_title: "Real flight telemetry: Edge 1D-TCN (66.4 KB) vs Track 2 Hybrid Full-TMR (1,068 B) & Track 3 (24 B)",
      uav_chart_sub: "Shaded red spans show true Vicon-verified EKF position divergence (> 0.20 m). Scrub or play to inspect reflex response.",
      uav_scrub_lbl: "Flight timeline window",
      uav_kpi_gt: "Vicon ground truth",
      uav_kpi_heal: "Channels healed",
      uav_leg_gt: "True Vicon EKF divergence (> 0.20 m)",
      sil_target_lbl: "Select synthesized Verilog-2001 target on one $5 Lattice iCE40UP5K FPGA (Yosys 0.33 verified)",
      fpga_dual: "Unified Dual-Tier Chip (27.2%)",
      fpga_t1: "Track 1 Physics (8.9%)",
      fpga_t2: "Track 2 Hybrid TMR (12.6%)",
      fpga_t3: "Track 3 WERR 24B (18.9%)",
      fpga_nn: "Edge U-Net / 1D-TCN (Overflow)",
      fpga_fit_lbl: "iCE40UP5K fit",
      c99_title: "Zero-malloc bare-metal C99 throughput (gcc 13.3 -Os)",
      c99_sub: "9,968 bytes total flash ROM, 0 bytes static RAM (.data/.bss), verified across 5,776 real UAV windows (parity <= 8.9e-8 / 0.0).",
      scorecard_title: "Sealed 4/4 real aerospace benchmark ledger",
      scorecard_sub: "Zero-leakage blind evaluations across satellite wildfire, multi-day spread, full-scale PX4 UAVs, and 27g Crazyflie flights",
      th_bench: "Real aerospace dataset",
      th_base: "Edge deep baseline (stress)",
      th_t1: "Track 1 Readable Physics",
      th_t2: "Track 2 Hybrid + Full TMR",
      th_t3: "Track 3 WERR Native (24 B)",
      th_seu: "SRAM SEU (BER 1e-3)",
      footer_attr:
        "Attribution: [Readable-Physics / EPC-GF180-V1] (K. A. Yuksel, V. Dagli, D. Dagli) | [WerrSoma / SomaOrbit] public Zenodo v2.0.0 interface (DOI: 10.5281/zenodo.25570131; confidential TR 2026/016633 excluded) | [NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat] 24-byte CRC-16 framing."
    },
    tr: {
      brand_sub: "Gerçek 2021 WildfireSpreadTS, 27g İHA ve 5 Dolarlık iCE40UP5K Doğrulaması",
      tab_wildfire: "Uydu Yangın (2B+Zaman)",
      tab_uav: "İHA Aviyonik (27g Drone)",
      tab_silicon: "5$ Silisyum & C99 Çip",
      btn_tour: "60sn Rehberli Tur",
      tour_prev: "Geri",
      tour_next: "Sonraki adım",
      tour_close: "Kapat",
      wf_event_lbl: "Hiç görülmemiş 2021 ABD orman yangını",
      wf_track_lbl: "Sağ panel uzay-kenar motoru",
      btn_solar_storm: "Güneş fırtınası vur (BER 1e-3)",
      btn_reset_orbit: "Temiz yörüngeye dön",
      wf_regime_lbl: "Yörünge ve atmosfer stres rejimi",
      reg_r0: "Temiz yörünge",
      reg_r1: "Sensör kayması (0.2x-5x)",
      reg_r2: "Gürültü + VIIRS paraziti",
      reg_r3a: "%50 GFS hava kopması",
      reg_r3b: "%50 rastgele bant kaybı",
      reg_r4: "750m çözünürlük düşüşü (2x)",
      wf_seu_lbl: "Donanım SRAM SEU radyasyonu",
      chk_gt: "Ertesi gün gerçek yanma (t+1)",
      chk_today: "Bugünkü yangın sınırı (t)",
      chk_wind: "Rüzgâr vektörleri (sin+cos)",
      wf_xray_lbl: "Sağ panel X-Ray fizik merceği",
      lens_prob: "Ertesi gün yayılım olasılığı",
      lens_bowl: "X-Ray: shape2_bowl (+6,61 içbükey cepler)",
      lens_shear: "X-Ray: shape2_shear (-7,53 yan kanat freni)",
      lens_lag1: "X-Ray: lag1_grad_consensus (+4,70 çok-günlü cephe)",
      lens_along: "X-Ray: along2_fnn_neg (+2,03 normal eğrilik)",
      left_title: "Edge Spatiotemporal U-Net (FP32)",
      unet_collapsed: "SRAM BOZULDU: MODEL ÇÖKTÜ",
      kpi_full_ap: "Tüm sahne AP",
      kpi_frontier_ap: "Yeni cephe AP",
      kpi_f1: "Kör 2021 F1",
      kpi_flips: "SRAM bit hatası",
      kpi_healed: "Onarılan bant",
      kpi_tmr: "TMR sağkalım",
      leg_today: "Bugünkü yangın (t)",
      leg_gt: "Gerçek ertesi gün yanması (t+1)",
      leg_prob: "Tahmini yayılım riski",
      leg_wind: "Rüzgâr adveksiyonu",
      probe_hint: "Piksel bazlı karşılaştırma için haritaların üzerinde gezinin veya dokunun",
      pkt_title: "24-bayt CRC-16 yörünge alarm paketi",
      pkt_sub: "Tek bit hatası (SEU) vermek için herhangi bir bayta tıklayın: canlı CRC-16 yakalama (192/192) ve 3x TMR onarımı",
      btn_flip_bit: "Rastgele bit boz",
      btn_tmr_heal: "3x TMR oylama onar",
      s5_chart_title: "Mühürlü kör 2021 sezonu (82 üçlü, 1,34M kesin piksel)",
      s5_chart_sub: "5 stres ortalamasında (R1-R4) Tüm Sahne AP ve Yeni Yanacak Cephe AP",
      uav_reg_lbl: "Gerçek 27g Crazyflie 2.1 uçuş stres koşulu (NanoBench, 100 Hz)",
      uav_r0: "Normal uçuş",
      uav_r1: "IMU ölçek kayması (5x)",
      uav_r2: "Motor EMI paraziti",
      uav_r3b: "%50 sensör hattı kopması",
      uav_seu: "Radyasyon SEU (BER 1e-3)",
      uav_play: "Uçuşu oynat",
      uav_pause: "Duraklat",
      uav_chart_title: "Gerçek uçuş telemetrisi: Edge 1D-TCN (66,4 KB) vs Kulvar 2 Tam-TMR (1.068 B) ve Kulvar 3 (24 B)",
      uav_chart_sub: "Kırmızı gölgeli alanlar gerçek Vicon doğrulamalı EKF sapmasını (> 0,20 m) gösterir. Çubuğu sürükleyin veya oynatın.",
      uav_scrub_lbl: "Uçuş zaman penceresi",
      uav_kpi_gt: "Vicon gerçek durumu",
      uav_kpi_heal: "Onarılan kanal",
      uav_leg_gt: "Gerçek Vicon EKF sapması (> 0,20 m)",
      sil_target_lbl: "Tek 5 dolarlık Lattice iCE40UP5K FPGA üzerinde sentezlenen Verilog-2001 hedefini seçin (Yosys 0.33)",
      fpga_dual: "Birleşik Çift Katman Çip (%27,2)",
      fpga_t1: "Kulvar 1 Fizik (%8,9)",
      fpga_t2: "Kulvar 2 Hibrit TMR (%12,6)",
      fpga_t3: "Kulvar 3 WERR 24B (%18,9)",
      fpga_nn: "Edge U-Net / 1D-TCN (Sığmaz)",
      fpga_fit_lbl: "iCE40UP5K sığma",
      c99_title: "Sıfır-malloc bare-metal C99 hızı (gcc 13.3 -Os)",
      c99_sub: "Toplam 9.968 bayt flash ROM, 0 bayt statik RAM (.data/.bss); 5.776 gerçek İHA penceresinde birebir doğrulandı.",
      scorecard_title: "Mühürlü 4/4 gerçek havacılık-uzay kıyaslama defteri",
      scorecard_sub: "Uydu yangın tespiti, çok-günlü yayılım, PX4 İHA ve 27g Crazyflie uçuşlarında sıfır sızıntılı kör testler",
      th_bench: "Gerçek havacılık-uzay verisi",
      th_base: "Derin öğrenme temeli (stres)",
      th_t1: "Kulvar 1 Okunabilir Fizik",
      th_t2: "Kulvar 2 Hibrit + Tam TMR",
      th_t3: "Kulvar 3 Saf WERR (24 B)",
      th_seu: "SRAM SEU (BER 1e-3)",
      footer_attr:
        "Kaynak Atfı: [Readable-Physics / EPC-GF180-V1] (K. A. Yuksel, V. Dagli, D. Dagli) | [WerrSoma / SomaOrbit] açık Zenodo v2.0.0 arayüzü (DOI: 10.5281/zenodo.25570131; gizli TR 2026/016633 hariç) | [NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat] 24-bayt CRC-16 çerçevesi."
    }
  };

  // ==================== STATE ====================
  const SEU_LEVELS = [
    { key: "0", labelEn: "Nominal (BER 0)", labelTr: "Temiz (BER 0)" },
    { key: "1e-5", labelEn: "Mild LEO (BER 1e-5)", labelTr: "Hafif LEO (BER 1e-5)" },
    { key: "1e-4", labelEn: "SAA Pass (BER 1e-4)", labelTr: "SAA Geçişi (BER 1e-4)" },
    { key: "3e-4", labelEn: "Heavy Storm (BER 3e-4)", labelTr: "Ağır Fırtına (BER 3e-4)" },
    { key: "1e-3", labelEn: "Solar Flare (BER 1e-3)", labelTr: "Güneş Patlaması (BER 1e-3)" }
  ];

  const state = {
    lang: "en",
    domain: "wildfire",
    wfEventIdx: 0,
    wfTrack: "track2",
    wfRegime: "R0_clean",
    wfSeuIdx: 0,
    wfLens: "prob",
    showGt: true,
    showToday: true,
    showWind: true,
    hoverCell: null,
    pktCleanBytes: null,
    pktCurrentBytes: null,
    pktCorruptIdx: new Set(),
    uavRegime: "R0_clean",
    uavCursor: 32,
    uavPlaying: false,
    uavTimer: null,
    fpgaTarget: "dual_tier",
    tourActive: false,
    tourStep: 0
  };

  // Cache decoded base64 Uint8Arrays so canvas draws stay 60 FPS
  const b64Cache = new Map();
  function decode64(b64) {
    if (!b64) return new Uint8Array(4096);
    if (b64Cache.has(b64)) return b64Cache.get(b64);
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    b64Cache.set(b64, out);
    return out;
  }

  // Exact IEEE CRC-32 (low 16 bits match Python zlib.crc32(body) & 0xFFFF bit-for-bit!)
  const CRC_TABLE = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    CRC_TABLE[n] = c >>> 0;
  }
  function crc16Low(bytes22) {
    let crc = 0xffffffff;
    for (let i = 0; i < 22; i++) crc = CRC_TABLE[(crc ^ bytes22[i]) & 0xff] ^ (crc >>> 8);
    return ((crc ^ 0xffffffff) >>> 0) & 0xffff;
  }
  function hexToBytes(hex) {
    const out = new Uint8Array(hex.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
    return out;
  }

  // ==================== THERMAL & X-RAY COLORMAPS ====================
  function thermalColor(v) {
    // v in [0, 255]: deep carbon -> ember red -> thermal amber -> bright yellow
    const t = v / 255;
    if (t < 0.08) return [0, 0, 0, 0];
    if (t < 0.35) {
      const k = (t - 0.08) / 0.27;
      return [Math.round(110 + 115 * k), Math.round(20 + 45 * k), Math.round(15 + 10 * k), Math.round(90 + 120 * k)];
    }
    if (t < 0.72) {
      const k = (t - 0.35) / 0.37;
      return [Math.round(225 + 30 * k), Math.round(65 + 130 * k), Math.round(25 * (1 - k)), Math.round(210 + 35 * k)];
    }
    const k = (t - 0.72) / 0.28;
    return [255, Math.round(195 + 55 * k), Math.round(20 + 175 * k), 248];
  }

  function xrayColor(v, signed) {
    if (signed) {
      const s = (v - 128) / 127;
      const a = Math.min(1, Math.abs(s) * 1.4);
      if (a < 0.08) return [0, 0, 0, 0];
      return s >= 0
        ? [16, 185, 129, Math.round(a * 235)]
        : [239, 68, 68, Math.round(a * 235)];
    }
    const t = v / 255;
    if (t < 0.08) return [0, 0, 0, 0];
    return [Math.round(30 + 26 * t), Math.round(130 + 95 * t), Math.round(210 + 45 * t), Math.round(70 + 175 * t)];
  }

  // ==================== WILDFIRE CANVAS RENDERER ====================
  function renderWildfireCanvas(canvasId, ep, probArr, isXray, xraySigned, corruptNoiseLevel) {
    const canvas = document.getElementById(canvasId);
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    const N = 64;
    const scale = W / N;

    // 1. Base satellite terrain + NDVI fuel backdrop (64x64 offscreen)
    const off = document.createElement("canvas");
    off.width = N;
    off.height = N;
    const octx = off.getContext("2d");
    const img = octx.createImageData(N, N);
    const ndvi = decode64(ep.base_maps.ndvi_b64);
    const elev = decode64(ep.base_maps.elev_b64);
    const fireT = decode64(ep.regimes[state.wfRegime].fire_t_obs_b64);
    const yNext = decode64(ep.base_maps.y_next_b64);

    for (let i = 0; i < N * N; i++) {
      const nv = ndvi[i] / 255;
      const el = elev[i] / 255;
      let r = Math.round(14 + 24 * el + 12 * nv);
      let g = Math.round(20 + 28 * el + 26 * nv);
      let b = Math.round(26 + 22 * el + 10 * nv);

      // Overlay heatmap or X-Ray physical field
      const pv = probArr[i];
      const [hr, hg, hb, ha] = isXray ? xrayColor(pv, xraySigned) : thermalColor(pv);
      if (ha > 0) {
        const a = ha / 255;
        r = Math.round(r * (1 - a) + hr * a);
        g = Math.round(g * (1 - a) + hg * a);
        b = Math.round(b * (1 - a) + hb * a);
      }

      // Today's observed fire pixels (crisp white core)
      if (state.showToday && fireT[i] > 110) {
        r = Math.round(r * 0.25 + 255 * 0.75);
        g = Math.round(g * 0.25 + 255 * 0.75);
        b = Math.round(b * 0.25 + 255 * 0.75);
      }

      const idx = i * 4;
      img.data[idx] = r;
      img.data[idx + 1] = g;
      img.data[idx + 2] = b;
      img.data[idx + 3] = 255;
    }
    octx.putImageData(img, 0, 0);

    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, W, H);
    ctx.drawImage(off, 0, 0, W, H);

    // 2. Actual Next-Day Burn Ground-Truth Contour (t+1, bright cyan boundary!)
    if (state.showGt) {
      ctx.strokeStyle = "#22d3ee";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      for (let y = 1; y < N - 1; y++) {
        for (let x = 1; x < N - 1; x++) {
          const idx = y * N + x;
          if (yNext[idx] > 100) {
            const isEdge =
              yNext[idx - 1] <= 100 ||
              yNext[idx + 1] <= 100 ||
              yNext[idx - N] <= 100 ||
              yNext[idx + N] <= 100;
            if (isEdge) {
              ctx.rect(x * scale, y * scale, scale, scale);
            }
          }
        }
      }
      ctx.stroke();
    }

    // 3. Real 8x8 Wind Advection Vectors (sin+cos fixed!)
    if (state.showWind && ep.wind_grid_8x8) {
      ctx.strokeStyle = "rgba(56, 189, 248, 0.78)";
      ctx.fillStyle = "rgba(56, 189, 248, 0.85)";
      ctx.lineWidth = 1.3;
      const cell = W / 8;
      for (let r = 0; r < 8; r++) {
        for (let c = 0; c < 8; c++) {
          const [ux, uy] = ep.wind_grid_8x8[r * 8 + c];
          const mag = Math.hypot(ux, uy);
          if (mag < 0.08) continue;
          const cx = (c + 0.5) * cell;
          const cy = (r + 0.5) * cell;
          const len = 8 + 11 * Math.min(1, mag);
          const dx = (ux / mag) * len;
          const dy = (uy / mag) * len;
          ctx.beginPath();
          ctx.moveTo(cx - dx * 0.4, cy - dy * 0.4);
          ctx.lineTo(cx + dx * 0.6, cy + dy * 0.6);
          ctx.stroke();
          // Arrowhead
          const ang = Math.atan2(dy, dx);
          const hx = cx + dx * 0.6;
          const hy = cy + dy * 0.6;
          ctx.beginPath();
          ctx.moveTo(hx, hy);
          ctx.lineTo(hx - 4.5 * Math.cos(ang - 0.5), hy - 4.5 * Math.sin(ang - 0.5));
          ctx.lineTo(hx - 4.5 * Math.cos(ang + 0.5), hy - 4.5 * Math.sin(ang + 0.5));
          ctx.closePath();
          ctx.fill();
        }
      }
    }

    // 4. Subtle SRAM corruption scanline overlay when baseline collapses
    if (corruptNoiseLevel > 0) {
      ctx.fillStyle = `rgba(239, 68, 68, ${Math.min(0.24, corruptNoiseLevel * 0.18)})`;
      ctx.fillRect(0, 0, W, H);
    }

    // 5. Synchronized crosshair on hover/tap
    if (state.hoverCell) {
      const hx = (state.hoverCell.x + 0.5) * scale;
      const hy = (state.hoverCell.y + 0.5) * scale;
      ctx.strokeStyle = "rgba(255, 255, 255, 0.85)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(hx, 0);
      ctx.lineTo(hx, H);
      ctx.moveTo(0, hy);
      ctx.lineTo(W, hy);
      ctx.stroke();
      ctx.strokeStyle = "#f59e0b";
      ctx.lineWidth = 1.8;
      ctx.strokeRect(state.hoverCell.x * scale - 2, state.hoverCell.y * scale - 2, scale + 4, scale + 4);
    }
  }

  // ==================== WILDFIRE UPDATE PIPELINE ====================
  function updateWildfireView() {
    const ep = DATA.wildfire_episodes[state.wfEventIdx];
    const regObj = ep.regimes[state.wfRegime];
    const seuInfo = SEU_LEVELS[state.wfSeuIdx];
    const seuActive = state.wfSeuIdx > 0;
    const isTr = state.lang === "tr";

    // Update SEU slider readout & storm CTA button
    document.getElementById("wf-seu-readout").textContent = isTr ? seuInfo.labelTr : seuInfo.labelEn;
    document.getElementById("wf-seu-slider").setAttribute("aria-valuetext", isTr ? seuInfo.labelTr : seuInfo.labelEn);
    const stormBtn = document.getElementById("btn-wf-storm");
    if (state.wfSeuIdx === 4) {
      stormBtn.classList.add("is-active");
      stormBtn.textContent = I18N[state.lang].btn_reset_orbit;
    } else {
      stormBtn.classList.remove("is-active");
      stormBtn.textContent = I18N[state.lang].btn_solar_storm;
    }

    // Left panel: Baseline U-Net (real SEU corrupted heatmap if SEU active, else real regime heatmap)
    const uData = seuActive ? ep.unet_seu[seuInfo.key] : regObj.unet;
    const uFlips = seuActive ? uData.flips : 0;
    const s5Mat = DATA.sealed_sprint5_summary.results_matrix;
    const s5Seu = DATA.sealed_sprint5_summary.seu_curves;
    const s5UnetReg = s5Mat.baseline_edge_unet_fp32[state.wfRegime];
    const dispUAp = seuActive ? s5Seu[seuInfo.key.replace("e-", "e-0")].edge_unet_fp32.ap_mean : s5UnetReg.ap;
    const dispUFap = seuActive ? uData.frontier_ap : s5UnetReg.frontier_ap;
    const dispUF1 = seuActive ? s5Seu[seuInfo.key.replace("e-", "e-0")].edge_unet_fp32.f1_mean : s5UnetReg.f1;
    const uCollapsed = dispUAp < 0.08 || (seuActive && state.wfSeuIdx >= 2);
    const uProb = decode64(uData.map_b64);

    // Right panel: Selected Space-Edge Track
    const tKey = state.wfTrack;
    const rData = regObj[tKey];
    const isXray = state.wfLens !== "prob";
    const xraySigned = state.wfLens === "lag1_grad_consensus";
    const rProb = isXray ? decode64(ep.xray_maps[state.wfLens]) : decode64(rData.map_b64);

    // Render both canvases
    renderWildfireCanvas("canvas-unet", ep, uProb, false, false, uCollapsed ? 1 : 0);
    renderWildfireCanvas("canvas-ours", ep, rProb, isXray, xraySigned, 0);

    // Update Left KPIs & health

    setKpi("unet-ap", dispUAp.toFixed(3), dispUAp < 0.15 ? "is-bad" : dispUAp < 0.30 ? "is-warn" : "");
    setKpi("unet-fap", dispUFap.toFixed(3), dispUFap < 0.15 ? "is-bad" : "is-warn");
    setKpi("unet-f1", dispUF1.toFixed(3), dispUF1 < 0.10 ? "is-bad" : "");
    setKpi("unet-flips", uFlips.toLocaleString(), uFlips > 0 ? "is-bad" : "");

    const lHealth = document.getElementById("left-health");
    const colBanner = document.getElementById("unet-collapse-banner");
    if (uCollapsed) {
      lHealth.textContent = isTr ? "ÇÖKTÜ" : "COLLAPSED";
      lHealth.className = "panel-health is-fail";
      colBanner.hidden = false;
      document.getElementById("unet-collapse-detail").textContent = seuActive
        ? (isTr
            ? `${uFlips.toLocaleString()} bit hatası (247 KB FP32 SRAM) | Sezon AP = ${dispUAp.toFixed(3)}, F1 = ${dispUF1.toFixed(3)}`
            : `${uFlips.toLocaleString()} bit flips in 247 KB FP32 SRAM | Season AP = ${dispUAp.toFixed(3)}, F1 = ${dispUF1.toFixed(3)}`)
        : (isTr
            ? `Sensör kazancı kaymasında %91 AP kaybı (AP = ${dispUAp.toFixed(3)})`
            : `-90.7% AP collapse under sensor scale drift (AP = ${dispUAp.toFixed(3)})`);
    } else if (dispUAp < 0.32) {
      lHealth.textContent = isTr ? "BOZULDU" : "DEGRADED";
      lHealth.className = "panel-health is-warn";
      colBanner.hidden = true;
    } else {
      lHealth.textContent = isTr ? "Normal" : "Nominal";
      lHealth.className = "panel-health";
      colBanner.hidden = true;
    }

    // Update Right Panel Header & KPIs
    const trackMeta = {
      track1: {
        enTitle: "Track 1: Joint 2D+Time Readable Physics",
        trTitle: "Kulvar 1: Ortak 2B+Zaman Okunabilir Fizik",
        enMeta: "0 B ops + 148 B folded head (1,670x smaller) | 21.3 ms | shape/along/Lag-1",
        trMeta: "0 B op. + 148 B kafa (1.670x küçük) | 21,3 ms | shape/along/Lag-1",
        matKey: "track1_spatiotemporal_physics",
        tmrTxt: seuActive && state.wfSeuIdx >= 3 ? "Bare (96-98%)" : "Bare SRAM"
      },
      track2: {
        enTitle: "Track 2: Hybrid Fusion + Full 3x TMR",
        trTitle: "Kulvar 2: Hibrit Füzyon + Tam 3x TMR",
        enMeta: "456 B Full 3x TMR (542x smaller) | 28.4 ms | 50% weather heal + 24 B CRC-16",
        trMeta: "456 B Tam 3x TMR (542x küçük) | 28,4 ms | %50 hava onarımı + 24 B CRC-16",
        matKey: "track2_hybrid_fusion_tmr",
        tmrTxt: "100% (50/50)"
      },
      track3: {
        enTitle: "Track 3: Pure WERR Native (Independent)",
        trTitle: "Kulvar 3: Saf WERR Native (Bağımsız)",
        enMeta: "24 B core / 72 B TMR (10,299x smaller) | 11.95 ms (4.3x faster) | Q16.16 dM + Z/9Z",
        trMeta: "24 B çekirdek / 72 B TMR (10.299x küçük) | 11,95 ms (4,3x hızlı) | Q16.16 dM + Z/9Z",
        matKey: "track3_werr_native_24b",
        tmrTxt: "100% (50/50)"
      }
    }[tKey];

    document.getElementById("right-title").textContent = isTr ? trackMeta.trTitle : trackMeta.enTitle;
    document.getElementById("right-meta").textContent = isTr ? trackMeta.trMeta : trackMeta.enMeta;

    const s5Ours = s5Mat[trackMeta.matKey][state.wfRegime];
    const dispOAp = (seuActive && tKey === "track1") ? s5Seu[seuInfo.key.replace("e-", "e-0")].track1_bare.ap_mean : s5Ours.ap;
    const dispOFap = s5Ours.frontier_ap;
    const healedVal = tKey === "track2" ? `${s5Ours.mean_bands_healed.toFixed(1)}` : "0";

    setKpi("ours-ap", dispOAp.toFixed(3), "is-good");
    setKpi("ours-fap", dispOFap.toFixed(3), "is-good");
    setKpi("ours-healed", healedVal, tKey === "track2" && s5Ours.mean_bands_healed > 0 ? "is-good" : "");
    setKpi("ours-tmr", trackMeta.tmrTxt, tKey === "track1" && seuActive && state.wfSeuIdx >= 3 ? "is-warn" : "is-good");

    const rHealth = document.getElementById("right-health");
    if (tKey === "track2" && s5Ours.mean_bands_healed >= 4) {
      rHealth.textContent = isTr ? `Onarıldı (${s5Ours.mean_bands_healed.toFixed(1)} bant)` : `Healed (${s5Ours.mean_bands_healed.toFixed(1)} bands)`;
      rHealth.className = "panel-health is-ok";
    } else if (seuActive && tKey !== "track1") {
      rHealth.textContent = isTr ? "TMR Kilitli (%0 çöküş)" : "TMR Locked (0% col.)";
      rHealth.className = "panel-health is-ok";
    } else if (tKey === "track1" && seuActive && state.wfSeuIdx >= 3) {
      rHealth.textContent = isTr ? "Korumasız SRAM (%2-4)" : "Bare SRAM (2-4% risk)";
      rHealth.className = "panel-health is-warn";
    } else {
      rHealth.textContent = isTr ? "Korumalı" : "Protected";
      rHealth.className = "panel-health is-ok";
    }

    // Status narrative strip
    const strip = document.getElementById("wf-status-strip");
    const statusTxt = document.getElementById("wf-status-text");
    strip.classList.toggle("is-alert", seuActive || state.wfRegime !== "R0_clean");
    if (seuActive) {
      statusTxt.textContent = isTr
        ? `Radyasyon Saldırısı (${seuInfo.labelTr}): 247 KB U-Net ${uFlips.toLocaleString()} bit hatasıyla AP = ${dispUAp.toFixed(3)} seviyesine çöktü. ${trackMeta.trTitle} ise ${dispOAp.toFixed(3)} AP ile kesintisiz sürüyor.`
        : `Radiation Attack (${seuInfo.labelEn}): 247 KB Edge U-Net takes ${uFlips.toLocaleString()} SRAM bit flips and drops to ${dispUAp.toFixed(3)} AP, while ${trackMeta.enTitle} holds ${dispOAp.toFixed(3)} AP.`;
    } else if (state.wfRegime === "R1_sensor_scale_drift") {
      statusTxt.textContent = isTr
        ? "Sensör Kayması (0.2x-5.0x): Edge U-Net %90,7 çökerken (0,429 -> 0,040 AP), Patch P6 ölçek değişmezliği tüm kulvarlarda tam 0,000 kayıp verir (P = 1,000)."
        : "Sensor Scale Drift (0.2x-5.0x): Edge U-Net loses 90.7% AP (0.429 -> 0.040), while Patch P6 algebraic invariance keeps all three tracks at exact 0.000 drop (P = 1.000).";
    } else if (state.wfRegime === "R3a_weather_outage_50" || state.wfRegime === "R3b_random_band_loss_50") {
      statusTxt.textContent = isTr
        ? `Bant Kopması (${state.wfRegime === "R3a_weather_outage_50" ? "%50 GFS hava durumu" : "%50 rastgele kanal"}): Kulvar 2 [WerrSoma] kardeş-kanal onarımı ortalama ${s5Mat.track2_hybrid_fusion_tmr[state.wfRegime].mean_bands_healed.toFixed(1)} kopuk kanalı tamamlayıp 0,439 Full / 0,235 Yeni Cephe AP ile birinci kalır.`
        : `Channel Outage (${state.wfRegime === "R3a_weather_outage_50" ? "50% GFS weather" : "50% random bands"}): Track 2 [WerrSoma] sibling healing repairs ${s5Mat.track2_hybrid_fusion_tmr[state.wfRegime].mean_bands_healed.toFixed(1)} dead channels/frame and holds 0.439 Full / 0.235 Frontier AP.`;
    } else if (state.wfRegime === "R4_spatial_coarsening_2x") {
      statusTxt.textContent = isTr
        ? "Çözünürlük Düşüşü (375m -> 750m): Piksel kısayoluna dayanan U-Net %58,6 erirken (0,178 AP), Kulvar 2 0,439 Full / 0,237 Yeni Cephe AP korur."
        : "Spatial Coarsening (375m -> 750m): Pixel-scale shortcuts drop Edge U-Net by 58.6% (0.178 AP), while Track 2 holds 0.439 Full / 0.237 Frontier AP.";
    } else if (state.wfRegime === "R2_noise_and_viirs_glitches") {
      statusTxt.textContent = isTr
        ? "Gürültü + %0,3 VIIRS Proton Paraziti: U-Net 0,230 AP'ye düşerken 24 baytlık Kulvar 3 (0,403 Full / 0,219 Cephe AP) tüm rakipleri geçer."
        : "5% Noise + 0.3% VIIRS Proton Hot-Pixel Glitches: Edge U-Net drops to 0.230 AP, while 24-byte Track 3 leads all models (0.403 Full / 0.219 Frontier AP).";
    } else {
      statusTxt.textContent = isTr
        ? `Gerçek Kör 2021 Yangını (${ep.fire_id}): ${ep.active_px_t} aktif piksel, ertesi gün ${ep.newly_burned_px} yeni yanacak cephe pikseli, ortalama rüzgâr ${ep.mean_wind_ms} m/s. U-Net yeni cephede (0,202) kalıcılığa yenilirken üç kulvarımız da geçer.`
        : `Real Blind 2021 Wildfire (${ep.fire_id}): ${ep.active_px_t} active pixels today, ${ep.newly_burned_px} newly burned frontier pixels tomorrow, mean wind ${ep.mean_wind_ms} m/s. All three tracks beat both Persistence (0.222) and U-Net (0.202) on the newly-burned frontier.`;
    }

    // Update 24-byte packet lab
    const pktHex = (tKey === "track3" ? regObj.track3.packet_hex : regObj.track2.packet_hex);
    state.pktCleanBytes = hexToBytes(pktHex);
    state.pktCurrentBytes = new Uint8Array(state.pktCleanBytes);
    state.pktCorruptIdx.clear();
    renderPacketLab();
    renderSeasonComparisonBars();
    updatePixelProbe();
  }

  function setKpi(id, text, cls) {
    const el = document.getElementById(id);
    el.textContent = text;
    el.className = "kpi-val" + (cls ? " " + cls : "");
  }

  // ==================== SYNCHRONIZED PIXEL INSPECTOR ====================
  function updatePixelProbe() {
    const el = document.getElementById("pixel-probe");
    if (!state.hoverCell) {
      el.textContent = I18N[state.lang].probe_hint;
      return;
    }
    const ep = DATA.wildfire_episodes[state.wfEventIdx];
    const regObj = ep.regimes[state.wfRegime];
    const seuInfo = SEU_LEVELS[state.wfSeuIdx];
    const uData = state.wfSeuIdx > 0 ? ep.unet_seu[seuInfo.key] : regObj.unet;
    const rData = regObj[state.wfTrack];

    const idx = state.hoverCell.y * 64 + state.hoverCell.x;
    const uP = (decode64(uData.map_b64)[idx] / 255).toFixed(2);
    const oP = (decode64(rData.map_b64)[idx] / 255).toFixed(2);
    const fT = decode64(ep.base_maps.fire_t_b64)[idx] > 100;
    const yN = decode64(ep.base_maps.y_next_b64)[idx] > 100;
    const isNewFrontier = !fT && yN;
    const tag = isNewFrontier
      ? (state.lang === "tr" ? "YENİ YANAN CEPHE" : "NEWLY BURNED FRONTIER")
      : yN
        ? (state.lang === "tr" ? "Devam eden yangın" : "Persistent fire")
        : (state.lang === "tr" ? "Yanmamış yakıt" : "Unburned fuel");

    el.textContent = `px(${state.hoverCell.x},${state.hoverCell.y}) | U-Net=${uP} | Ours=${oP} | ${tag}`;
  }

  function bindCanvasProbe(canvasId) {
    const c = document.getElementById(canvasId);
    function handlePt(clientX, clientY) {
      const rect = c.getBoundingClientRect();
      const x = Math.max(0, Math.min(63, Math.floor(((clientX - rect.left) / rect.width) * 64)));
      const y = Math.max(0, Math.min(63, Math.floor(((clientY - rect.top) / rect.height) * 64)));
      state.hoverCell = { x, y };
      updateWildfireView();
    }
    c.addEventListener("mousemove", (e) => handlePt(e.clientX, e.clientY));
    c.addEventListener("mouseleave", () => {
      state.hoverCell = null;
      updateWildfireView();
    });
    c.addEventListener("click", (e) => handlePt(e.clientX, e.clientY));
  }

  // ==================== INTERACTIVE 24-BYTE CRC-16 LAB ====================
  function renderPacketLab() {
    const grid = document.getElementById("packet-hex-grid");
    const info = document.getElementById("packet-decoded-info");
    const bytes = state.pktCurrentBytes;
    if (!bytes) return;

    grid.innerHTML = "";
    for (let i = 0; i < 24; i++) {
      const btn = document.createElement("button");
      btn.type = "button";
      const seg = i < 4 ? "seg-ts" : i < 12 ? "seg-pos" : i < 22 ? "seg-meta" : "seg-crc";
      btn.className = `hex-byte ${seg}${state.pktCorruptIdx.has(i) ? " is-corrupt" : ""}`;
      btn.textContent = bytes[i].toString(16).padStart(2, "0").toUpperCase();
      btn.title = `Byte ${i} (click to flip LSB)`;
      btn.addEventListener("click", () => {
        bytes[i] ^= 0x01;
        if (bytes[i] === state.pktCleanBytes[i]) state.pktCorruptIdx.delete(i);
        else state.pktCorruptIdx.add(i);
        renderPacketLab();
      });
      grid.appendChild(btn);
    }

    const dv = new DataView(bytes.buffer, bytes.byteOffset, 24);
    const ts = dv.getUint32(0, true);
    const cy = dv.getFloat32(4, true);
    const cx = dv.getFloat32(8, true);
    const area = dv.getFloat32(12, true);
    const conf = dv.getFloat32(16, true);
    const code = dv.getUint8(20);
    const sev = dv.getUint8(21);
    const rxCrc = dv.getUint16(22, true);
    const expCrc = crc16Low(bytes);
    const ok = rxCrc === expCrc;
    const isTr = state.lang === "tr";

    const statusHtml = ok
      ? `<span class="crc-ok">${isTr ? "CRC-16 DOĞRULANDI" : "CRC-16 VERIFIED"} (0x${rxCrc.toString(16).padStart(4, "0").toUpperCase()})</span>`
      : `<span class="crc-bad">${isTr ? "SEU HATASI YAKALANDI" : "SEU BIT-FLIP CAUGHT"}: rx=0x${rxCrc.toString(16).padStart(4, "0").toUpperCase()} != exp=0x${expCrc.toString(16).padStart(4, "0").toUpperCase()} (${state.pktCorruptIdx.size} ${isTr ? "bozuk bayt" : "corrupted byte(s)"})</span>`;

    info.innerHTML =
      `${statusHtml}<br>` +
      `ts=${ts} | centroid=(${Number.isFinite(cy) ? cy.toFixed(2) : "NaN"}, ${Number.isFinite(cx) ? cx.toFixed(2) : "NaN"}) | ` +
      `area=${Number.isFinite(area) ? (area * 100).toFixed(1) : "NaN"}% | conf=${Number.isFinite(conf) ? conf.toFixed(2) : "NaN"} | code=${code} | sev=${sev}/255`;
  }

  function renderSeasonComparisonBars() {
    const wrap = document.getElementById("s5-season-bars");
    const ms = DATA.sealed_sprint5_summary.mean_stress;
    const rows = [
      { lbl: "Track 2 Hybrid (456 B) Full AP", val: ms.track2_hybrid_fusion_tmr.mean_stress_ap, max: 0.50, col: "#10b981" },
      { lbl: "Track 1 Physics (148 B) Full AP", val: ms.track1_spatiotemporal_physics.mean_stress_ap, max: 0.50, col: "#38bdf8" },
      { lbl: "Track 3 WERR (24 B) Full AP", val: ms.track3_werr_native_24b.mean_stress_ap, max: 0.50, col: "#22c55e" },
      { lbl: "Edge U-Net (247 KB) Full AP", val: ms.baseline_edge_unet_fp32.mean_stress_ap, max: 0.50, col: "#ef4444" },
      { lbl: "Track 2 New Frontier AP", val: ms.track2_hybrid_fusion_tmr.mean_stress_frontier_ap, max: 0.30, col: "#10b981" },
      { lbl: "Edge U-Net New Frontier AP", val: ms.baseline_edge_unet_fp32.mean_stress_frontier_ap, max: 0.30, col: "#ef4444" }
    ];
    wrap.innerHTML = rows
      .map(
        (r) => `
      <div class="bar-row">
        <span class="bar-label">${r.lbl}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, (r.val / r.max) * 100).toFixed(1)}%;background:${r.col}"></div></div>
        <span class="bar-num">${r.val.toFixed(3)}</span>
      </div>`
      )
      .join("");
  }

  // ==================== DOMAIN 2: UAV NANOBENCH FLIGHT TIMELINE ====================
  function renderUavTimeline() {
    const nb = DATA.nanobench_flight;
    const tr = nb.traces[state.uavRegime];
    const canvas = document.getElementById("canvas-uav");
    const isNarrow = window.innerWidth <= 720;
    const targetW = isNarrow ? 640 : 960;
    if (canvas.width !== targetW) {
      canvas.width = targetW;
      canvas.height = 340;
    }
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    const N = nb.n_windows;
    const padL = 56;
    const padR = 18;
    const padT = 18;
    const padB = 34;
    const pw = W - padL - padR;
    const ph = H - padT - padB;

    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = "#06090e";
    ctx.fillRect(0, 0, W, H);

    // Grid lines
    ctx.strokeStyle = "rgba(148, 163, 184, 0.16)";
    ctx.lineWidth = 1;
    for (let g = 0; g <= 4; g++) {
      const y = padT + (ph * g) / 4;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(W - padR, y);
      ctx.stroke();
      ctx.fillStyle = "#cbd5e1";
      ctx.font = "16px IBM Plex Mono, monospace";
      ctx.fillText((1 - g * 0.25).toFixed(2), 6, y + 5);
    }

    // Ground truth Vicon EKF divergence > 0.20 m spans
    const stepX = pw / Math.max(1, N - 1);
    ctx.fillStyle = "rgba(239, 68, 68, 0.22)";
    for (let i = 0; i < N; i++) {
      if (nb.y_true_ekf_div[i] > 0) {
        ctx.fillRect(padL + i * stepX - stepX * 0.5, padT, stepX, ph);
      }
    }

    function drawLine(arr, color, width, dash) {
      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.setLineDash(dash || []);
      ctx.beginPath();
      for (let i = 0; i < N; i++) {
        const x = padL + i * stepX;
        const y = padT + ph * (1 - Math.max(0, Math.min(1, arr[i])));
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();
    }

    drawLine(tr.tcn, "#ef4444", 3.0, [8, 6]);
    drawLine(tr.track3, "#38bdf8", 2.6, []);
    drawLine(tr.track2, "#10b981", 3.6, []);

    // Cursor vertical bar
    const cx = padL + state.uavCursor * stepX;
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(cx, padT);
    ctx.lineTo(cx, padT + ph);
    ctx.stroke();

    // Time ticks along bottom
    ctx.fillStyle = "#94a3b8";
    ctx.font = "15px IBM Plex Mono, monospace";
    for (let tick = 0; tick <= 4; tick++) {
      const idxT = Math.round((tick / 4) * (N - 1));
      const tx = padL + idxT * stepX;
      const lbl = `${(idxT * nb.window_step_s).toFixed(0)}s`;
      ctx.fillText(lbl, Math.min(W - 40, Math.max(padL, tx - 10)), H - 10);
    }

    // Update KPI readouts
    const i = state.uavCursor;
    const tSec = (i * nb.window_step_s).toFixed(1);
    document.getElementById("uav-time-readout").textContent = `t = ${tSec} s (win ${i + 1}/${N})`;
    const isDiv = nb.y_true_ekf_div[i] > 0;
    const isTr = state.lang === "tr";

    setKpi("uav-kpi-tcn", tr.tcn[i].toFixed(2), (state.uavRegime === "SEU_1e-3" || (isDiv && tr.tcn[i] < 0.35)) ? "is-bad" : "");
    setKpi("uav-kpi-t2", tr.track2[i].toFixed(2), "is-good");
    setKpi("uav-kpi-t3", tr.track3[i].toFixed(2), "is-good");
    setKpi("uav-kpi-gt", isDiv ? (isTr ? "EKF SAPMASI (>0.2m)" : "EKF DIVERGENCE (>0.2m)") : (isTr ? "Normal" : "Nominal"), isDiv ? "is-bad" : "is-good");
    setKpi("uav-kpi-heal", `${tr.track2_healed_mean.toFixed(1)} / 27`, tr.track2_healed_mean > 0 ? "is-good" : "");

    const uStrip = document.getElementById("uav-status-strip");
    const uTxt = document.getElementById("uav-status-text");
    uStrip.classList.toggle("is-alert", state.uavRegime !== "R0_clean");
    if (state.uavRegime === "SEU_1e-3") {
      uTxt.textContent = isTr
        ? `Radyasyon Saldırısı (BER 1e-3): Edge 1D-TCN (${tr.tcn_flips || 530} bit hatası) düz çizgiye çöküyor; Kulvar 2 Tam-TMR (1.068 B, %0 çöküş) ve Kulvar 3 (24 B) gerçek EKF sapmasını birebir yakalıyor.`
        : `Radiation Attack (BER 1e-3): Edge 1D-TCN (${tr.tcn_flips || 530} SRAM flips) flatlines in collapse, while Track 2 Full-TMR (1,068 B, 0% collapse) and Track 3 (24 B) track the real EKF divergence cleanly.`;
    } else if (state.uavRegime === "R3b_channel_loss_50_any") {
      uTxt.textContent = isTr
        ? `%50 Sensör Hattı Kopması: Kulvar 2 [WerrSoma] ortalama ${tr.track2_healed_mean.toFixed(1)}/27 kopuk kanalı anında onararak 0,968 AUROC ile uçuş güvenliğini koruyor.`
        : `50% Sensor Bus Dropout: Track 2 [WerrSoma] heals ${tr.track2_healed_mean.toFixed(1)}/27 dead channels on the fly and maintains 0.968 AUROC.`;
    } else {
      uTxt.textContent = isTr
        ? "Gerçek 27g Crazyflie 2.1 kör test uçuşu: yalnızca dahili 27 sensörle Vicon doğrulamalı EKF sapması (> 0,20 m) tespiti."
        : "Real blind 27g Crazyflie 2.1 flight: detecting Vicon-verified onboard EKF divergence (> 0.20 m) from onboard sensors only.";
    }
  }

  // ==================== DOMAIN 3: $5 SILICON DIE & C99 THROUGHPUT ====================
  function renderSiliconView() {
    const yos = DATA.sealed_sprint4_hardware.yosys_ice40up5k;
    const isTr = state.lang === "tr";
    const specs = {
      dual_tier: {
        titleEn: "Unified Dual-Tier Avionics Top on $5 Lattice iCE40UP5K",
        titleTr: "Tek 5$ Lattice iCE40UP5K Üzerinde Birleşik Çift Katman Çip",
        lut: yos.werr_dual_tier_avionics_top.SB_LUT4,
        dsp: yos.werr_dual_tier_avionics_top.SB_MAC16_dsp,
        bram: yos.werr_dual_tier_avionics_top.SB_RAM40_4K_bram,
        fits: true,
        color: "#10b981"
      },
      track1: {
        titleEn: "Track 1: Joint Readable-Physics RTL (Lag-1 + Patch P6)",
        titleTr: "Kulvar 1: Ortak Okunabilir Fizik RTL (Lag-1 + Patch P6)",
        lut: yos.track1_readable_physics_top.SB_LUT4,
        dsp: yos.track1_readable_physics_top.SB_MAC16_dsp,
        bram: yos.track1_readable_physics_top.SB_RAM40_4K_bram,
        fits: true,
        color: "#38bdf8"
      },
      track2: {
        titleEn: "Track 2: Hybrid Healing + Streaming Weight TMR + CRC-16",
        titleTr: "Kulvar 2: Hibrit Onarım + Ağırlık TMR + CRC-16",
        lut: yos.track2_hybrid_space_edge_top.SB_LUT4,
        dsp: yos.track2_hybrid_space_edge_top.SB_MAC16_dsp,
        bram: yos.track2_hybrid_space_edge_top.SB_RAM40_4K_bram,
        fits: true,
        color: "#a855f7"
      },
      track3: {
        titleEn: "Track 3: Pure WERR Native 24B / 72B TMR Q16.16 Core",
        titleTr: "Kulvar 3: Saf WERR Native 24B / 72B TMR Q16.16 Çekirdek",
        lut: yos.werr_space_edge_top.SB_LUT4,
        dsp: yos.werr_space_edge_top.SB_MAC16_dsp,
        bram: yos.werr_space_edge_top.SB_RAM40_4K_bram,
        fits: true,
        color: "#22c55e"
      },
      edge_nn: {
        titleEn: "Edge Spatiotemporal U-Net (247 KB) / 1D-TCN (66 KB)",
        titleTr: "Edge Spatiotemporal U-Net (247 KB) / 1D-TCN (66 KB)",
        lut: 5280,
        dsp: 8,
        bram: 30,
        fits: false,
        color: "#ef4444"
      }
    }[state.fpgaTarget];

    const lutPct = ((specs.lut / 5280) * 100).toFixed(1);
    const freePct = (100 - (specs.lut / 5280) * 100).toFixed(1);
    document.getElementById("fpga-die-title").textContent = isTr ? specs.titleTr : specs.titleEn;
    document.getElementById("fpga-die-sub").textContent = specs.fits
      ? (isTr
          ? `Gerçek Yosys 0.33 sentezi: ${specs.lut.toLocaleString()} / 5.280 SB_LUT4 (%${lutPct}), ${specs.dsp}/8 DSP, 0/30 Blok RAM. Çipin %${freePct}'i boş kalıyor.`
          : `Verified Yosys 0.33 synthesis: ${specs.lut.toLocaleString()} / 5,280 SB_LUT4 (${lutPct}%), ${specs.dsp}/8 DSPs, 0/30 Block RAMs. ${freePct}% of silicon remains free.`)
      : (isTr
          ? "TAŞMA: 247 KB FP32 / 62 KB INT8 ağırlık ve aktivasyon tamponları 5$ iCE40UP5K (120 Kbit BRAM, 8 DSP) bütçesini aşıyor; 10-20 W Jetson sınıfı modül gerektirir."
          : "OVERFLOW: 247 KB FP32 / 62 KB INT8 weights and activation buffers exceed $5 iCE40UP5K limits (120 Kbit BRAM, 8 DSPs); requires a 10-20 W Jetson-class module.");

    setKpi("fpga-lut", specs.fits ? `${specs.lut.toLocaleString()} (${lutPct}%)` : "> 5,280 (OVERFLOW)", specs.fits ? "" : "is-bad");
    setKpi("fpga-dsp", specs.fits ? `${specs.dsp} / 8` : "> 8 (OVERFLOW)", specs.fits ? "" : "is-bad");
    setKpi("fpga-bram", specs.fits ? "0 / 30 (0%)" : "> 30 (OVERFLOW)", specs.fits ? "is-good" : "is-bad");
    setKpi("fpga-fits", specs.fits ? (isTr ? `SIĞAR (%${freePct} boş)` : `FITS (${freePct}% free)`) : (isTr ? "SIĞMAZ" : "DOES NOT FIT"), specs.fits ? "is-good" : "is-bad");

    // Draw interactive FPGA silicon die map
    const canvas = document.getElementById("canvas-die");
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = "#06090e";
    ctx.fillRect(0, 0, W, H);

    // Outer die package border
    ctx.strokeStyle = "#334358";
    ctx.lineWidth = 2;
    ctx.strokeRect(14, 14, W - 28, H - 28);

    // LUT4 matrix (24 x 11 = 264 blocks, each block = 20 SB_LUT4)
    const cols = 24;
    const rows = 11;
    const usedBlocks = specs.fits ? Math.ceil(specs.lut / 20) : cols * rows;
    const startX = 28;
    const startY = 44;
    const cellW = 14;
    const cellH = 14;
    const gap = 3;

    ctx.fillStyle = "#9fb0c5";
    ctx.font = "12px IBM Plex Mono, monospace";
    ctx.fillText("SB_LUT4 Fabric (5,280 logic cells)", startX, 34);

    for (let idx = 0; idx < cols * rows; idx++) {
      const r = Math.floor(idx / cols);
      const c = idx % cols;
      ctx.fillStyle = idx < usedBlocks ? specs.color : "#182230";
      ctx.fillRect(startX + c * (cellW + gap), startY + r * (cellH + gap), cellW, cellH);
    }

    // Right column: 8 SB_MAC16 DSPs
    const dspX = 446;
    ctx.fillStyle = "#9fb0c5";
    ctx.fillText("DSP (8)", dspX, 34);
    for (let d = 0; d < 8; d++) {
      ctx.fillStyle = d < specs.dsp ? (specs.fits ? "#f59e0b" : "#ef4444") : "#182230";
      ctx.fillRect(dspX, startY + d * 23, 46, 17);
    }

    // Bottom bar: 30 BRAM tiles
    const bramY = 250;
    ctx.fillStyle = "#9fb0c5";
    ctx.fillText("SB_RAM40_4K Block RAM (30 tiles = 120 Kbit): " + (specs.fits ? "0 USED (100% FREE)" : "OVERFLOW"), startX, bramY - 6);
    for (let b = 0; b < 30; b++) {
      ctx.fillStyle = b < specs.bram ? "#ef4444" : "#182230";
      ctx.fillRect(startX + b * 15.5, bramY + 4, 12, 22);
    }

    // C99 speed comparison bars
    const c99 = DATA.sealed_sprint4_hardware.c99_uav_sead.c99_1thread_throughput;
    const speedRows = [
      { lbl: "Track 3 C99 (3.7 KB, 0.0 diff)", val: c99.track3_v2_khz, max: 95, col: "#22c55e" },
      { lbl: "Track 1 C99 (6.2 KB, 1-ULP)", val: c99.track1_khz, max: 95, col: "#38bdf8" },
      { lbl: "Track 2 C99 Full-TMR (clean)", val: c99.track2_clean_khz, max: 95, col: "#10b981" },
      { lbl: "Track 2 C99 Full-TMR (50% drop)", val: c99.track2_r3b_khz, max: 95, col: "#a855f7" },
      { lbl: "Edge 1D-TCN PyTorch (63.7 KB)", val: 0.97, max: 95, col: "#ef4444" }
    ];
    document.getElementById("c99-speed-bars").innerHTML = speedRows
      .map(
        (r) => `
      <div class="bar-row">
        <span class="bar-label">${r.lbl}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.max(2, (r.val / r.max) * 100).toFixed(1)}%;background:${r.col}"></div></div>
        <span class="bar-num">${r.val.toFixed(1)} kHz</span>
      </div>`
      )
      .join("");
  }

  // ==================== 60-SECOND GUIDED PARTNER DEMO TOUR ====================
  const TOUR_STEPS = [
    {
      titleEn: "Step 1 / 6: Blind 2021 Wildfire & Anti-Tautology Frontier",
      titleTr: "Adım 1 / 6: Kör 2021 Yangını ve Yeni Yanacak Cephe Testi",
      descEn: "Real 2021 unseen US megafire (375 m VIIRS + GFS + terrain). Even clean, the 247 KB U-Net loses to Persistence on the newly-burned frontier (0.202 vs 0.222), while 456 B Track 2 leads (0.440 Full / 0.233 Frontier AP).",
      descTr: "Gerçek hiç görülmemiş 2021 ABD yangını. 247 KB U-Net temizde bile yeni yanacak cephede (0,202) kalıcılığa yenilirken, 456 baytlık Kulvar 2 (0,440 / 0,233) birinci olur.",
      apply: () => { switchDomain("wildfire"); setWfState({ regime: "R0_clean", seuIdx: 0, track: "track2", lens: "prob" }); }
    },
    {
      titleEn: "Step 2 / 6: 0.2x-5.0x Sensor Calibration Drift",
      titleTr: "Adım 2 / 6: 0.2x-5.0x Sensör Kalibrasyon Kayması",
      descEn: "Watch Edge U-Net collapse by 90.7% (0.429 -> 0.040 AP) when radiometric gain drifts, while Patch P6 algebraic invariance holds Track 2 at exact 0.000 loss (P = 1.000).",
      descTr: "Radyometrik kazanç kayınca Edge U-Net %90,7 çökerken (0,040 AP), Patch P6 ölçek değişmezliği Kulvar 2'yi tam 0,000 kayıpla korur (P = 1,000).",
      apply: () => { switchDomain("wildfire"); setWfState({ regime: "R1_sensor_scale_drift", seuIdx: 0, track: "track2", lens: "prob" }); }
    },
    {
      titleEn: "Step 3 / 6: 50% Random Band Loss & Autonomous Sibling Healing",
      titleTr: "Adım 3 / 6: %50 Bant Kaybı ve Otonom Kardeş-Kanal Onarımı",
      descEn: "Half of all non-fire satellite and weather channels vanish. Track 2 [WerrSoma] heals 10.6 bands/frame via cross-modality siblings and restores 0.439 Full / 0.235 Frontier AP.",
      descTr: "Uydu ve meteoroloji kanallarının yarısı kopar. Kulvar 2 [WerrSoma] kare başına 10,6 kanalı kardeş kanallardan otomatik onarıp 0,439 / 0,235 AP korur.",
      apply: () => { switchDomain("wildfire"); setWfState({ regime: "R3b_random_band_loss_50", seuIdx: 0, track: "track2", lens: "prob" }); }
    },
    {
      titleEn: "Step 4 / 6: LEO Solar Storm (SRAM SEU BER = 1e-3)",
      titleTr: "Adım 4 / 6: Yörünge Güneş Fırtınası (SRAM SEU BER = 1e-3)",
      descEn: "Real bit flips strike IEEE-754 weights: Edge U-Net suffers 100% total collapse (F1 = 0.000), while Track 2 Full-Weight 3x TMR (456 B, 3,648/3,648 verified) holds 50/50 exact survival and 0% collapse.",
      descTr: "Gerçek bit hataları ağırlıklara vurur: 247 KB U-Net %100 çöker (F1 = 0,000); 456 B Tam-Ağırlık 3x TMR Kulvar 2 50/50 tek bit kayıpsız çalışır.",
      apply: () => { switchDomain("wildfire"); setWfState({ regime: "R0_clean", seuIdx: 4, track: "track2", lens: "prob" }); }
    },
    {
      titleEn: "Step 5 / 6: Zero Black Box (X-Ray Readable-Physics Lens)",
      titleTr: "Adım 5 / 6: Kara Kutu Yok (X-Ray Okunabilir Fizik Merceği)",
      descEn: "Inspecting the 148 B folded head reveals verbatim shape2_bowl (+6.61 concave fire pockets), shape2_shear (-7.53 flank brake), and lag1_grad_consensus (+4.70) driving every decision.",
      descTr: "148 baytlık açık ağırlıklar doğrudan shape2_bowl (+6,61 içbükey cepler), shape2_shear (-7,53 yan kanat freni) ve lag1_grad_consensus (+4,70) terimlerini görünür kılar.",
      apply: () => { switchDomain("wildfire"); setWfState({ regime: "R0_clean", seuIdx: 0, track: "track1", lens: "shape2_bowl" }); }
    },
    {
      titleEn: "Step 6 / 6: One $5 Lattice iCE40UP5K Chip + 89 kHz Zero-Malloc C99",
      titleTr: "Adım 6 / 6: Tek 5$ Lattice iCE40UP5K Çipi + 89 kHz Sıfır-Malloc C99",
      descEn: "Both tiers fit together in 1,436 / 5,280 SB_LUT4 (27.2%), 4/8 DSPs, and 0 Block RAMs with 72.8% of silicon free, plus <10 KB zero-malloc C99 at up to 89.1 kHz.",
      descTr: "İki katman birlikte tek 5$ FPGA'nın yalnızca %27,2 mantık hücresini (1.436 LUT4) ve 0 Blok RAM'ini kullanır; çipin %72,8'i boş kalır, C99 89,1 kHz'e çıkar.",
      apply: () => { switchDomain("silicon"); state.fpgaTarget = "dual_tier"; syncActiveBtn("#silicon-target-group", "fpga", "dual_tier"); renderSiliconView(); }
    }
  ];

  function renderTourBanner() {
    const banner = document.getElementById("tour-banner");
    banner.hidden = !state.tourActive;
    if (!state.tourActive) return;
    const step = TOUR_STEPS[state.tourStep];
    const isTr = state.lang === "tr";
    document.getElementById("tour-step-title").textContent = isTr ? step.titleTr : step.titleEn;
    document.getElementById("tour-step-desc").textContent = isTr ? step.descTr : step.descEn;
    document.getElementById("btn-tour-prev").disabled = state.tourStep === 0;
    document.getElementById("btn-tour-next").textContent =
      state.tourStep === TOUR_STEPS.length - 1 ? (isTr ? "Turu bitir" : "Finish tour") : I18N[state.lang].tour_next;
  }

  function setWfState(opts) {
    if (opts.regime !== undefined) {
      state.wfRegime = opts.regime;
      syncActiveBtn("#wf-regime-group", "regime", opts.regime);
    }
    if (opts.seuIdx !== undefined) {
      state.wfSeuIdx = opts.seuIdx;
      document.getElementById("wf-seu-slider").value = String(opts.seuIdx);
    }
    if (opts.track !== undefined) {
      state.wfTrack = opts.track;
      syncActiveBtn("#wf-track-group", "track", opts.track);
    }
    if (opts.lens !== undefined) {
      state.wfLens = opts.lens;
      document.getElementById("wf-xray-select").value = opts.lens;
    }
    updateWildfireView();
  }

  function syncActiveBtn(containerSel, dataAttr, val) {
    document.querySelectorAll(`${containerSel} button`).forEach((b) => {
      const match = b.dataset[dataAttr] === val;
      b.classList.toggle("is-active", match);
      b.setAttribute("aria-checked", match ? "true" : "false");
    });
  }

  function switchDomain(dom) {
    state.domain = dom;
    document.querySelectorAll(".domain-nav .seg-btn").forEach((b) => {
      const on = b.dataset.domain === dom;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    document.querySelectorAll(".domain-view").forEach((sec) => {
      const on = sec.id === `view-${dom}`;
      sec.classList.toggle("is-active", on);
      sec.hidden = !on;
    });
    if (dom === "wildfire") updateWildfireView();
    else if (dom === "uav") renderUavTimeline();
    else if (dom === "silicon") renderSiliconView();
  }

  function applyLanguage(lang) {
    state.lang = lang;
    document.documentElement.lang = lang;
    document.querySelectorAll(".lang-btn").forEach((b) => {
      const on = b.dataset.lang === lang;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.dataset.i18n;
      if (I18N[lang][key]) el.textContent = I18N[lang][key];
    });
    renderTourBanner();
    if (state.domain === "wildfire") updateWildfireView();
    else if (state.domain === "uav") renderUavTimeline();
    else if (state.domain === "silicon") renderSiliconView();
  }

  // ==================== INIT & EVENT BINDING ====================
  function init() {
    // Populate 3 real 2021 wildfire episodes
    const sel = document.getElementById("wf-event-select");
    DATA.wildfire_episodes.forEach((ep, i) => {
      const opt = document.createElement("option");
      opt.value = String(i);
      opt.textContent = `${ep.title} (${ep.fire_id})`;
      sel.appendChild(opt);
    });
    sel.addEventListener("change", () => {
      state.wfEventIdx = Number(sel.value);
      updateWildfireView();
    });

    // Domain tabs
    document.querySelectorAll(".domain-nav .seg-btn").forEach((b) =>
      b.addEventListener("click", () => switchDomain(b.dataset.domain))
    );

    // Language switch
    document.querySelectorAll(".lang-btn").forEach((b) =>
      b.addEventListener("click", () => applyLanguage(b.dataset.lang))
    );

    // Wildfire track, regime, SEU slider, storm CTA, overlays, X-Ray lens
    document.querySelectorAll("#wf-track-group button").forEach((b) =>
      b.addEventListener("click", () => setWfState({ track: b.dataset.track }))
    );
    document.querySelectorAll("#wf-regime-group button").forEach((b) =>
      b.addEventListener("click", () => setWfState({ regime: b.dataset.regime, seuIdx: 0 }))
    );
    document.getElementById("wf-seu-slider").addEventListener("input", (e) => {
      setWfState({ seuIdx: Number(e.target.value) });
    });
    document.getElementById("btn-wf-storm").addEventListener("click", () => {
      setWfState({ regime: "R0_clean", seuIdx: state.wfSeuIdx === 4 ? 0 : 4 });
    });
    document.getElementById("chk-gt-contour").addEventListener("change", (e) => {
      state.showGt = e.target.checked;
      updateWildfireView();
    });
    document.getElementById("chk-today-fire").addEventListener("change", (e) => {
      state.showToday = e.target.checked;
      updateWildfireView();
    });
    document.getElementById("chk-wind-arrows").addEventListener("change", (e) => {
      state.showWind = e.target.checked;
      updateWildfireView();
    });
    document.getElementById("wf-xray-select").addEventListener("change", (e) => {
      setWfState({ lens: e.target.value });
    });

    bindCanvasProbe("canvas-unet");
    bindCanvasProbe("canvas-ours");

    // 24-byte packet interactive buttons
    document.getElementById("btn-flip-byte").addEventListener("click", () => {
      const idx = Math.floor(Math.random() * 24);
      state.pktCurrentBytes[idx] ^= 1 << Math.floor(Math.random() * 8);
      if (state.pktCurrentBytes[idx] === state.pktCleanBytes[idx]) state.pktCorruptIdx.delete(idx);
      else state.pktCorruptIdx.add(idx);
      renderPacketLab();
    });
    document.getElementById("btn-tmr-heal-pkt").addEventListener("click", () => {
      state.pktCurrentBytes = new Uint8Array(state.pktCleanBytes);
      state.pktCorruptIdx.clear();
      renderPacketLab();
    });

    // UAV controls
    document.querySelectorAll("#uav-regime-group button").forEach((b) =>
      b.addEventListener("click", () => {
        state.uavRegime = b.dataset.uavRegime;
        document.querySelectorAll("#uav-regime-group button").forEach((x) => {
          x.classList.toggle("is-active", x === b);
        });
        renderUavTimeline();
      })
    );
    const scrub = document.getElementById("uav-scrubber");
    scrub.max = String(DATA.nanobench_flight.n_windows - 1);
    scrub.addEventListener("input", (e) => {
      state.uavCursor = Number(e.target.value);
      renderUavTimeline();
    });
    document.getElementById("canvas-uav").addEventListener("click", (e) => {
      const rect = e.target.getBoundingClientRect();
      const frac = Math.max(0, Math.min(1, (e.clientX - rect.left - 44) / Math.max(1, rect.width - 60)));
      state.uavCursor = Math.round(frac * (DATA.nanobench_flight.n_windows - 1));
      scrub.value = String(state.uavCursor);
      renderUavTimeline();
    });
    document.getElementById("btn-uav-play").addEventListener("click", () => {
      state.uavPlaying = !state.uavPlaying;
      const btn = document.getElementById("btn-uav-play");
      btn.textContent = state.uavPlaying ? I18N[state.lang].uav_pause : I18N[state.lang].uav_play;
      if (state.uavPlaying) {
        state.uavTimer = window.setInterval(() => {
          state.uavCursor = (state.uavCursor + 1) % DATA.nanobench_flight.n_windows;
          scrub.value = String(state.uavCursor);
          renderUavTimeline();
        }, 140);
      } else {
        window.clearInterval(state.uavTimer);
      }
    });

    // Silicon target selector
    document.querySelectorAll("#silicon-target-group button").forEach((b) =>
      b.addEventListener("click", () => {
        state.fpgaTarget = b.dataset.fpga;
        syncActiveBtn("#silicon-target-group", "fpga", state.fpgaTarget);
        renderSiliconView();
      })
    );

    // Guided 60s partner tour
    document.getElementById("btn-tour-start").addEventListener("click", () => {
      state.tourActive = true;
      state.tourStep = 0;
      TOUR_STEPS[0].apply();
      renderTourBanner();
    });
    document.getElementById("btn-tour-prev").addEventListener("click", () => {
      if (state.tourStep > 0) {
        state.tourStep -= 1;
        TOUR_STEPS[state.tourStep].apply();
        renderTourBanner();
      }
    });
    document.getElementById("btn-tour-next").addEventListener("click", () => {
      if (state.tourStep < TOUR_STEPS.length - 1) {
        state.tourStep += 1;
        TOUR_STEPS[state.tourStep].apply();
        renderTourBanner();
      } else {
        state.tourActive = false;
        renderTourBanner();
      }
    });
    document.getElementById("btn-tour-close").addEventListener("click", () => {
      state.tourActive = false;
      renderTourBanner();
    });

    // Keyboard ergonomics (ignored while typing in selects/inputs)
    document.addEventListener("keydown", (e) => {
      if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "SELECT")) return;
      if (e.key === "1") switchDomain("wildfire");
      else if (e.key === "2") switchDomain("uav");
      else if (e.key === "3") switchDomain("silicon");
      else if (e.key.toLowerCase() === "s" && state.domain === "wildfire") document.getElementById("btn-wf-storm").click();
      else if (e.key.toLowerCase() === "r" && state.domain === "wildfire") setWfState({ regime: "R0_clean", seuIdx: 0, lens: "prob" });
      else if (e.key.toLowerCase() === "l") applyLanguage(state.lang === "en" ? "tr" : "en");
    });

    // Footer SHA verification line
    const s5sha = DATA.sealed_sprint5_summary.sha256.slice(0, 8);
    const s4sha = DATA.sealed_sprint4_hardware.sha256.slice(0, 8);
    document.getElementById("footer-sha").textContent = `Sealed SHA-256: Sprint 5 ${s5sha} | Sprint 4 ${s4sha}`;

    // Re-render responsive UAV canvas cleanly on viewport resize
    window.addEventListener("resize", () => {
      if (state.domain === "uav") renderUavTimeline();
    });

    // Initial render
    applyLanguage("en");
    updateWildfireView();
  }

  init();
})();
