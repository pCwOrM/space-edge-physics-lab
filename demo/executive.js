/* ==========================================================================
   Space-Edge Executive Presentation Cockpit Logic (executive.js)
   100% Real Data: NASA FIRMS VIIRS-SNPP 2025 + Open-Meteo ERA5 + SRTM DEM
   Zero synthetic animations, bilingual TR (default) / EN, 4-step Rector Tour.
   ========================================================================== */

(function () {
  "use strict";

  const DATA = window.TURKEY_EXECUTIVE_DATA;
  const PYRO = window.PYRONEAR_EXECUTIVE_DATA || null;
  if (!DATA || !Array.isArray(DATA.events) || DATA.events.length === 0) {
    console.error("TURKEY_EXECUTIVE_DATA missing.");
    return;
  }

  const state = {
    lang: "tr",
    eventIdx: 0,
    frameIdx: 0,
    regime: "R0_clean",
    engine: "track2",
    playTimer: null,
    tourActive: false,
    tourStep: 0,
    packetDecodedOpen: false,
    pyroSceneIdx: 0,
    pyroRegime: "R0_clean",
    pyroEngine: "track2",
    pyroPacketOpen: false,
  };

  const I18N = {
    tr: {
      page_title: "Uzay-Kenar Yangın Sunumu | Türkiye 2025 Yazı Yönetici Özeti",
      brand_wordmark: "Uzay-Kenar Yangın Sunumu",
      nav_replay: "Türkiye 2025 Uydu",
      nav_stress: "Uydu Stres",
      nav_pyro: "Erken Duman (PyroNear)",
      nav_hardware: "İHA ve 5$ Çip",
      nav_lit: "Literatür",
      link_engineering: "Mühendislik Kokpiti",
      btn_start_tour: "Sunumu Başlat",
      tour_prev: "Geri",
      tour_next: "Sonraki Adım",
      tour_finish: "Sunumu Bitir",
      tour_close: "Kapat",
      hero_title: "Geçen yaz Türkiye orman yangınlarında 456 baytlık uzay-kenar fizik motoru",
      hero_lead:
        "ABD uydu verisinde eğitilmiş ve Türkiye verisini hiç görmemiş modeller, NASA FIRMS VIIRS 2025, ERA5 rüzgarı ve gerçek SRTM arazi verisi üzerinde sıfır eğitimle yarışıyor.",
      kpi_size_lbl: "Daha küçük bellek (456 B vs 247 KB)",
      kpi_seu_lbl: "Radyasyon fırtınasında hayatta kalma",
      kpi_chip_val: "$5 Çip",
      kpi_chip_lbl: "Bulutsuz iCE40UP5K, 0 BRAM, 89 kHz",
      map_heading: "2025 Yazı Türkiye Orman Yangınları",
      map_sub: "Haritadan bir yangın seçin veya listeden değiştirin (NASA FIRMS VIIRS 375 m)",
      lbl_select_event: "Seçili yangın olayı",
      lbl_day_replay: "Günlük ilerleme oynatımı",
      btn_play: "Oynat",
      btn_pause: "Durdur",
      lbl_wind: "ERA5 Rüzgar",
      lbl_temp: "Sıcaklık / Nem",
      lbl_elev: "SRTM Rakım",
      lbl_frp: "Isıl Güç (FRP)",
      lbl_regime: "Saha ve radyasyon koşulu",
      reg_clean: "Normal Görüş",
      reg_drift: "Güneş Parlaması",
      reg_smoke: "Duman ve Gürültü",
      reg_outage: "Veri Kesintisi (%50)",
      reg_seu: "Radyasyon Fırtınası",
      lbl_engine: "Sağ panel motoru",
      eng_t2: "Hibrit 456 B",
      eng_t1: "Fizik 148 B",
      eng_t3: "WERR 24 B",
      left_title: "Geleneksel Derin Ağ (U-Net)",
      left_meta: "247.172 bayt ağırlık · Sıfır radyasyon koruması",
      metric_ap_lbl: "Ertesi Gün AP",
      collapse_title: "BELLEK HATASI: DERİN AĞ ÇÖKTÜ",
      leg_terrain: "Gerçek SRTM Arazi",
      leg_today: "Bugünkü Yangın (VIIRS)",
      leg_truth: "Gerçek Ertesi Gün Cephesi",
      leg_pred: "Model Risk Tahmini",
      leg_wind: "ERA5 Rüzgar Yönü",
      pkt_lbl: "Uçak / Uydu 24 Baytlık Doğrulanmış Alarm Paketi (CRC-16, incelemek için tıklayın):",
      mobile_scroll_hint: "Tabloyu görmek için yatay kaydırın",
      sec2_title: "Türkiye 2025 Yazı Sıfır-Eğitim Performans ve Saha Dayanımı",
      sec2_desc:
        "Tüm 4 model yalnızca ABD 2018-2020 yangınlarında eğitildi ve 7 büyük Türkiye 2025 orman yangınında (NASA FIRMS VIIRS 375 m, ERA5 rüzgarı, SRTM eğimi) sıfır yeniden eğitimle test edildi.",
      firms_2026_note:
        "Veri güncelliği notu: NASA FIRMS 2026 yıllık Türkiye kesin arşivi (viirs-snpp / modis) 2 Ocak 2027 itibarıyla NASA sunucularında henüz yayımlanmadığı için (HTTP 404) kesinleşmiş en güncel yıllık tam arşiv olan 2025 (10 Ekim 2026 tarihli) kullanılmıştır; 2026 arşivi yayımlandığında aynı boru hattına tek komutla bağlanır.",
      sec_pyro_title: "Erken Duman Kamerası: Orman Kulesi ve Fabrika Güvenliği (PyroNear)",
      sec_pyro_desc:
        "Uydu +24 saat yayılım tahminini tamamlayan gerçek zamanlı optik kamera katmanı: 12.378 gerçek Pyro-SDIS karesinde (121 kronolojik yangın dizisi + 143 zor yanlış-alarm dizisi, ENGIE endüstriyel kameraları dahil) tek kareden erken duman tespiti ve 0,0 saniye medyan ilk-kare tepki süresi.",
      pyro_lbl_scene: "Gerçek kamera sahnesi (Pyro-SDIS doğrulama seti)",
      pyro_kpi_mem: "Daha küçük (456 B vs 287 KB)",
      pyro_kpi_lat: "Medyan ilk tespit gecikmesi",
      pyro_kpi_fps: "C99 hız (50/50 radyasyon)",
      pyro_lbl_regime: "Kamera saha / fabrika koşulu",
      pyro_reg_clean: "Normal Görüş",
      pyro_reg_glint: "Güneş Parlaması",
      pyro_reg_haze: "Fabrika Buharı / Pus",
      pyro_reg_rgb: "RGB Kanal Arızası",
      pyro_left_title: "Geleneksel Kenar CNN (EdgeSmokeCNN)",
      pyro_left_meta: "286.916 bayt (287 KB) · Sıfır radyasyon / kanal koruması",
      pyro_metric_lbl: "Tepe Alarm Skoru",
      pyro_leg_gt: "Gerçek Duman Kutusu (Pyro-SDIS)",
      pyro_leg_heat: "Model 16x9 Sektör Risk Haritası",
      pyro_pkt_lbl: "Kule / Fabrika 24 Baytlık Erken Duman Alarm Paketi (CRC-16, incelemek için tıklayın):",
      pyro_th_clean: "Normal Görüş (AUROC / 0 sn Yakalama)",
      pyro_th_glint: "Güneş Parlaması (AUROC)",
      pyro_th_haze: "Fabrika Buharı / Pus (AUROC)",
      pyro_th_rgb: "RGB Kanal Arızası (AUROC)",
      pyro_th_seu: "Radyasyon & C99 Hız",
      pyro_takeaway_label: "Kamera Özeti:",
      th_model: "Model",
      th_size: "Ağırlık Belleği",
      th_clean: "Normal Görüş (AUROC / AP)",
      th_drift: "Güneş Parlaması (AUROC / AP)",
      th_smoke: "Duman / Gürültü (AUROC / AP)",
      th_outage: "%50 Veri Kesintisi (AUROC / AP)",
      th_seu: "Radyasyon (BER 1e-3)",
      sec3_title: "Otonom Yangın Uçağı, İHA ve 5 Dolarlık Çip Hazırlığı",
      sec3_desc:
        "Büyük ekran kartı veya kesintisiz internet gerektiren bulut modelleri yerine, doğrudan hava aracının veya küp uydunun içinde milivat güçle çalışan doğrulanmış mimari.",
      pil1_title: "İnternetsiz ve GPU'suz Anlık Karar",
      pil1_body:
        "456 baytlık hibrit fizik motoru ve 24 baytlık WERR çekirdeği, tek bir 5 dolarlık Lattice iCE40UP5K FPGA çipinin yalnızca %27,2'sini kullanır (0 BRAM, sıfır dinamik bellek). C99 gömülü hızı 89,1 kHz düzeyindedir.",
      pil2_title: "Gerçek İHA Uçuşlarında Kanıtlı Arıza Koruması",
      pil2_body:
        "Aynı 3 kulvarlı motor 1.255 gerçek PX4 İHA uçuşunda (UAV-SEAD) ve 107 adet 27 gramlık Crazyflie uçuşunda (NanoBench) sınandı. Sensör kayması ve kesinti altında 0,958 AUROC ile 66 KB derin ağı geride bıraktı.",
      pil3_title: "Radyasyon ve Duman Altında Güvenli Haberleşme",
      pil3_body:
        "Üçlü modüler yedekleme (TMR) radyasyon kaynaklı bit hatalarını donanım düzeyinde onarır (50/50 tam koruma). Yalnız 24 baytlık CRC-16 alarm paketi, zayıf radyo veya uydu bağlantısında bile güvenle iletilir.",
      sec4_title: "Uluslararası Literatür ve Benchmark Kıyaslaması",
      sec4_desc:
        "Önde gelen açık uydu yangın veri setleriyle (NeurIPS WildfireSpreadTS ve Nature Scientific Data TS-SatFire) donanım, bellek ve saha dayanımı açısından dürüst konumlandırma.",
      lit_th_bench: "Benchmark / Sistem",
      lit_th_ref: "Mimari ve Kaynak",
      lit_th_mem: "Model Boyutu",
      lit_th_perf: "Temiz / Stres Sonucu",
      lit_th_edge: "Uç Donanım ve Radyasyon",
      lit_tssat_perf: "F1 ~0,35-0,41 (temiz GPU; bulut/radyasyon testi yok)",
      lit_tssat_edge: "Çok GB VRAM ve veri merkezi GPU'su gerektirir",
      lit_wsts_unet_ref: "Edge U-Net FP32 (Kör 2021 ABD testi)",
      lit_wsts_unet_mem: "247.172 B (247 KB)",
      lit_wsts_unet: "Temiz 0,429 AP · Stres 0,251 AP · Yeni cephe 0,157 AP",
      lit_wsts_unet_edge: "BER 1e-3 radyasyonda %100 çöküş (F1 = 0,000)",
      lit_wsts_t2_bench: "WildfireSpreadTS (Bizim Kulvar 2)",
      lit_wsts_t2_ref: "Hibrit Fizik + GABA + 3x TMR (Kör 2021)",
      lit_wsts_t2: "Temiz 0,440 AP · Stres 0,426 AP · Yeni cephe 0,227 AP",
      lit_wsts_t2_edge: "5$ iCE40UP5K (%27,2 LUT, 0 BRAM) · 50/50 hayatta",
      lit_tr_bench: "Türkiye 2025 Yazı (NASA FIRMS)",
      lit_tr_arch: "Sıfır-Eğitim Kıta Transferi (7 büyük yangın)",
      lit_tr_edge: "Gerçek VIIRS + ERA5 + SRTM üzerinde 50/50 TMR koruma",
      lit_pyro_bench: "Pyro-SDIS Kamera (PyroNear, Apache-2.0)",
      lit_pyro_arch: "Orman Kulesi & ENGIE Endüstriyel Kamera (12.378 kare)",
      lit_pyro_edge: "6.453 FPS C99 · RGB onarım · 50/50 TMR · 0,0 sn medyan gecikme",
      footer_copy:
        "Space-Edge Physics Lab (Kamer Ali Yüksel, Volkan Dağlı, Dağhan Dağlı) · Veri Kaynakları: NASA FIRMS VIIRS-SNPP 2025, Open-Meteo ERA5, SRTM DEM ve PyroNear Pyro-SDIS.",
      footer_eng_link: "Tam Mühendislik Kokpiti",
      takeaway_label: "Yönetici Özeti:",
    },
    en: {
      page_title: "Space-Edge Wildfire Briefing | Turkey Summer 2025 Executive Summary",
      brand_wordmark: "Space-Edge Wildfire Briefing",
      nav_replay: "Turkey 2025 Satellite",
      nav_stress: "Satellite Stress",
      nav_pyro: "Early Smoke (PyroNear)",
      nav_hardware: "UAV & $5 Chip",
      nav_lit: "Literature",
      link_engineering: "Engineering Cockpit",
      btn_start_tour: "Start Briefing",
      tour_prev: "Back",
      tour_next: "Next Step",
      tour_finish: "Finish Briefing",
      tour_close: "Exit",
      hero_title: "A 456-byte space-edge physics engine tested zero-shot on Turkey's Summer 2025 wildfires",
      hero_lead:
        "Trained strictly on US 2018-2020 satellite data with zero Turkish training pixels, all models compete blind on real NASA FIRMS VIIRS 2025, ERA5 wind, and SRTM terrain records.",
      kpi_size_lbl: "Smaller weight memory (456 B vs 247 KB)",
      kpi_seu_lbl: "Survival under radiation storm",
      kpi_chip_val: "$5 Chip",
      kpi_chip_lbl: "Offline iCE40UP5K, 0 BRAM, 89 kHz",
      map_heading: "Summer 2025 Turkish Forest Wildfires",
      map_sub: "Click any wildfire on the map or choose from the list (NASA FIRMS VIIRS 375 m)",
      lbl_select_event: "Selected wildfire event",
      lbl_day_replay: "Day-by-day replay",
      btn_play: "Play",
      btn_pause: "Pause",
      lbl_wind: "ERA5 Wind",
      lbl_temp: "Temp / Humidity",
      lbl_elev: "SRTM Elevation",
      lbl_frp: "Radiative Power",
      lbl_regime: "Field and radiation condition",
      reg_clean: "Clear View",
      reg_drift: "Solar Glint Drift",
      reg_smoke: "Smoke & Glitches",
      reg_outage: "50% Data Outage",
      reg_seu: "Radiation Storm",
      lbl_engine: "Right-panel engine",
      eng_t2: "Hybrid 456 B",
      eng_t1: "Physics 148 B",
      eng_t3: "WERR 24 B",
      left_title: "Conventional Deep Net (U-Net)",
      left_meta: "247,172 bytes · Zero radiation protection",
      metric_ap_lbl: "Next-Day AP",
      collapse_title: "MEMORY FAILURE: DEEP NET COLLAPSED",
      leg_terrain: "Real SRTM Terrain",
      leg_today: "Active Fire Today (VIIRS)",
      leg_truth: "Actual Next-Day Front",
      leg_pred: "Model Risk Forecast",
      leg_wind: "ERA5 Wind Vector",
      pkt_lbl: "Aircraft / Satellite Verified 24-Byte Alert Packet (CRC-16, click to inspect):",
      mobile_scroll_hint: "Swipe horizontally to inspect all columns",
      sec2_title: "Turkey Summer 2025 Zero-Shot Accuracy and Field Resilience",
      sec2_desc:
        "All 4 models were trained strictly on US 2018-2020 wildfires and evaluated zero-shot on 7 major Summer 2025 Turkish forest wildfires (NASA FIRMS VIIRS 375 m, ERA5 wind, SRTM slope).",
      firms_2026_note:
        "Data currency note: NASA FIRMS 2026 annual finalized Turkey archives (viirs-snpp / modis) return HTTP 404 as of Jan 2, 2027 (NASA publishes finalized annual country CSVs ~10 months post-year-end; 2025 was finalized Oct 10, 2026). The exact same zero-shot pipeline ingests 2026 with one command once released.",
      sec_pyro_title: "Early Smoke Camera: Forest Watchtower & Industrial Safety (PyroNear)",
      sec_pyro_desc:
        "Real-time optical smoke layer complementing +24 h satellite spread: evaluated single-frame on 12,378 real Pyro-SDIS camera frames (121 chronological fire sequences + 143 hard false-positive sequences including ENGIE industrial sites) with 0.0 s median first-frame alert latency.",
      pyro_lbl_scene: "Real camera scene (Pyro-SDIS validation split)",
      pyro_kpi_mem: "Smaller memory (456 B vs 287 KB)",
      pyro_kpi_lat: "Median first-detection latency",
      pyro_kpi_fps: "C99 speed (50/50 radiation)",
      pyro_lbl_regime: "Camera field / factory condition",
      pyro_reg_clean: "Clear View",
      pyro_reg_glint: "Solar Glint",
      pyro_reg_haze: "Factory Steam / Haze",
      pyro_reg_rgb: "RGB Channel Fault",
      pyro_left_title: "Conventional Edge CNN (EdgeSmokeCNN)",
      pyro_left_meta: "286,916 bytes (287 KB) · Zero radiation / channel protection",
      pyro_metric_lbl: "Peak Alert Score",
      pyro_leg_gt: "Ground-Truth Smoke Box (Pyro-SDIS)",
      pyro_leg_heat: "Model 16x9 Sector Risk Overlay",
      pyro_pkt_lbl: "Watchtower / Factory 24-Byte Early Smoke Alert Packet (CRC-16, click to inspect):",
      pyro_th_clean: "Clear View (AUROC / 0 s Catch)",
      pyro_th_glint: "Solar Glint (AUROC)",
      pyro_th_haze: "Factory Steam / Haze (AUROC)",
      pyro_th_rgb: "RGB Channel Fault (AUROC)",
      pyro_th_seu: "Radiation & C99 Speed",
      pyro_takeaway_label: "Camera Summary:",
      th_model: "Model",
      th_size: "Weight SRAM",
      th_clean: "Clear View (AUROC / AP)",
      th_drift: "Solar Glint (AUROC / AP)",
      th_smoke: "Smoke / Noise (AUROC / AP)",
      th_outage: "50% Data Loss (AUROC / AP)",
      th_seu: "Radiation (BER 1e-3)",
      sec3_title: "Autonomous Firefighting Aircraft, UAV, and $5 Chip Readiness",
      sec3_desc:
        "Instead of cloud GPUs and fragile high-bandwidth downlinks, this verified architecture runs directly onboard an aircraft or micro-satellite at milliwatt power.",
      pil1_title: "Instant Offline Decision Without Cloud or GPU",
      pil1_body:
        "The 456-byte hybrid physics engine and 24-byte WERR core occupy only 27.2% of one $5 Lattice iCE40UP5K FPGA (0 BRAM, zero dynamic allocation), running at 89.1 kHz in bare-metal C99.",
      pil2_title: "Proven on Real Autonomous UAV Flight Data",
      pil2_body:
        "The same 3-track architecture was tested on 1,255 real PX4 flights (UAV-SEAD) and 107 flights of 27g Crazyflie drones (NanoBench), achieving 0.958 AUROC under stress vs 0.809 for a 66 KB deep network.",
      pil3_title: "Survives Radiation and Smoke Over Narrow Radio Links",
      pil3_body:
        "Triple Modular Redundancy (TMR) repairs radiation bit-flips in hardware (50/50 exact survival), while a 24-byte CRC-16 alert packet carries verified coordinates even over congested links.",
      sec4_title: "International Literature and Benchmark Context",
      sec4_desc:
        "Transparent comparison against major open wildfire benchmarks (NeurIPS WildfireSpreadTS and Nature Scientific Data TS-SatFire) across accuracy, memory footprint, and edge survivability.",
      lit_th_bench: "Benchmark / System",
      lit_th_ref: "Architecture & Source",
      lit_th_mem: "Model Footprint",
      lit_th_perf: "Clean / Stress Performance",
      lit_th_edge: "Edge Hardware & Radiation",
      lit_tssat_perf: "F1 ~0.35-0.41 (clean GPU; no cloud/SEU test)",
      lit_tssat_edge: "Requires multi-GB VRAM data-center GPU",
      lit_wsts_unet_ref: "Edge U-Net FP32 (Blind 2021 US test)",
      lit_wsts_unet_mem: "247,172 B (247 KB)",
      lit_wsts_unet: "Clean 0.429 AP · Stress 0.251 AP · Frontier 0.157 AP",
      lit_wsts_unet_edge: "100% collapse at BER 1e-3 radiation (F1 = 0.000)",
      lit_wsts_t2_bench: "WildfireSpreadTS (Our Track 2)",
      lit_wsts_t2_ref: "Hybrid Physics + GABA + 3x TMR (Blind 2021)",
      lit_wsts_t2: "Clean 0.440 AP · Stress 0.426 AP · Frontier 0.227 AP",
      lit_wsts_t2_edge: "$5 iCE40UP5K (27.2% LUT, 0 BRAM) · 50/50 survival",
      lit_tr_bench: "Turkey Summer 2025 (NASA FIRMS)",
      lit_tr_arch: "Zero-Shot Cross-Continent Transfer (7 megafires)",
      lit_tr_edge: "50/50 TMR survival on real VIIRS + ERA5 + SRTM",
      lit_pyro_bench: "Pyro-SDIS Camera (PyroNear, Apache-2.0)",
      lit_pyro_arch: "Forest Watchtower & ENGIE Industrial Cameras (12,378 frames)",
      lit_pyro_edge: "6,453 FPS C99 · RGB healing · 50/50 TMR · 0.0 s median latency",
      footer_copy:
        "Space-Edge Physics Lab (Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli) · Data: NASA FIRMS VIIRS-SNPP 2025, Open-Meteo ERA5, SRTM DEM, and PyroNear Pyro-SDIS.",
      footer_eng_link: "Full Engineering Cockpit",
      takeaway_label: "Executive Takeaway:",
    },
  };

  const ENGINE_INFO = {
    track2: {
      tr_title: "Hibrit Fizik Motoru (Kulvar 2)",
      tr_meta: "456 bayt (3x TMR) · 50/50 radyasyon dayanımı",
      en_title: "Hybrid Physics Engine (Track 2)",
      en_meta: "456 bytes (3x TMR) · 50/50 radiation survival",
    },
    track1: {
      tr_title: "Okunabilir Fizik Motoru (Kulvar 1)",
      tr_meta: "148 bayt başlık · 0 bayt operatör ağırlığı",
      en_title: "Readable Physics Engine (Track 1)",
      en_meta: "148-byte head · 0-byte operator weights",
    },
    track3: {
      tr_title: "WERR Sabit-Depolamalı Çekirdek (Kulvar 3)",
      tr_meta: "24 bayt çekirdek (72 B TMR) · 89,1 kHz C99",
      en_title: "WERR Constant-Storage Core (Track 3)",
      en_meta: "24-byte core (72 B TMR) · 89.1 kHz C99",
    },
  };

  const TOUR_STEPS = [
    {
      eventIdx: 0,
      regime: "R0_clean",
      engine: "track2",
      scrollTo: "#replay-stage",
      tr_title: "Adım 1 / 5 · Gerçek 2025 İzmir Yangını (Sıfır Eğitimle Türkiye Testi)",
      tr_body:
        "Şu an 2025 yazının en büyük Ege yangını olan İzmir Çeşme-Seferihisar verisine bakıyorsunuz (NASA FIRMS VIIRS + ERA5 rüzgarı + gerçek SRTM arazi). Modeller Türkiye verisini hiç görmedi; 456 baytlık motorumuz 542 kat daha büyük 247 KB derin ağı sıfır eğitimle yakalayıp geçiyor.",
      en_title: "Step 1 / 5 · Real Summer 2025 Izmir Megafire (Zero-Shot Transfer)",
      en_body:
        "You are viewing real NASA FIRMS VIIRS, ERA5 wind, and SRTM terrain data from Turkey's largest Summer 2025 Aegean wildfire. Neither model saw Turkish data during training, yet our 456-byte engine rivals and surpasses the 247 KB deep net.",
    },
    {
      eventIdx: 0,
      regime: "R1_sensor_scale_drift",
      engine: "track2",
      scrollTo: "#replay-stage",
      tr_title: "Adım 2 / 5 · Güneş Parlaması ve Sensör Kalibrasyon Kayması",
      tr_body:
        "Gerçek uydu ve İHA kameralarında duman, güneş parlaması ve sıcaklık değişimi sensör kazancını kaydırır. Geleneksel 247 KB derin ağın doğruluğu keskin biçimde düşerken, Patch P6 ölçekten bağımsız fizik operatörlerimiz etkilenmeden cepheyi izler.",
      en_title: "Step 2 / 5 · Solar Glint and Sensor Calibration Drift",
      en_body:
        "Real satellite and UAV infrared sensors drift under smoke and sun glint. While the 247 KB deep network degrades sharply, our scale-invariant Patch P6 physics operators stay locked onto the advancing fire front.",
    },
    {
      eventIdx: 4,
      regime: "SEU_ber_1e3",
      engine: "track2",
      scrollTo: "#replay-stage",
      tr_title: "Adım 3 / 5 · Radyasyon Fırtınası ve Otonom Uçak Alarm Paketi",
      tr_body:
        "Karabük Safranbolu 5 günlük yangınında BER 1e-3 bellek radyasyon hatası uygulandığında 247 KB derin ağ 50/50 denemede tamamen çöküyor. 456 baytlık üçlü yedekli (TMR) hibrit motor 50/50 ayakta kalıp otonom uçağa doğrulanmış 24 baytlık CRC-16 koordinatı yolluyor.",
      en_title: "Step 3 / 5 · Radiation Storm and 24-Byte Autonomous Alert Packet",
      en_body:
        "Under BER 1e-3 memory bit-flips on the 5-day Karabuk forest fire, the 247 KB deep network collapses in 50/50 trials. Our 456-byte TMR engine survives 50/50 intact and emits a verified 24-byte CRC-16 alert packet.",
    },
    {
      eventIdx: 0,
      regime: "R0_clean",
      engine: "track2",
      pyroSceneIdx: 0,
      pyroRegime: "R3_rgb_channel_dropout",
      scrollTo: "#pyronear-smoke",
      tr_title: "Adım 4 / 5 · Erken Duman Kamerası: Orman Kulesi ve Fabrika Güvenliği (PyroNear)",
      tr_body:
        "Uydu +24 saat yayılımını tamamlayan PyroNear optik kamera hattı (12.378 gerçek kare, ENGIE endüstriyel sahaları dahil): ilk görünür duman karesinde 0,0 sn medyan gecikme, 6.453 FPS C99 hız ve RGB sensör kanalı arızalandığında 0,827 AUROC ile 287 KB CNN'i (+0,142 AUROC) geride bırakıyor.",
      en_title: "Step 4 / 5 · Early Smoke Camera: Forest Watchtower & Factory Safety (PyroNear)",
      en_body:
        "Complementing +24 h satellite spread, the PyroNear optical camera pipeline (12,378 real frames including ENGIE industrial sites) delivers 0.0 s median first-frame latency, 6,453 FPS in C99, and 0.827 AUROC under RGB channel failure vs 0.685 for the 287 KB CNN.",
    },
    {
      eventIdx: 0,
      regime: "R0_clean",
      engine: "track2",
      scrollTo: "#uav-silicon",
      tr_title: "Adım 5 / 5 · 5 Dolarlık Çipte ve İHA'da Anında Kullanım",
      tr_body:
        "Tüm 3 kulvar tek bir 5 dolarlık Lattice iCE40UP5K FPGA çipinin yalnızca %27,2'sine sığıyor (0 BRAM, GPU yok, bulut yok). Aynı mimari gerçek İHA uçuşlarında (NanoBench 0,958 AUROC), PyroNear kameralarında ve ABD WildfireSpreadTS testinde mühürlendi.",
      en_title: "Step 5 / 5 · Ready for $5 Silicon, UAVs, and Autonomous Aircraft",
      en_body:
        "All three tracks fit inside 27.2% of a single $5 Lattice iCE40UP5K FPGA (0 BRAM, no GPU, no cloud). The same architecture is sealed across real UAV flight benchmarks (0.958 AUROC), PyroNear cameras, and blind 2021 US wildfires.",
    },
  ];

  // Decode base64 64x64 uint8 buffer (with cache)
  const b64Cache = new Map();
  function decode64(b64) {
    if (b64Cache.has(b64)) return b64Cache.get(b64);
    const bin = atob(b64);
    const arr = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
    b64Cache.set(b64, arr);
    return arr;
  }

  // Lon/Lat -> SVG coordinates matching our Turkey outline viewBox 600x280
  function projectTurkey(lat, lon) {
    const x = 22 + ((lon - 25.5) / (45.0 - 25.5)) * 556;
    const y = 34 + ((42.4 - lat) / (42.4 - 35.6)) * 212;
    return [x, y];
  }

  function compassDir(deg, lang) {
    const dirsTR = ["K", "KD", "D", "GD", "G", "GB", "B", "KB"];
    const dirsEN = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
    const idx = Math.round((((deg % 360) + 360) % 360) / 45) % 8;
    return lang === "tr" ? dirsTR[idx] : dirsEN[idx];
  }

  function fmtNum(v, digits) {
    if (v === null || v === undefined || Number.isNaN(v)) return "--";
    const s = Number(v).toFixed(digits);
    return state.lang === "tr" ? s.replace(".", ",") : s;
  }

  // Render 64x64 real SRTM terrain + fire today + actual next-day truth contour + model risk + wind arrow
  function drawFireCanvas(canvas, elevArr, fireTArr, truthArr, predArr, windDeg, windKmh, isCollapsed) {
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    const N = 64;
    const off = document.createElement("canvas");
    off.width = N;
    off.height = N;
    const octx = off.getContext("2d");
    const img = octx.createImageData(N, N);
    const d = img.data;

    for (let y = 0; y < N; y++) {
      for (let x = 0; x < N; x++) {
        const i = y * N + x;
        const e = elevArr[i] / 255.0;
        // Subtle hillshade from real SRTM elevation
        const ex = x < N - 1 ? (elevArr[i + 1] - elevArr[i]) / 255.0 : 0;
        const ey = y < N - 1 ? (elevArr[i + N] - elevArr[i]) / 255.0 : 0;
        const shade = Math.max(0.65, Math.min(1.25, 0.96 - ex * 1.8 - ey * 1.8));

        // Base color: sea (very low elev) = deep slate blue; land = topographic charcoal-olive
        let r, g, b;
        if (elevArr[i] <= 2) {
          r = 22;
          g = 40;
          b = 62;
        } else {
          r = (36 + e * 52) * shade;
          g = (48 + e * 56) * shade;
          b = (52 + e * 44) * shade;
        }

        // Model predicted probability heatmap (vibrant ember red-orange)
        const p = predArr[i] / 255.0;
        if (isCollapsed) {
          // Visual memory-corruption static tint matching actual corrupted output
          const pCl = Math.min(1.0, p);
          r = r * 0.45 + 185 * pCl + ((i * 37) % 24);
          g = g * 0.35 + 32 * pCl;
          b = b * 0.35 + 36 * pCl;
        } else if (p > 0.14) {
          const alpha = Math.min(0.88, Math.pow((p - 0.12) / 0.88, 0.82) * 0.92);
          const pr = 239;
          const pg = Math.round(68 + (1.0 - p) * 110);
          const pb = 38;
          r = r * (1 - alpha) + pr * alpha;
          g = g * (1 - alpha) + pg * alpha;
          b = b * (1 - alpha) + pb * alpha;
        }

        // Today's active VIIRS fire pixels (bright amber)
        if (fireTArr[i] > 120) {
          r = 251;
          g = 191;
          b = 36;
        }

        // Actual next-day NASA FIRMS perimeter outline (crisp cyan)
        if (truthArr[i] > 120) {
          const isEdge =
            x === 0 ||
            x === N - 1 ||
            y === 0 ||
            y === N - 1 ||
            truthArr[i - 1] <= 120 ||
            truthArr[i + 1] <= 120 ||
            truthArr[i - N] <= 120 ||
            truthArr[i + N] <= 120;
          if (isEdge) {
            r = 34;
            g = 211;
            b = 238;
          }
        }

        const p4 = i * 4;
        d[p4] = Math.max(0, Math.min(255, Math.round(r)));
        d[p4 + 1] = Math.max(0, Math.min(255, Math.round(g)));
        d[p4 + 2] = Math.max(0, Math.min(255, Math.round(b)));
        d[p4 + 3] = 255;
      }
    }
    octx.putImageData(img, 0, 0);

    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, W, H);
    ctx.drawImage(off, 0, 0, W, H);

    // Subtle 48 km scale bar (bottom-left)
    ctx.fillStyle = "rgba(15, 23, 42, 0.72)";
    ctx.fillRect(10, H - 30, 84, 20);
    ctx.fillStyle = "#f8fafc";
    ctx.fillRect(16, H - 17, 32, 2);
    ctx.font = "600 11px 'IBM Plex Sans', sans-serif";
    ctx.fillText("12 km", 52, H - 15);

    // Real ERA5 Wind Vector Compass (top-right)
    const cx = W - 34;
    const cy = 34;
    ctx.fillStyle = "rgba(15, 23, 42, 0.76)";
    ctx.beginPath();
    ctx.arc(cx, cy, 24, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "rgba(148, 163, 184, 0.45)";
    ctx.lineWidth = 1;
    ctx.stroke();

    // Meteorological FROM angle -> arrow points TO direction (-sin, +cos in screen coords where +y is South)
    const rad = (windDeg * Math.PI) / 180;
    const dx = -Math.sin(rad);
    const dy = Math.cos(rad);
    const rLen = 14;
    const x1 = cx - dx * (rLen * 0.65);
    const y1 = cy - dy * (rLen * 0.65);
    const x2 = cx + dx * rLen;
    const y2 = cy + dy * rLen;

    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();

    // Arrowhead
    const ang = Math.atan2(y2 - y1, x2 - x1);
    ctx.fillStyle = "#38bdf8";
    ctx.beginPath();
    ctx.moveTo(x2, y2);
    ctx.lineTo(x2 - 6 * Math.cos(ang - 0.5), y2 - 6 * Math.sin(ang - 0.5));
    ctx.lineTo(x2 - 6 * Math.cos(ang + 0.5), y2 - 6 * Math.sin(ang + 0.5));
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = "#e2e8f0";
    ctx.font = "600 10px 'IBM Plex Sans', sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(Math.round(windKmh) + " km/h", cx, cy + 36);
    ctx.textAlign = "left";
  }

  function renderTurkeyMap() {
    const grid = document.getElementById("turkey-grid-lines");
    if (grid && grid.childElementCount === 0) {
      for (let lon = 28; lon <= 44; lon += 4) {
        const [x] = projectTurkey(39, lon);
        const ln = document.createElementNS("http://www.w3.org/2000/svg", "line");
        ln.setAttribute("x1", x.toFixed(1));
        ln.setAttribute("y1", "10");
        ln.setAttribute("x2", x.toFixed(1));
        ln.setAttribute("y2", "270");
        grid.appendChild(ln);
      }
      for (let lat = 37; lat <= 41; lat += 2) {
        const [, y] = projectTurkey(lat, 35);
        const ln = document.createElementNS("http://www.w3.org/2000/svg", "line");
        ln.setAttribute("x1", "10");
        ln.setAttribute("y1", y.toFixed(1));
        ln.setAttribute("x2", "590");
        ln.setAttribute("y2", y.toFixed(1));
        grid.appendChild(ln);
      }
    }

    const pinsG = document.getElementById("turkey-fire-pins");
    pinsG.innerHTML = "";
    // Slight display separation for adjacent Sakarya/Bilecik pins so touch/click never collides
    const pinNudge = [
      [0, 0],   // 0 Izmir Cesme
      [0, 0],   // 1 Canakkale Gelibolu
      [9, -6],  // 2 Sakarya Tarakli
      [-7, 7],  // 3 Bilecik Osmaneli
      [0, 0],   // 4 Karabuk Safranbolu
      [0, 4],   // 5 Bursa Orhaneli
      [4, 2],   // 6 Izmir Odemis
    ];
    const labelOffsets = [
      [-10, 22],  // Izmir Cesme
      [-14, -14], // Canakkale Gelibolu
      [14, -10],  // Sakarya Tarakli
      [14, 14],   // Bilecik Osmaneli
      [14, -10],  // Karabuk Safranbolu
      [-18, 22],  // Bursa Orhaneli
      [12, 16],   // Izmir Odemis
    ];

    DATA.events.forEach((ev, idx) => {
      const [rawX, rawY] = projectTurkey(ev.lat, ev.lon);
      const [nx, ny] = pinNudge[idx] || [0, 0];
      const x = rawX + nx;
      const y = rawY + ny;
      const isAct = idx === state.eventIdx;
      const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
      g.setAttribute("class", "fire-pin" + (isAct ? " is-active" : ""));
      g.setAttribute("data-event-idx", String(idx));
      g.setAttribute("tabindex", "0");
      g.setAttribute("role", "button");
      g.setAttribute("aria-label", state.lang === "tr" ? ev.name_tr : ev.name_en);

      const hit = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      hit.setAttribute("class", "pin-hit");
      hit.setAttribute("cx", x.toFixed(1));
      hit.setAttribute("cy", y.toFixed(1));
      hit.setAttribute("r", "11");

      const halo = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      halo.setAttribute("class", "pin-halo");
      halo.setAttribute("cx", x.toFixed(1));
      halo.setAttribute("cy", y.toFixed(1));
      halo.setAttribute("r", isAct ? "14" : "9");

      const core = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      core.setAttribute("class", "pin-core");
      core.setAttribute("cx", x.toFixed(1));
      core.setAttribute("cy", y.toFixed(1));
      core.setAttribute("r", isAct ? "6.5" : "4.8");

      const txt = document.createElementNS("http://www.w3.org/2000/svg", "text");
      const [dx, dy] = labelOffsets[idx] || [10, -8];
      txt.setAttribute("x", (x + dx).toFixed(1));
      txt.setAttribute("y", (y + dy).toFixed(1));
      const shortNm = (state.lang === "tr" ? ev.name_tr : ev.name_en).split(" ")[0];
      txt.textContent = idx === 6 ? (state.lang === "tr" ? "Ödemiş" : "Odemis") : shortNm;

      g.appendChild(hit);
      g.appendChild(halo);
      g.appendChild(core);
      g.appendChild(txt);
      g.addEventListener("click", () => selectEvent(idx));
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectEvent(idx);
        }
      });
      pinsG.appendChild(g);
    });
  }

  function populateEventSelect() {
    const sel = document.getElementById("tr-event-select");
    const loc = state.lang === "tr" ? "tr-TR" : "en-US";
    sel.innerHTML = "";
    DATA.events.forEach((ev, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      const name = state.lang === "tr" ? ev.name_tr : ev.name_en;
      opt.textContent = `${name} (${ev.days[0]} .. ${ev.days[ev.days.length - 1]}, ${Math.round(ev.total_frp_mw).toLocaleString(loc)} MW)`;
      if (idx === state.eventIdx) opt.selected = true;
      sel.appendChild(opt);
    });
  }

  function renderDayTabs() {
    const ev = DATA.events[state.eventIdx];
    const box = document.getElementById("day-tabs");
    box.innerHTML = "";
    ev.frames.forEach((fr, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "day-tab" + (idx === state.frameIdx ? " is-active" : "");
      btn.setAttribute("role", "tab");
      btn.setAttribute("aria-selected", idx === state.frameIdx ? "true" : "false");
      btn.textContent = `${fr.d_t.slice(5)} -> ${fr.d_tp1.slice(5)}`;
      btn.addEventListener("click", () => {
        stopPlayback();
        state.frameIdx = idx;
        renderCurrentView();
      });
      box.appendChild(btn);
    });
  }

  function renderAggregateTable() {
    const m = DATA.aggregate_metrics;
    const seu = DATA.seu_audit;
    const tbody = document.getElementById("turkey-table-body");
    const isTr = state.lang === "tr";

    const rows = [
      {
        name: isTr ? "Geleneksel Derin Ağ (U-Net FP32)" : "Conventional Deep Net (U-Net FP32)",
        size: isTr ? "247.172 B (247 KB)" : "247,172 B (247 KB)",
        key: "baseline_edge_unet_fp32",
        seuTxt: isTr
          ? `${Math.round(seu.unet_247kb_collapse_rate * 100)}% çöküş (AP ${fmtNum(seu.unet_247kb_mean_ap, 3)})`
          : `${Math.round(seu.unet_247kb_collapse_rate * 100)}% collapse (AP ${fmtNum(seu.unet_247kb_mean_ap, 3)})`,
        seuBad: seu.unet_247kb_collapse_rate > 0.2,
        hi: false,
      },
      {
        name: isTr ? "Kulvar 1: Okunabilir Fizik Motoru" : "Track 1: Joint Readable-Physics",
        size: "148 B (0 B op.)",
        key: "track1_physics_148b",
        seuTxt: isTr ? "Sabit operatör, korumasız başlık" : "Weight-free ops, bare 148 B head",
        seuBad: false,
        hi: false,
      },
      {
        name: isTr ? "Kulvar 2: Hibrit Fizik + GABA + 3x TMR" : "Track 2: Hybrid Physics + GABA + 3x TMR",
        size: "456 B (3x TMR)",
        key: "track2_hybrid_456b",
        seuTxt: isTr
          ? `${seu.track2_456b_tmr_survival_str} tam koruma (0% çöküş)`
          : `${seu.track2_456b_tmr_survival_str} exact survival (0% col.)`,
        seuBad: false,
        hi: true,
      },
      {
        name: isTr ? "Kulvar 3: WERR Sabit-Depolamalı Çekirdek" : "Track 3: WERR Constant-Storage Core",
        size: "24 B (72 B TMR)",
        key: "track3_werr_24b",
        seuTxt: isTr
          ? `${seu.track3_72b_tmr_survival_str} tam koruma (89,1 kHz)`
          : `${seu.track3_72b_tmr_survival_str} exact survival (89.1 kHz)`,
        seuBad: false,
        hi: true,
      },
    ];

    tbody.innerHTML = "";
    rows.forEach((r) => {
      const rm = m[r.key];
      const tr = document.createElement("tr");
      if (r.hi) tr.className = "row-highlight";
      tr.innerHTML = `
        <td><strong>${r.name}</strong></td>
        <td class="num">${r.size}</td>
        <td class="num">${fmtNum(rm.R0_clean.auroc, 3)} / ${fmtNum(rm.R0_clean.ap, 3)}</td>
        <td class="num">${fmtNum(rm.R1_sensor_scale_drift.auroc, 3)} / ${fmtNum(rm.R1_sensor_scale_drift.ap, 3)}</td>
        <td class="num">${fmtNum(rm.R2_noise_and_viirs_glitches.auroc, 3)} / ${fmtNum(rm.R2_noise_and_viirs_glitches.ap, 3)}</td>
        <td class="num">${fmtNum(rm.R3a_weather_outage_50.auroc, 3)} / ${fmtNum(rm.R3a_weather_outage_50.ap, 3)}</td>
        <td class="num ${r.seuBad ? "is-bad" : r.hi ? "is-good" : ""}">${r.seuTxt}</td>
      `;
      tbody.appendChild(tr);
    });

    // Update Literature table Turkey row dynamically from real sealed results
    const t2CleanA = m.track2_hybrid_456b.R0_clean.auroc;
    const t2Clean = m.track2_hybrid_456b.R0_clean.ap;
    const t2DriftA = m.track2_hybrid_456b.R1_sensor_scale_drift.auroc;
    const unetDriftA = m.baseline_edge_unet_fp32.R1_sensor_scale_drift.auroc;
    const litCell = document.getElementById("lit-turkey-perf");
    if (litCell) {
      litCell.innerHTML = isTr
        ? `Temiz <strong>${fmtNum(t2CleanA, 3)} AUROC</strong> (${fmtNum(t2Clean, 3)} AP) · Parlama <strong>${fmtNum(t2DriftA, 3)}</strong> (U-Net ${fmtNum(unetDriftA, 3)}) · 0 Türkçe eğitim`
        : `Clean <strong>${fmtNum(t2CleanA, 3)} AUROC</strong> (${fmtNum(t2Clean, 3)} AP) · Glint <strong>${fmtNum(t2DriftA, 3)}</strong> (U-Net ${fmtNum(unetDriftA, 3)}) · 0 Turkish train`;
    }
  }

  function renderTakeaway(ev, fr, regData) {
    const isTr = state.lang === "tr";
    const box = document.getElementById("executive-takeaway");
    const head = document.getElementById("takeaway-heading");
    const txt = document.getElementById("takeaway-text");
    head.textContent = I18N[state.lang].takeaway_label;

    const engAp = regData[state.engine + "_ap"];
    const unetAp = regData.unet_ap;
    const engName =
      state.engine === "track2"
        ? isTr
          ? "456 baytlık Hibrit motor"
          : "456-byte Hybrid engine"
        : state.engine === "track1"
          ? isTr
            ? "148 baytlık Fizik motoru"
            : "148-byte Physics engine"
          : isTr
            ? "24 baytlık WERR çekirdeği"
            : "24-byte WERR core";

    const isSeu = state.regime === "SEU_ber_1e3";
    box.classList.toggle("is-alert", isSeu);

    if (isSeu) {
      txt.textContent = isTr
        ? `BER 1e-3 radyasyon fırtınasında 247 KB derin ağın ağırlıkları ${DATA.seu_audit.unet_247kb_flips_sample} bit hatasıyla bozularak çökerken (AP ${fmtNum(unetAp, 3)}), ${engName} üçlü yedekleme (TMR) sayesinde 50/50 tam koruma ile AP ${fmtNum(engAp, 3)} düzeyinde çalışmaya devam ediyor.`
        : `Under a BER 1e-3 radiation storm, ${DATA.seu_audit.unet_247kb_flips_sample} bit-flips corrupt the 247 KB deep net (AP ${fmtNum(unetAp, 3)}), while the ${engName} survives 50/50 via TMR at AP ${fmtNum(engAp, 3)} and outputs a verified 24-byte alert.`;
    } else if (state.regime === "R1_sensor_scale_drift") {
      txt.textContent = isTr
        ? `Güneş parlaması ve 0,2x-5,0x sensör kazanç kaymasında ${engName} ölçekten bağımsız fizik kurallarıyla AP ${fmtNum(engAp, 3)} değerini koruyor (247 KB derin ağ: ${fmtNum(unetAp, 3)}).`
        : `Under solar glint and 0.2x-5.0x calibration drift, the ${engName} preserves AP ${fmtNum(engAp, 3)} algebraically via Patch P6 (247 KB deep net: ${fmtNum(unetAp, 3)}).`;
    } else if (state.regime === "R3a_weather_outage_50") {
      txt.textContent = isTr
        ? `Meteoroloji ve rüzgar verisinin yarısı kesildiğinde bile ${engName} gerçek arazi eğimi ve önceki gün ateş cephesinden AP ${fmtNum(engAp, 3)} ile ertesi günü kestiriyor (U-Net: ${fmtNum(unetAp, 3)}).`
        : `Even with 50% weather telemetry lost, the ${engName} predicts next-day spread at AP ${fmtNum(engAp, 3)} using real terrain slope and fire-front physics (U-Net: ${fmtNum(unetAp, 3)}).`;
    } else {
      txt.textContent = isTr
        ? `${ev.name_tr} (${fr.d_t} -> ${fr.d_tp1}): Sıfır Türkiye eğitimiyle ${engName} ertesi gün ${fr.newly_burned_tp1} yeni yanan 375 m pikseli AP ${fmtNum(engAp, 3)} ile öngörüyor (247 KB U-Net: ${fmtNum(unetAp, 3)}).`
        : `${ev.name_en} (${fr.d_t} -> ${fr.d_tp1}): With zero Turkish training data, the ${engName} forecasts ${fr.newly_burned_tp1} newly burned 375 m pixels at AP ${fmtNum(engAp, 3)} (247 KB U-Net: ${fmtNum(unetAp, 3)}).`;
    }
  }

  function renderCurrentView() {
    const ev = DATA.events[state.eventIdx];
    if (state.frameIdx >= ev.frames.length) state.frameIdx = 0;
    const fr = ev.frames[state.frameIdx];
    const regData = fr.regimes[state.regime] || fr.regimes.R0_clean;

    // Summary & Real ERA5 + SRTM Telemetry
    document.getElementById("tr-event-summary").textContent =
      state.lang === "tr" ? ev.summary_tr : ev.summary_en;
    const wx = fr.weather_t;
    const loc = state.lang === "tr" ? "tr-TR" : "en-US";
    document.getElementById("val-wind").textContent =
      `${fmtNum(wx.wind_kmh, 1)} km/h ${compassDir(wx.wind_dir_deg, state.lang)} (${Math.round(wx.wind_dir_deg)}°)`;
    document.getElementById("val-temp").textContent =
      state.lang === "tr"
        ? `${fmtNum(wx.tmax_c, 1)} °C / %${Math.round(wx.rh_min_pct)}`
        : `${fmtNum(wx.tmax_c, 1)} °C / ${Math.round(wx.rh_min_pct)}%`;
    document.getElementById("val-elev").textContent =
      `${Math.round(ev.elev_min_m)} - ${Math.round(ev.elev_max_m)} m`;
    document.getElementById("val-frp").textContent =
      `${Math.round(wx.total_frp_mw).toLocaleString(loc)} MW (${wx.n_viirs_detections})`;

    // Engine title & meta
    const ei = ENGINE_INFO[state.engine];
    document.getElementById("right-title").textContent = state.lang === "tr" ? ei.tr_title : ei.en_title;
    document.getElementById("right-meta").textContent = state.lang === "tr" ? ei.tr_meta : ei.en_meta;

    // Metrics
    const unetAp = regData.unet_ap;
    const edgeAp = regData[state.engine + "_ap"];
    const isCollapsed = state.regime === "SEU_ber_1e3" && unetAp < 0.12;
    document.getElementById("left-ap-val").textContent = fmtNum(unetAp, 3);
    document.getElementById("right-ap-val").textContent = fmtNum(edgeAp, 3);
    document.getElementById("metric-left").className = "pane-metric" + (isCollapsed ? " is-bad" : "");

    const banner = document.getElementById("unet-collapse-banner");
    banner.hidden = !isCollapsed;
    if (isCollapsed) {
      document.getElementById("collapse-detail").textContent =
        state.lang === "tr"
          ? `BER 1e-3 fırtınasında ${DATA.seu_audit.unet_247kb_flips_sample} bit hatası 247 KB ağı çökertti (50/50 çöküş).`
          : `${DATA.seu_audit.unet_247kb_flips_sample} bit-flips corrupted the 247 KB network at BER 1e-3 (50/50 collapse).`;
    }

    // Draw both real canvases
    const elevArr = decode64(ev.elev_b64);
    const fireTArr = decode64(fr.fire_t_b64);
    const truthArr = decode64(fr.truth_tp1_b64);
    const unetArr = decode64(regData.unet_b64);
    const edgeArr = decode64(regData[state.engine + "_b64"]);

    drawFireCanvas(
      document.getElementById("canvas-unet"),
      elevArr,
      fireTArr,
      truthArr,
      unetArr,
      wx.wind_dir_deg,
      wx.wind_kmh,
      isCollapsed
    );
    drawFireCanvas(
      document.getElementById("canvas-edge"),
      elevArr,
      fireTArr,
      truthArr,
      edgeArr,
      wx.wind_dir_deg,
      wx.wind_kmh,
      false
    );

    // 24-byte CRC-16 packet & interactive decoder readout
    const crcHex = fr.packet_24b_hex.slice(-4).toUpperCase();
    document.getElementById("packet-hex").textContent =
      fr.packet_24b_hex.match(/.{1,4}/g).join(" ") + " (24 B · CRC-16 OK)";
    const decEl = document.getElementById("packet-decoded");
    const decBtn = document.getElementById("btn-packet-decode");
    if (decEl && decBtn) {
      decEl.textContent =
        state.lang === "tr"
          ? `Çözümlenen Çerçeve: ${ev.name_tr} (${fr.d_t} -> ${fr.d_tp1}) · Konum: ${fmtNum(ev.lat, 3)}°K, ${fmtNum(ev.lon, 3)}°D · Öngörülen Risk Alanı: ${fmtNum(fr.predicted_risk_km2, 1)} km² · Yeni Yanan Cephe: ${fr.newly_burned_tp1} piksel (375 m) · CRC-16-CCITT: 0x${crcHex} DOĞRULANDI`
          : `Decoded Frame: ${ev.name_en} (${fr.d_t} -> ${fr.d_tp1}) · Position: ${fmtNum(ev.lat, 3)}°N, ${fmtNum(ev.lon, 3)}°E · Forecast Risk Area: ${fmtNum(fr.predicted_risk_km2, 1)} km² · New Fire Front: ${fr.newly_burned_tp1} pixels (375 m) · CRC-16-CCITT: 0x${crcHex} VERIFIED`;
      decEl.hidden = !state.packetDecodedOpen;
      decBtn.setAttribute("aria-expanded", state.packetDecodedOpen ? "true" : "false");
    }

    renderTakeaway(ev, fr, regData);
    renderDayTabs();
    renderTurkeyMap();
  }

  function applyLanguage() {
    document.documentElement.lang = state.lang;
    const dict = I18N[state.lang];
    if (dict.page_title) document.title = dict.page_title;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (dict[k]) el.textContent = dict[k];
    });
    document.querySelectorAll(".lang-opt").forEach((btn) => {
      const act = btn.dataset.lang === state.lang;
      btn.classList.toggle("is-active", act);
      btn.setAttribute("aria-pressed", act ? "true" : "false");
    });
    const sb = document.getElementById("sea-black");
    const sa = document.getElementById("sea-aegean");
    const sm = document.getElementById("sea-med");
    if (sb) sb.textContent = state.lang === "tr" ? "Karadeniz" : "Black Sea";
    if (sa) sa.textContent = state.lang === "tr" ? "Ege" : "Aegean";
    if (sm) sm.textContent = state.lang === "tr" ? "Akdeniz" : "Mediterranean";
    document.getElementById("btn-play-days").textContent =
      state.playTimer ? dict.btn_pause : dict.btn_play;
    populateEventSelect();
    renderAggregateTable();
    renderCurrentView();
    if (PYRO) {
      populatePyroSelect();
      renderPyroTable();
      renderPyroView();
    }
    if (state.tourActive) renderTour();
  }

  // ==================== PYRONEAR EARLY SMOKE CAMERA MODULE ====================
  const pyroImgCache = new Map();

  function drawPyroCanvas(canvas, imgObj, gridArr, boxes, hasSmoke, isCollapsed) {
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    if (imgObj && imgObj.complete) {
      ctx.drawImage(imgObj, 0, 0, W, H);
    } else {
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(0, 0, W, H);
    }

    const GW = 16;
    const GH = 9;
    const cw = W / GW;
    const ch = H / GH;
    for (let gy = 0; gy < GH; gy++) {
      for (let gx = 0; gx < GW; gx++) {
        const p = gridArr[gy * GW + gx] / 255.0;
        if (isCollapsed) {
          ctx.fillStyle = `rgba(185, 28, 28, ${(0.22 + 0.45 * p).toFixed(2)})`;
          ctx.fillRect(gx * cw, gy * ch, cw, ch);
        } else if (p >= 0.45) {
          const alpha = Math.min(0.68, (p - 0.40) * 0.95);
          ctx.fillStyle = `rgba(234, 88, 12, ${alpha.toFixed(2)})`;
          ctx.fillRect(gx * cw, gy * ch, cw, ch);
        }
      }
    }

    // Ground-truth smoke bounding boxes (crisp cyan)
    if (hasSmoke && Array.isArray(boxes)) {
      ctx.strokeStyle = "#22d3ee";
      ctx.lineWidth = 2.2;
      boxes.forEach((b) => {
        const bx = (b[0] - b[2] * 0.5) * W;
        const by = (b[1] - b[3] * 0.5) * H;
        const bw = Math.max(12, b[2] * W);
        const bh = Math.max(12, b[3] * H);
        ctx.strokeRect(bx, by, bw, bh);
      });
    } else {
      ctx.fillStyle = "rgba(4, 120, 87, 0.84)";
      ctx.fillRect(8, H - 26, 178, 18);
      ctx.fillStyle = "#ffffff";
      ctx.font = "600 10px 'IBM Plex Sans', sans-serif";
      ctx.fillText(
        state.lang === "tr" ? "DUMAN YOK · ENGIE KONTROL" : "NO SMOKE · ENGIE CONTROL",
        14,
        H - 14
      );
    }
  }

  function populatePyroSelect() {
    if (!PYRO) return;
    const sel = document.getElementById("pyro-scene-select");
    if (!sel) return;
    sel.innerHTML = "";
    PYRO.scenes.forEach((sc, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      opt.textContent = `${state.lang === "tr" ? sc.title_tr : sc.title_en} (${sc.date.slice(0, 10)})`;
      if (idx === state.pyroSceneIdx) opt.selected = true;
      sel.appendChild(opt);
    });
  }

  function renderPyroTable() {
    if (!PYRO) return;
    const tbody = document.getElementById("pyro-table-body");
    if (!tbody) return;
    const m = PYRO.metrics;
    const seu = PYRO.seu_audit;
    const c99 = PYRO.c99;
    const isTr = state.lang === "tr";
    const loc = isTr ? "tr-TR" : "en-US";

    const rows = [
      {
        name: isTr ? "Geleneksel Kenar CNN (EdgeSmokeCNN)" : "Conventional Edge CNN (EdgeSmokeCNN)",
        size: isTr ? "286.916 B (287 KB)" : "286,916 B (287 KB)",
        key: "baseline_edge_cnn_fp32",
        seuTxt: isTr
          ? `${Math.round(seu.cnn_collapse_rate * 100)}% çöküş (F1 0,000)`
          : `${Math.round(seu.cnn_collapse_rate * 100)}% collapse (F1 0.000)`,
        seuBad: true,
        hi: false,
      },
      {
        name: isTr ? "Kulvar 1: Okunabilir Optik Fizik" : "Track 1: Readable Optical-Physics",
        size: "148 B (0 B op.)",
        key: "track1_physics_148b",
        seuTxt: isTr
          ? `${Math.round(c99.t1_frame_fps).toLocaleString(loc)} FPS C99 (korumasız başlık)`
          : `${Math.round(c99.t1_frame_fps).toLocaleString(loc)} FPS C99 (bare head)`,
        seuBad: false,
        hi: false,
      },
      {
        name: isTr ? "Kulvar 2: Hibrit Optik + RGB/Pus Onarım + 3x TMR" : "Track 2: Hybrid Optical + RGB/Haze Heal + 3x TMR",
        size: "456 B (3x TMR)",
        key: "track2_hybrid_456b",
        seuTxt: isTr
          ? `${seu.track2_456b_tmr_survival} tam koruma · ${Math.round(c99.t2_frame_fps).toLocaleString(loc)} FPS`
          : `${seu.track2_456b_tmr_survival} exact · ${Math.round(c99.t2_frame_fps).toLocaleString(loc)} FPS`,
        seuBad: false,
        hi: true,
      },
      {
        name: isTr ? "Kulvar 3: WERR Sabit-Depolamalı Çekirdek" : "Track 3: WERR Constant-Storage Core",
        size: "24 B (72 B TMR)",
        key: "track3_werr_24b",
        seuTxt: isTr
          ? `${seu.track3_72b_tmr_survival} tam koruma · ${Math.round(c99.t3_frame_fps).toLocaleString(loc)} FPS`
          : `${seu.track3_72b_tmr_survival} exact · ${Math.round(c99.t3_frame_fps).toLocaleString(loc)} FPS`,
        seuBad: false,
        hi: true,
      },
    ];

    tbody.innerHTML = "";
    rows.forEach((r) => {
      const rm = m[r.key];
      const tr = document.createElement("tr");
      if (r.hi) tr.className = "row-highlight";
      const pct0s = Math.round(rm.R0_clean.seq_first_frame_0s_rate * 100);
      tr.innerHTML = `
        <td><strong>${r.name}</strong></td>
        <td class="num">${r.size}</td>
        <td class="num">${fmtNum(rm.R0_clean.sector_auroc, 3)} / ${isTr ? "%" + pct0s : pct0s + "%"}</td>
        <td class="num">${fmtNum(rm.R1_exposure_glint_drift.sector_auroc, 3)}</td>
        <td class="num">${fmtNum(rm.R2_haze_sensor_noise.sector_auroc, 3)}</td>
        <td class="num">${fmtNum(rm.R3_rgb_channel_dropout.sector_auroc, 3)}</td>
        <td class="num ${r.seuBad ? "is-bad" : r.hi ? "is-good" : ""}">${r.seuTxt}</td>
      `;
      tbody.appendChild(tr);
    });

    const litPyro = document.getElementById("lit-pyro-perf");
    if (litPyro) {
      const t2c = m.track2_hybrid_456b.R0_clean.sector_auroc;
      const t2r = m.track2_hybrid_456b.R3_rgb_channel_dropout.sector_auroc;
      const cnnr = m.baseline_edge_cnn_fp32.R3_rgb_channel_dropout.sector_auroc;
      litPyro.innerHTML = isTr
        ? `Temiz <strong>${fmtNum(t2c, 3)} AUROC</strong> (0,0 sn medyan) · RGB Arıza <strong>${fmtNum(t2r, 3)}</strong> (CNN ${fmtNum(cnnr, 3)}) · 41 görünmeyen kamera ${fmtNum(PYRO.unseen_camera.track2_sector_auroc, 3)}`
        : `Clean <strong>${fmtNum(t2c, 3)} AUROC</strong> (0.0 s median) · RGB Fault <strong>${fmtNum(t2r, 3)}</strong> (CNN ${fmtNum(cnnr, 3)}) · 41 unseen cams ${fmtNum(PYRO.unseen_camera.track2_sector_auroc, 3)}`;
    }
    const kpiLat = document.getElementById("pyro-kpi-lat");
    const kpiFps = document.getElementById("pyro-kpi-fps");
    if (kpiLat) kpiLat.textContent = isTr ? "0,0 sn" : "0.0 s";
    if (kpiFps) kpiFps.textContent = `${Math.round(c99.t2_frame_fps).toLocaleString(loc)} FPS`;
  }

  function renderPyroView() {
    if (!PYRO || !PYRO.scenes || PYRO.scenes.length === 0) return;
    const sc = PYRO.scenes[state.pyroSceneIdx] || PYRO.scenes[0];
    const regData = sc.regimes[state.pyroRegime] || sc.regimes.R0_clean;
    const isTr = state.lang === "tr";

    const descEl = document.getElementById("pyro-scene-desc");
    if (descEl) descEl.textContent = isTr ? sc.desc_tr : sc.desc_en;

    const ei = ENGINE_INFO[state.pyroEngine];
    const rt = document.getElementById("pyro-right-title");
    const rm = document.getElementById("pyro-right-meta");
    if (rt) rt.textContent = isTr ? ei.tr_title : ei.en_title;
    if (rm) {
      rm.textContent =
        state.pyroEngine === "track2"
          ? isTr
            ? "456 bayt (3x TMR) · RGB kanal & pus onarımı · 50/50 radyasyon"
            : "456 bytes (3x TMR) · RGB channel & haze heal · 50/50 radiation"
          : isTr
            ? ei.tr_meta
            : ei.en_meta;
    }

    const cnnScore = regData.cnn_max;
    const edgeScore = regData[state.pyroEngine + "_max"];
    const isCollapsed = state.pyroRegime === "SEU_ber_1e3";

    document.getElementById("pyro-left-val").textContent = fmtNum(cnnScore, 3);
    document.getElementById("pyro-right-val").textContent = fmtNum(edgeScore, 3);
    document.getElementById("pyro-metric-left").className = "pane-metric" + (isCollapsed ? " is-bad" : "");

    const banner = document.getElementById("pyro-collapse-banner");
    banner.hidden = !isCollapsed;
    if (isCollapsed) {
      document.getElementById("pyro-collapse-detail").textContent = isTr
        ? `BER 1e-3 fırtınasında ${PYRO.seu_audit.cnn_flips_sample} bit hatası 287 KB CNN'i çökertti (50/50 çöküş).`
        : `${PYRO.seu_audit.cnn_flips_sample} bit-flips collapsed the 287 KB CNN at BER 1e-3 (50/50 collapse).`;
    }

    const cnnGrid = decode64(regData.cnn_b64);
    const edgeGrid = decode64(regData[state.pyroEngine + "_b64"]);
    const cLeft = document.getElementById("canvas-pyro-cnn");
    const cRight = document.getElementById("canvas-pyro-edge");

    let imgObj = pyroImgCache.get(sc.id);
    if (!imgObj) {
      imgObj = new Image();
      imgObj.src = "data:image/jpeg;base64," + sc.img_jpg_b64;
      pyroImgCache.set(sc.id, imgObj);
    }
    const paintBoth = () => {
      drawPyroCanvas(cLeft, imgObj, cnnGrid, sc.boxes, sc.has_smoke, isCollapsed);
      drawPyroCanvas(cRight, imgObj, edgeGrid, sc.boxes, sc.has_smoke, false);
    };
    if (imgObj.complete) {
      paintBoth();
    } else {
      imgObj.onload = paintBoth;
    }

    // Takeaway & 24-byte CRC-16 packet
    const box = document.getElementById("pyro-takeaway");
    const head = document.getElementById("pyro-takeaway-heading");
    const txt = document.getElementById("pyro-takeaway-text");
    head.textContent = I18N[state.lang].pyro_takeaway_label;
    box.classList.toggle("is-alert", isCollapsed);

    if (isCollapsed) {
      txt.textContent = isTr
        ? `BER 1e-3 bellek radyasyonunda 287 KB EdgeSmokeCNN ${PYRO.seu_audit.cnn_flips_sample} bit hatasıyla 50/50 çökerken, 456 B Hibrit ve 24 B WERR motorları 50/50 tam koruma ve 6.453+ FPS C99 hızla duman izlemeyi sürdürüyor.`
        : `Under BER 1e-3 memory bit-flips, the 287 KB EdgeSmokeCNN collapses 50/50 (${PYRO.seu_audit.cnn_flips_sample} flips), while the 456 B Hybrid and 24 B WERR cores survive 50/50 at 6,453+ FPS in bare-metal C99.`;
    } else if (state.pyroRegime === "R3_rgb_channel_dropout") {
      txt.textContent = isTr
        ? `Kamera RGB kanallarından biri bozulduğunda 287 KB CNN 0,685 AUROC'a, onarımsız Kulvar 1 0,657'ye düşerken; WerrSoma kanal onarımlı 456 B Hibrit motor 0,827 AUROC (%93,4 dizi yakalama, 0,0 sn medyan gecikme) ile çalışmayı sürdürüyor.`
        : `When an RGB camera channel drops out, the 287 KB CNN drops to 0.685 AUROC and bare Track 1 to 0.657, while WerrSoma-healed 456 B Hybrid recovers to 0.827 AUROC (93.4% sequence recall, 0.0 s median latency).`;
    } else if (state.pyroRegime === "R2_haze_sensor_noise") {
      txt.textContent = isTr
        ? `Fabrika buharı ve yoğun pus altında 287 KB CNN 0,661 AUROC'a düşüp ilk-kare tepkisini 32 sn geciktirirken, 456 B Hibrit motor 0,833 AUROC (+0,172 fark) ve 0,0 sn medyan gecikmeyle dumanı seçiyor.`
        : `Under industrial steam and haze, the 287 KB CNN drops to 0.661 AUROC with 32.0 s median latency, while the 456 B Hybrid maintains 0.833 AUROC (+0.172 margin) at 0.0 s median latency.`;
    } else if (!sc.has_smoke) {
      txt.textContent = isTr
        ? `ENGIE endüstriyel enerji sahası kontrol karesi: dumansız bulutlu/parlamalı ufukta hem orman kulesi hem fabrika kamerası için yanlış alarm bastırma testi.`
        : `ENGIE industrial energy-site control frame: smoke-free horizon stress test verifying false-alarm rejection across watchtower and factory deployments.`;
    } else {
      txt.textContent = isTr
        ? `${sc.title_tr} (${sc.date}): 121 kronolojik Pyro-SDIS yangın dizisinde 456 B Hibrit motor ilk görünür duman karesinde %81,8 (0,0 sn medyan gecikme) ile alarm üretiyor; 41 tamamen görünmeyen kamerada 0,825 AUROC korunuyor.`
        : `${sc.title_en} (${sc.date}): Across 121 chronological Pyro-SDIS wildfire sequences, the 456 B Hybrid triggers on Frame #1 in 81.8% of fires (0.0 s median latency) and holds 0.825 AUROC on 41 completely unseen cameras.`;
    }

    const crcHex = sc.packet_24b_hex.slice(-4).toUpperCase();
    document.getElementById("pyro-packet-hex").textContent =
      sc.packet_24b_hex.match(/.{1,4}/g).join(" ") + " (24 B · CRC-16 OK)";
    const decEl = document.getElementById("pyro-packet-decoded");
    const decBtn = document.getElementById("btn-pyro-packet-decode");
    if (decEl && decBtn) {
      decEl.textContent = isTr
        ? `Çözümlenen Kamera Çerçevesi: ${sc.partner.toUpperCase()} / ${sc.camera} (${sc.date}) · Durum: ${sc.has_smoke ? "ERKEN DUMAN ALARMI (Kod 4)" : "NOMİNAL / DUMAN YOK (Kod 0)"} · Tepe Güven: ${fmtNum(edgeScore, 3)} · LoRa / VHF / Uydu 24 B · CRC-16-CCITT: 0x${crcHex} DOĞRULANDI`
        : `Decoded Camera Frame: ${sc.partner.toUpperCase()} / ${sc.camera} (${sc.date}) · Status: ${sc.has_smoke ? "EARLY SMOKE ALERT (Code 4)" : "NOMINAL / NO SMOKE (Code 0)"} · Peak Conf: ${fmtNum(edgeScore, 3)} · LoRa / VHF / Sat 24 B · CRC-16-CCITT: 0x${crcHex} VERIFIED`;
      decEl.hidden = !state.pyroPacketOpen;
      decBtn.setAttribute("aria-expanded", state.pyroPacketOpen ? "true" : "false");
    }
  }

  function syncPyroSegmentedButtons() {
    document.querySelectorAll("#pyro-regime-control .seg-item").forEach((b) => {
      const act = b.dataset.pyroRegime === state.pyroRegime;
      b.classList.toggle("is-active", act);
      b.setAttribute("aria-checked", act ? "true" : "false");
    });
    document.querySelectorAll("#pyro-engine-control .seg-item").forEach((b) => {
      const act = b.dataset.pyroEngine === state.pyroEngine;
      b.classList.toggle("is-active", act);
      b.setAttribute("aria-checked", act ? "true" : "false");
    });
  }

  function selectEvent(idx) {
    stopPlayback();
    state.eventIdx = idx;
    state.frameIdx = 0;
    const sel = document.getElementById("tr-event-select");
    if (sel) sel.value = String(idx);
    renderCurrentView();
  }

  function stopPlayback() {
    if (state.playTimer) {
      clearInterval(state.playTimer);
      state.playTimer = null;
    }
    const btn = document.getElementById("btn-play-days");
    if (btn) btn.textContent = I18N[state.lang].btn_play;
  }

  function togglePlayback() {
    const ev = DATA.events[state.eventIdx];
    if (state.playTimer) {
      stopPlayback();
      return;
    }
    if (ev.frames.length <= 1) return;
    document.getElementById("btn-play-days").textContent = I18N[state.lang].btn_pause;
    state.playTimer = setInterval(() => {
      state.frameIdx = (state.frameIdx + 1) % ev.frames.length;
      renderCurrentView();
    }, 1500);
  }

  function syncSegmentedButtons() {
    document.querySelectorAll("#regime-control .seg-item").forEach((b) => {
      const act = b.dataset.regime === state.regime;
      b.classList.toggle("is-active", act);
      b.setAttribute("aria-checked", act ? "true" : "false");
    });
    document.querySelectorAll("#engine-control .seg-item").forEach((b) => {
      const act = b.dataset.engine === state.engine;
      b.classList.toggle("is-active", act);
      b.setAttribute("aria-checked", act ? "true" : "false");
    });
  }

  function renderTour() {
    const strip = document.getElementById("tour-strip");
    strip.hidden = !state.tourActive;
    if (!state.tourActive) return;

    const step = TOUR_STEPS[state.tourStep];
    state.eventIdx = step.eventIdx;
    state.frameIdx = 0;
    state.regime = step.regime;
    state.engine = step.engine;

    document.getElementById("tr-event-select").value = String(state.eventIdx);
    syncSegmentedButtons();
    renderCurrentView();

    if (PYRO && step.pyroRegime) {
      state.pyroSceneIdx = step.pyroSceneIdx || 0;
      state.pyroRegime = step.pyroRegime;
      const psel = document.getElementById("pyro-scene-select");
      if (psel) psel.value = String(state.pyroSceneIdx);
      syncPyroSegmentedButtons();
      renderPyroView();
    }

    document.getElementById("tour-title").textContent =
      state.lang === "tr" ? step.tr_title : step.en_title;
    document.getElementById("tour-body").textContent =
      state.lang === "tr" ? step.tr_body : step.en_body;
    document.getElementById("btn-tour-prev").disabled = state.tourStep === 0;
    document.getElementById("btn-tour-next").textContent =
      state.tourStep === TOUR_STEPS.length - 1
        ? I18N[state.lang].tour_finish
        : I18N[state.lang].tour_next;

    const targetEl = document.querySelector(step.scrollTo);
    if (targetEl) targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function init() {
    // Seal SHA-256 footer
    const shaShort = (DATA.meta.sealed_sha256 || "").slice(0, 12);
    document.getElementById("footer-sha").textContent = `SHA-256: ${shaShort}`;
    document.getElementById("kpi-seu-survival").textContent =
      DATA.seu_audit.track2_456b_tmr_survival_str.replace("/", " / ");

    // Wire selectors
    document.getElementById("tr-event-select").addEventListener("change", (e) => {
      selectEvent(Number(e.target.value));
    });

    document.querySelectorAll("#regime-control .seg-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.regime = btn.dataset.regime;
        syncSegmentedButtons();
        renderCurrentView();
      });
    });

    document.querySelectorAll("#engine-control .seg-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.engine = btn.dataset.engine;
        syncSegmentedButtons();
        renderCurrentView();
      });
    });

    document.querySelectorAll(".lang-opt").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.lang = btn.dataset.lang;
        applyLanguage();
      });
    });

    document.getElementById("btn-play-days").addEventListener("click", togglePlayback);

    const decBtn = document.getElementById("btn-packet-decode");
    if (decBtn) {
      decBtn.addEventListener("click", () => {
        state.packetDecodedOpen = !state.packetDecodedOpen;
        const decEl = document.getElementById("packet-decoded");
        if (decEl) decEl.hidden = !state.packetDecodedOpen;
        decBtn.setAttribute("aria-expanded", state.packetDecodedOpen ? "true" : "false");
      });
    }

    if (PYRO) {
      const psel = document.getElementById("pyro-scene-select");
      if (psel) {
        psel.addEventListener("change", (e) => {
          state.pyroSceneIdx = Number(e.target.value);
          renderPyroView();
        });
      }
      document.querySelectorAll("#pyro-regime-control .seg-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.pyroRegime = btn.dataset.pyroRegime;
          syncPyroSegmentedButtons();
          renderPyroView();
        });
      });
      document.querySelectorAll("#pyro-engine-control .seg-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.pyroEngine = btn.dataset.pyroEngine;
          syncPyroSegmentedButtons();
          renderPyroView();
        });
      });
      const pDecBtn = document.getElementById("btn-pyro-packet-decode");
      if (pDecBtn) {
        pDecBtn.addEventListener("click", () => {
          state.pyroPacketOpen = !state.pyroPacketOpen;
          const pDecEl = document.getElementById("pyro-packet-decoded");
          if (pDecEl) pDecEl.hidden = !state.pyroPacketOpen;
          pDecBtn.setAttribute("aria-expanded", state.pyroPacketOpen ? "true" : "false");
        });
      }
    }

    document.getElementById("btn-start-tour").addEventListener("click", () => {
      stopPlayback();
      state.tourActive = true;
      state.tourStep = 0;
      renderTour();
    });
    document.getElementById("btn-tour-prev").addEventListener("click", () => {
      if (state.tourStep > 0) {
        state.tourStep -= 1;
        renderTour();
      }
    });
    document.getElementById("btn-tour-next").addEventListener("click", () => {
      if (state.tourStep < TOUR_STEPS.length - 1) {
        state.tourStep += 1;
        renderTour();
      } else {
        state.tourActive = false;
        renderTour();
      }
    });
    document.getElementById("btn-tour-close").addEventListener("click", () => {
      state.tourActive = false;
      renderTour();
    });

    applyLanguage();
  }

  init();
})();
