# İkinci Adım Stratejik Teknik Analiz ve Bütünleşik Yol Haritası

**Tarih:** 28 Aralık 2026  
**Kapsam:** Kamer Ali Yüksel'in 25–28 Aralık yönlendirmeleri (**Uydu Orman Yangını / OroraTech + ISERA / Umut Demirezen / Umut Yıldız Nöromorfik Uzay Çipi + UAV-SEAD & NanoBench + LifeLens Biyosensör + GEMOT Rakip Analizi**) ile mevcut **NASA Space Apps 2026** ve **WerrSoma / SomaOrbit** varlıklarımızın çapraz entegrasyon planı.

> [!IMPORTANT]
> Bu dokümanda önceki projelerimizden getirilen her teknik bileşen ve öneri, açık kaynak etiketiyle belirtilmiştir:
> - **`[Kaynak: NASA Space Apps 2026 — AegisSat]`**
> - **`[Kaynak: NASA Space Apps 2026 — OrbitalSAR Reflex]`**
> - **`[Kaynak: NASA Space Apps 2026 — AstroSoma]`**
> - **`[Kaynak: WerrSoma / SomaOrbit CubeSat Köprüsü]`**
> - **`[Kaynak: Readable-Physics / EPC-GF180-V1 Silikon]`**

---

## 1. Mevcut Varlıklarımızın Analizi ve Kırmızı Çizgiler

İki master dosyadan doğrulanan ve İkinci Adım'da sıfırdan yazmamıza gerek kalmadan doğrudan devreye alabileceğimiz hazır varlıklar:

| Hazır Varlık | Kaynak Proje | İkinci Adım'daki Doğrudan Rolü |
| :--- | :--- | :--- |
| **KÜPSAT-01 gerçek uçuş verisi (`25.64 km`, `-54.5°C`), `Sentinel-2 L2A` (Planetary Computer STAC), NOAA/DONKI radyasyon zarfı** | `[Kaynak: NASA Space Apps 2026 — AegisSat]` | Uydu orman yangını pilotunda hazır `Sentinel-2` STAC veri boru hattı ve gerçek stratosferik termal/radyasyon doğrulama mirası. |
| **NISAR L2 (`GCOV`/`GUNW`, 24 granül) + `Sentinel-1 RTC` + Meteomatics + `central-amazon WILDFIRE_SCAR` sınıfı + `24-bayt <IffffBBH CRC-16` ikili paket** | `[Kaynak: NASA Space Apps 2026 — OrbitalSAR Reflex]` | OroraTech'in ICEYE ile yaptığı SAR + yangın birleştirme hattının çalışan prototipi ve `192-bit` tek-bit SEU yakalamalı `24-bayt` yörünge alarm paketi. |
| **10 NASA OSDR çalışması (`OSD-52/481/599` kardiyovasküler), NASA-STD-3001/AHA klinik sınırları, `WERR-24` (`CRC-16`) fizyolojik çerçevesi, optik rPPG** | `[Kaynak: NASA Space Apps 2026 — AstroSoma]` | `LifeLens` ve Kamer Ali'nin kardiyoloji/giyilebilir biyosensör hattı için hazır klinik sınır, telemetri paketi ve sensör içe aktarım altyapısı. |
| **`WerrSoma-Core` (`24-bayt` $O(1)$ Q16.16 + $\partial\mathcal{M}$ + $\mathbb{Z}/9\mathbb{Z}$ + GABA/refrakter homeostaz, `20/20` Lean 4), TMR ile `72-bayt` SEU kilidi, `%50` sensör kaybında `<1 ms` refleks** | `[Kaynak: WerrSoma / SomaOrbit CubeSat Köprüsü]` | Uzay nöromorfik çipinde ağırlık belleği gerektirmeyen radyasyon-bağışık çekirdek; `SomaReflex` (İHA) ve `SomaOrbit` (CubeSat) ürün hatlarıyla birebir örtüşme. |
| **`EPC-GF180-V1` (`19/19` yeşil 180 nm GF180MCU ASIC, `-40°C..+125°C`), `iCE40UP5K` FPGA (`29.83 MHz`), `Lag-1` (`239x` glitch temizleme), `Patch P6` (`0.2x–5.0x` kazanç/parlaklık koruması), `165 + 22` Lean 4 teoremi + `AST -> Lean 4` kapısı** | `[Kaynak: Readable-Physics / EPC-GF180-V1 Silikon]` | ISERA / Umut Demirezen / Umut Yıldız görüşmesinde "sadece yazılım değil, 180 nm GDSII sign-off almış gerçek donanım ve biçimsel kanıt" masaya koyma gücü. |

### Zorunlu Mahremiyet ve Patent Sınırları (İhlal Edilemez)
1. **`TR 2026/016633` Patent Koruması (`[Kaynak: WerrSoma / SomaOrbit]`):** Patentin gizli donanım/elektrot/imalat detayları ve `26.09.2026` sonrası ek patent adayları (anti-brownout aktüatör kilidi, ternary + $O(1)$ hibrit çekirdek) halka açık repolara veya açık shuttle'lara **konmaz**; dış ortaklıklarda yalnızca NDA altında paylaşılır (`PCT` rüçhan son tarihi: `26.09.2027`).
2. **Terminoloji ve Marka (`WERR-STD-2026-REV4.1`):** *Sabit-Depolamalı ($O(1)$ / 24-Bayt) Prosedürel Sentez*, *Karmaşık Kuadratik Sınır Dinamikleri ($\partial \mathcal{M}$)*, *$\mathbb{Z}/9\mathbb{Z}$ Modüler Kalan Halkası*; yasaklı ürün adları `SomaCore` ve `SomaLogic` kesinlikle kullanılmaz.
3. **TÜBİTAK 1812 BİGG Kilidi (`[Kaynak: WerrSoma]`):** Ön başvuru tamamlanmadan başvuru sahibi kurucu üzerine A.Ş. ortaklığı açılmaz.
4. **arXiv Kilidi:** `MOD-123466` silinme onayı gelmeden yeni arXiv yüklemesi yapılmaz.

---

## 2. İkinci Adım Hedeflerinin Derin Teknik Analizi

### 2A. Uydu Orman Yangını + Nöromorfik Uzay Çipi (`OroraTech` · `ISERA` · `Dr. M. Umut Demirezen` · `Dr. Umut A. Yıldız`)

#### Kim Kimdir ve Neden Tam Bize Denk Geliyor?
- **ISERA (`Ekrem Sert`, Teknopark İstanbul / Sakarya Teknokent):** Fabless yerli yapay zeka çipi girişimi; amiral ürünü **TURQ NPU** (kamera, İHA, robotik ve savunma için düşük güçlü kenar yapay zeka hızlandırıcısı + `ISERA Compiler`).
- **Dr. M. Umut Demirezen (Huawei R&D / STM geçmişi):** Türkiye'de **nöromorfik mühendislik, SNN (Spiking Neural Networks) ve GPU-bağımsız düşük enerjili çip mimarileri** alanında önde gelen araştırmacı.
- **Dr. Umut A. Yıldız (eski NASA JPL astrofizikçisi, Plan-S / ODTÜ ekosistemi):** Türkiye'nin ticari IoT CubeSat takımyıldızı (Plan-S) ve uzay teknolojileri ekosisteminin kilit ismi.
- **OroraTech Referans Mimarisi:** 6U/8U LEO CubeSat'larda soğutmasız MWIR/LWIR termal mikrobolometre + RGB kamera kullanıyor; uydu üzerinde **NVIDIA Jetson Xavier NX** sınıfı bir modülde sıkıştırılmış CNN / `DenseMAE` çalıştırarak ham görüntü yerine yalnız küçük alarm paketi indiriyor ve yerde **ICEYE SAR** + hava durumu verisiyle birleştiriyor.

#### OroraTech'in 3 Teknik Darboğazı ve Bizim Çapraz Çözümümüz
1. **Güç, Isı ve Radyasyon (SEU) Darboğazı:** Jetson sınıfı donanımlar `10–20 W` tüketir ve megabaytlarca SRAM ağırlığı uzay radyasyonunda tek-olay bozulmasına (SEU) açıktır.
   - *Çözüm (`[Kaynak: WerrSoma / SomaOrbit]` + `[Kaynak: Readable-Physics / EPC-GF180-V1]`):* Bizim ağırlıksız okunabilir fizik operatörlerimiz + `24-bayt` $O(1)$ refleks çekirdeği **TMR ile yalnız `72 baytta`** radyasyona kilitlenebilir; `iCE40UP5K` FPGA (`mW` düzeyi) ve `-40°C..+125°C` 9 PVT köşesi kapalı `180 nm GF180MCU` silikon akışımız hazırdır.
2. **Yanlış Alarm (Güneş Parlaması / Bulut / Endüstriyel Sıcaklık Kayması):** OroraTech makalelerindeki en büyük sorun *sun glint*, sıcak çöl zemini ve radyometrik parlaklık kaymalarından doğan yanlış alarmlardır.
   - *Çözüm (`[Kaynak: Readable-Physics / EPC-GF180-V1]`):* Donanımda bölmesiz bit-kaydırmayla çalışan **`Patch P6` RMS ön-işlemcisi** (`0.2x–5.0x` parlaklık/kazanç kaymasında `%0.098` hata) ve tek-çevrim sıcak piksel / radyasyon sıçramasını (`239x` temizlik) eleyen **`Lag-1` korelatörü** doğrudan MWIR/SWIR termal çerçevelerin önüne takılabilir.
3. **Çoklu-Sensör (Termal + SAR) ve Dar Bant İndirme Darboğazı:**
   - *Çözüm (`[Kaynak: NASA Space Apps 2026 — OrbitalSAR Reflex]` + `[Kaynak: NASA Space Apps 2026 — AegisSat]`):* `OrbitalSAR Reflex`'teki `24-bayt <IffffBBH CRC-16` yörünge anomali çerçevesi ve `WILDFIRE_SCAR` SAR hattı ile `AegisSat`'taki `Sentinel-2 L2A` STAC boru hattı birleştirilerek **"Optik/Termal + SAR Hibrit 24-Bayt Yangın Refleksi"** doğrudan demo haline getirilebilir.

#### Açık Erişimli Uydu Orman Yangını Veri Setleri (Hemen Koşulabilir)
| Veri Seti | Kaynak & Lisans | İçerik | Bizim Test Rolümüz |
| :--- | :--- | :--- | :--- |
| **Sen2Fire** | Zenodo / Kaggle (`CC BY 4.0`) | `2.466` adet `512×512` `Sentinel-2` (13 bant, 10–20 m, SWIR dahil) + `Sentinel-5P` aerosol yama | **1. Öncelikli Pilot:** Doğrudan 2B uzamsal yangın tespiti + `Patch P6` (parlaklık/güneş parlaması kayması) + `Lag-1` (gürültü) + `p16b` / 77-aile okunabilir operatör kıyaslaması! |
| **WildfireSpreadTS (WSTS+)** | Zenodo (`CC BY 4.0`, GitHub `SebastianGer/WildfireSpreadTS`) | `607` yangın olayı, `13.600+` çok-zamanlı GeoTIFF (VIIRS 375 m aktif yangın + topoğrafya + hava + yakıt) | **2. Aşama:** 24 saatlik yangın yayılım tahmini + `Lag-1` zamansal korelasyon + **CAMELS'te keşfettiğimiz çözünürlük/örnekleme kısayolu testi**! |
| **Next Day Wildfire Spread** | Kaggle / Hugging Face (`TheRootOf3/next-day-wildfire-spread`) | Google Earth Engine 10 yıllık ABD yangın tensörleri | Hızlı doğrulama ve CNN baseline karşılaştırması. |

---

### 2B. `UAV-SEAD` (`arXiv:2602.13900`) ve `syediu/nanobench` (Crazyflie 2.1)

Kamer Ali'nin nöromorfik çip mesajının hemen 4 dakika sonrasında bu iki İHA veri setini atması tesadüf değil; **ISERA'nın TURQ NPU'su da doğrudan İHA/otonom sistem hedefliyor**:
- **`UAV-SEAD` (Kabaoglu & Sariel, `arXiv:2602.13900`):** `1.396` gerçek PX4 uçuş günlüğü (`52+` saat), sentetik olmayan gerçek mekanik, elektriksel, GPS ve irtifa durum kestirimi arızaları (FDI).
- **`syediu/nanobench`:** `27 g` **Crazyflie 2.1** nano-drone'dan Vicon hareket yakalama ile senkronize ham IMU, EKF, PID, motor PWM ve pil telemetrisi.
- **Doğrudan Çapraz Sinerji (`[Kaynak: WerrSoma]` Faz 1 `SomaReflex` + `[Kaynak: Readable-Physics]`):**
  - `WerrSoma` iş planındaki **Faz 1 ilk gelir motoru** zaten **`SomaReflex` (Mikro-İHA `<1 ms` System-1 Güvenlik Kalkanı)**!
  - `UAV-SEAD` ve `NanoBench` üzerinde **okunabilir 1B/zamansal `Lag-1` + `WerrSoma-Core` (`%50` sensör kaybında kararlı refleks)** benchmark'ı çıkarmak hem Kamer Ali'nin okunabilir formül hattını İHA'ya taşır, hem `WerrSoma` Faz 1 (`SomaReflex`) için gerçek uçuş verisiyle doğrulanmış kanıt üretir, hem de **ISERA TURQ NPU** için hazır İHA güvenlik iş yükü sunar!

---

### 2C. `lifelenstech.com` (LifeLens Technologies) ve Giyilebilir Biyosensör Hattı

- **LifeLens Ne Yapıyor?** FDA onaylı, suya/tere dayanıklı esnek göğüs yaması (*ultra-wearable patch*). Başlangıçta ABD Savunma Bakanlığı (*Ascent Platform* / asker hazırlık ve yorgunluk izleme) için geliştirilip sivil uzaktan kardiyolojiye (RPM) taşınmış: sürekli **ECG, HR, HRV, $\mathrm{SpO}_2$, solunum hızı, cilt sıcaklığı, denge/postür**.
- **Kamer Ali'nin Konumlandırması (25–28 Aralık DM'leri):**
  - NHANES ivmeölçer verisinde doktorun okuyabileceği formüllerle sigara/sağlık/ölüm riski çıkarıyor; Stanford **`OpenMHC`** verisine erişip Google CKM / SensorFM çizgisinde ucuz giyilebilir kardiyoloji çipi hedefliyor (**Haliç Üniv. Tıp Fakültesi** bağlantısı var).
  - *"Sağlığı şimdilik boşver ben atarım sana baya bir materyal çıktı"* dediği için şu an ağır kodlamayı başlatmak yerine **mimari eşleştirme** yapıp Kamer Ali'nin verisini beklemek en verimli strateji.
- **Doğrudan Çapraz Sinerji (`[Kaynak: NASA Space Apps 2026 — AstroSoma]` + `[Kaynak: WerrSoma]` Faz 2 + `[Kaynak: Readable-Physics]`):**
  - `AstroSoma`'daki **NASA-STD-3001 / AHA klinik eşikleri**, **`WERR-24` (`192-bit` `CRC-16`)** fizyolojik paket yapısı ve optik rPPG hattı, LifeLens sınıfı yamalarda **sabit-depolamalı ($O(1)$ / 24-bayt), hareket artefaktına (`Lag-1`) ve elektrot temas kazancı kaymasına (`Patch P6`) bağışık** bir kenar kardiyoloji çekirdeğine doğrudan uyarlanır.
  - Kamer Ali'nin *"medikal sertifikasyon uzun, önce erişilebilir alan (ilaç deneyi / wellness / RUO)"* uyarısı, `WerrSoma` yol haritasındaki **Faz 2 `SomaNeuro-RUO` / `SomaNeuro-Surface`** stratejisiyle birebir örtüşmektedir.

---

### 2D. `GEMOT: Towards Mechanistic World Models for Biology` (`bioRxiv 2026.09.26.754619v1`)

- **Kimler:** Theodore de Pomereu, Branwen Snelling, Fabian Fröhlich (**Imperial College London & The Francis Crick Institute**, Eylül 2026).
- **Ne Yapıyorlar:** MCP katmanıyla LLM hipotez üretimini sayısal ODE/mekanistik simülasyondan ayırarak 18 biyoloji probleminde (moleküler biyoloji, epidemiyoloji, bağışıklık farklılaşması; problem başına en fazla 1.755 ölçüm) insan referans modellerine eşit veya daha iyi mekanistik modeller keşfediyorlar.
- **Stratejik Kıyaslama — Neden Tehdit Değil, Aksine Bizi Güçlendiren Bir Çapa?**

| Boyut | `GEMOT` (Imperial / Crick, Eyl 2026) | Bizim Ekosistemimiz (`NMI` + `Nature Astro` + `WerrSoma`) |
| :--- | :--- | :--- |
| **Veri / Fizik Alanı** | 1B / küçük tablo biyoloji ODE sistemleri ($\le 1.755$ ölçüm) | 2B/3B uzay-zaman sürekli alanları (PDE akışkanlar, faz ayrışması, `720` TIFF mikroskopi, `220` 3B kozmoloji snapshot'ı, uydu haritaları) |
| **Biçimsel Doğrulama** | Yok (yalnızca ampirik veri uyumu + MCP ayırımı) | **Core Lean 4.21.0 (`165 + 22 + 20` teorem, `0 sorry`) + `AST -> Lean 4` mutasyon kapısı (`%100` P/R)** |
| **Gürültü & Kısayol Kalkanı** | Yok | Analitik **`Lag-1` (`245x–396x`)**, **`Patch P6` (`%98.6` JUMP-CP)**, **çözünürlük/örnekleme kısayolu protokolü** |
| **Donanım / Silikon** | Yok (sadece bulut Python/MCP) | **`19/19` yeşil 180 nm `GF180MCU` ASIC + `iCE40UP5K` FPGA + `24-bayt` $O(1)$ refleks çekirdeği** |

- **Hemen Yapılacak Koruyucu Aksiyon:** `NATMACHINTELL-A26127966` hakem revizyonu geldiğinde (ve bundan sonraki tüm makalelerde) `GEMOT`'u şeffaf biçimde *"1B biyoloji ODE'lerinde paralel ajantik mekanistik keşif"* olarak atıflayıp yukarıdaki **4 net ayrıştırıcı üstünlüğümüzü** tek paragrafta sabitlemek.

---

## 3. Tam Yetkili 4-Sprint Uygulama Yol Haritası (30 Günlük Plan)

```mermaid
flowchart LR
    S1["Sprint 1 (Gün 1-5): Sen2Fire Uydu Yangın Pilotu + 24B CRC-16 + Patch P6/Lag-1"] --> S2["Sprint 2 (Gün 6-12): UAV-SEAD & NanoBench İHA Refleks Benchmark (SomaReflex)"]
    S2 --> S3["Sprint 3 (Gün 13-18): ISERA / Plan-S / Umut Demirezen Teknik Demo & Ortaklık Dosyası"]
    S3 --> S4["Sprint 4 (Gün 19-30): LifeLens/AstroSoma Biyosensör Köprüsü + GEMOT Revizyon Kalkanı"]
```

### Sprint 1 (Gün 1–5 — EN YÜKSEK ÖNCELİK): Uydu Orman Yangını Pilot Benchmark'ı (`Sen2Fire`)
Kamer Ali'nin doğrudan senden istediği (*"satellite imaging wildfire dataset'lerinde deneyelim, sen bence bunu yapabilirsin"*) görevini **5 gün içinde somut, tekrarlanabilir sonuçlarla** kapatır:
1. **Veri İndirme (`pcworm-root`, `251 GiB RAM`):** Açık lisanslı **`Sen2Fire`** (`2.466` adet `512×512` `Sentinel-2` 13-bant + `Sentinel-5P` yama, Zenodo `CC BY 4.0`) çekilir.
2. **Okunabilir Fizik + Kalkan Deneyi:**
   - `[Kaynak: Readable-Physics]` 77-aile okunabilir operatörler + **`Patch P6` (güneş parlaması / `0.2x–5.0x` radyometrik parlaklık kayması testi)** + **`Lag-1` (sensör gürültüsü & sıcak piksel testi)** vs. standart CNN/U-Net baseline (`FP32` & `INT8`).
   - **Kozmoloji dersimizi uyduya uygulamak:** Aynı yangın yamalarında uzamsal örnekleme/çözünürlük değişikliği testi (`10m -> 20m`) ile ağların kısayol mu gerçek termal/SWIR fiziği mi okuduğunu sınamak!
3. **Uzay Donanım & Protokol Köprüsü:**
   - `[Kaynak: NASA Space Apps 2026 — OrbitalSAR Reflex]` `24-bayt <IffffBBH CRC-16` alarm çerçevesi + `[Kaynak: WerrSoma / SomaOrbit]` `72-bayt` TMR SEU & `%50` bant/kanal kaybı stres testi + `iCE40UP5K` / `GF180MCU` tahmini güç (`mW`) ve gecikme (`<1 ms`) tablosu.
4. **Çıktı:** Kamer Ali'ye ve **ISERA / Dr. Umut Demirezen / Dr. Umut A. Yıldız** ekibine gösterilecek **100% doğrulanmış benchmark raporu + 300 DPI figürler + canlı demo betiği** (patentli `TR 2026/016633` sırları hariç tutulur!).

### Sprint 2 (Gün 6–12): İHA Anomali & Refleks Benchmark'ı (`UAV-SEAD` + `NanoBench`)
1. `UAV-SEAD` (`1.396` gerçek PX4 uçuşu) ve `syediu/nanobench` (`Crazyflie 2.1`) verilerini çekip `[Kaynak: WerrSoma]` **Faz 1 `SomaReflex`** (`<1 ms` deterministik refleks + `%50` sensör kaybı) ve `[Kaynak: Readable-Physics]` `Lag-1` anomali tespiti için gerçek uçuş benchmark'ı üretmek.
2. **Çift Kazanç:** Hem Kamer Ali ile ortak İHA/edge-AI demosu (ISERA `TURQ NPU` üzerinde çalışabilecek iş yükü), hem de `WerrSoma` Faz 1 / **TÜBİTAK 1812 BİGG & NATO DIANA** başvurusu için gerçek uçuş kanıtı!

### Sprint 3 (Gün 13–18): ISERA + Dr. Umut Demirezen + Dr. Umut A. Yıldız Ortaklık Paketi
1. Sprint 1 (Uydu Orman Yangını) + Sprint 2 (İHA Refleksi) bulgularını `[Kaynak: NASA Space Apps 2026 — AegisSat]` (KÜPSAT-01 TRL-7 uçuş mirası) ve `[Kaynak: Readable-Physics / EPC-GF180-V1]` (`19/19` yeşil 180 nm silikon sign-off) ile tek **2 sayfalık Executive Teknik Özet (TR + EN)** haline getirmek.
2. **Somut İş Birliği Teklifi (NDA Çerçevesinde):**
   - **Plan-S / Dr. Umut A. Yıldız tarafı:** 6U/3U CubeSat görevinde `24-bayt` `CRC-16` uydu orman yangını refleksi + `SomaOrbit` güvenli mod yardımcı işlemcisi (`TRL-4 -> TRL-7` yörünge/balon testi).
   - **ISERA (`TURQ NPU`) & Dr. M. Umut Demirezen tarafı:** Ağırlıksız `Patch P6 + Lag-1` ön-işleme IP bloğu + `WerrSoma-Core` nöromorfik refleks ortak entegrasyonu (Türkiye **ESA BIC / TÜBİTAK 1507 / NATO DIANA** ortak konsorsiyumu!).

### Sprint 4 (Gün 19–30): Biyosensör Hazırlığı (`LifeLens` / `AstroSoma`) & `GEMOT` Kalkanı
1. **Biyosensör:** Kamer Ali sağlık/NHANES/OpenMHC materyalini gönderdiğinde anında devreye girmek üzere `[Kaynak: NASA Space Apps 2026 — AstroSoma]` (`WERR-24`, NASA-STD-3001/AHA sınırları) + `Patch P6`/`Lag-1` 1B EKG/PPG kenar şablonunu hazırda bekletmek (LifeLens yama kıyaslama tablosuyla birlikte).
2. **`GEMOT` & Yayın Kalkanı:** `GEMOT` (`bioRxiv 2026.09.26.754619v1`) için 1 sayfalık karşılaştırmalı teknik notu `readable-physics-wm-bridge` içine işleyip `NATMACHINTELL-A26127966` revizyonuna hazır tutmak.
3. **Nature Astronomy SNAPP Takibi:** SNAPP portalı açıldığı an `8113903` mühürlü `AGINora` 5-dosya paketini sıfır gecikmeyle yüklemek.

---

## 4. Başlamak İçin 2 Net Karar Noktası

1. **Sprint 1'i (`Sen2Fire` uydu orman yangını pilotu — `pcworm-root` üzerinde indirme + `Patch P6`/`Lag-1` + okunabilir operatörler + `24-bayt` `CRC-16` benchmark'ı) hemen şimdi başlatayım mı?**
2. **Yeni uydu yangını / İHA çalışmalarını hangi repoda barındıralım?**
   - *Seçenek A (Önerilen):* `readable-physics-wm-bridge` içinde ayrı izole bir klasör (`wildfire_satellite_edge/` — tıpkı `cosmology_camels_audit/` gibi, Kamer Ali ile anında paylaşımlı).
   - *Seçenek B:* Mevcut `[Kaynak: NASA Space Apps 2026 — OrbitalSAR Reflex]` veya ayrı yeni bir özel repo (özellikle `WerrSoma` / `TR 2026/016633` patent sınırını temiz tutmak için `WerrSoma-Core` katmanı yalnızca açık arayüz / arayüz-sözleşmesi düzeyinde tutulur).
