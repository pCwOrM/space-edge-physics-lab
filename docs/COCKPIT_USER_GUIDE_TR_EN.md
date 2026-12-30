# Space-Edge Mission Cockpit: Kullanım Kılavuzu ve 60 Saniyelik Canlı Sunum Rehberi (TR / EN)

**Canlı Web Kokpit (GitHub Pages):** https://pcworm.github.io/space-edge-physics-lab/  
**Çevrimdışı Kokpit Dosyası:** [`demo/index.html`](../demo/index.html)  
**UX & Mobil Doğrulama Raporu:** [`results/COCKPIT_UX_VERIFICATION_REPORT.md`](../results/COCKPIT_UX_VERIFICATION_REPORT.md)  
**Gerçek Veri Üretici (Sunucu):** [`demo/export_real_cockpit_data.py`](../demo/export_real_cockpit_data.py)  
**Mühürlü Veri Kaynakları:** `WildfireSpreadTS` (2018-2021, `Zenodo 8006177`, Sprint 5 `SHA-256: c2118be4...`), `NanoBench` (27g Crazyflie 2.1, `arXiv:2603.09908`), `UAV-SEAD` (`arXiv:2602.13900`), `Sen2Fire` (`Zenodo 10881058`), `Lattice iCE40UP5K` Yosys 0.33 & C99 (Sprint 4 `SHA-256: 83c05f55...`)

---

## 1. Hızlı Başlangıç (Türkçe)

Kokpit hiçbir harici sunucu veya kurulum gerektirmeden doğrudan tarayıcıda (masaüstü, tablet veya cep telefonu) çalışır. Tüm yangın haritaları, radyasyonla bozulmuş ağırlık çıktıları, 24 baytlık CRC-16 paketleri ve 27 gramlık İHA uçuş eğrileri **sentetik animasyon değil**, `pcworm-root` üzerinde mühürlenmiş gerçek deney çıktılarıdır.

### Nasıl Açılır?
1. **Canlı Web Linki (GitHub Pages):** https://pcworm.github.io/space-edge-physics-lab/ adresini masaüstü, tablet veya cep telefonunda doğrudan açın.
2. **Tek Tıkla Çevrimdışı Açılış:** [`demo/index.html`](../demo/index.html) dosyasını Chrome, Edge, Safari veya Firefox ile doğrudan açın.
3. **Yerel HTTP Sunucusu (Sunum / Geliştirme İçin):**
   ```powershell
   python -m http.server 8765 --directory demo
   ```
   Ardından tarayıcıda `http://127.0.0.1:8765/` adresini açın.
3. **Dil Değiştirme:** Sağ üstteki `EN / TR` düğmesiyle (veya klavyeden `L` tuşuyla) tüm arayüzü, grafikleri ve rehberli turu anında Türkçe veya İngilizceye çevirebilirsiniz.

### Üç Ana Görev Sekmesi

| Sekme | Ne Gösterir? | Kimin Aradığı Kanıt? |
| :--- | :--- | :--- |
| **1. Uydu Yangın (2B+Zaman)** | Hiç görülmemiş 3 gerçek 2021 ABD orman yangınında (`WildfireSpreadTS`) sol ekranda `247 KB` Edge U-Net, sağ ekranda seçilebilir **Kulvar 2 (`456 B` Tam TMR)**, **Kulvar 1 (`148 B`)** veya **Kulvar 3 (`24 B`)** canlı yarışır. | `Plan-S`, `OroraTech` sınıfı uydu ekipleri, uzaktan algılama ve iklim araştırmacıları. |
| **2. İHA Aviyonik (27g Drone)** | Gerçek 27g Crazyflie 2.1 (`NanoBench`) uçuşunda, yalnızca dahili sensörlerle Vicon doğrulamalı EKF sapmasını (`> 0,20 m`) yakalayan canlı zaman çizelgesi. | Otonom İHA, mikrodron ve aviyonik uçuş kontrol ekipleri. |
| **3. 5$ Silisyum & C99 Çip** | Gerçek `Yosys 0.33` senteziyle tek 5 dolarlık `Lattice iCE40UP5K` FPGA kalıp haritası (`1.436 / 5.280 SB_LUT4 [%27,2]`, `0` Blok RAM, `%72,8` boş) + sıfır-`malloc` C99 `89,1 kHz` hız grafiği + 4/4 havacılık-uzay defteri. | `ISERA (TURQ NPU)`, Dr. M. Umut Demirezen, Dr. Umut A. Yıldız ve donanım/ASIC mimarları. |

### Ergonomi, Mobil Kullanım ve Klavye Kısayolları
- **Eşzamanlı Piksel İnceleyici:** Masaüstünde haritanın üzerinde gezinirken (veya mobilde herhangi bir noktaya dokunduğunuzda) her iki ekranda ortak artı imleci belirir ve o pikselin **U-Net tahmini**, **bizim motorun tahmini** ile **Yeni Yanacak Cephe** bilgisini anlık gösterir.
- **Etkileşimli 24-Bayt CRC-16 Paketi:** Alt paneldeki 24 bayttan herhangi birine tıklayarak (veya `Rastgele bit boz` düğmesiyle) tek bitlik gerçek radyasyon hatası verin; canlı CRC-16 doğrulayıcı hatayı anında yakalar (`192/192`), `3x TMR oylama onar` düğmesi biti eksiksiz geri getirir.
- **X-Ray Okunabilir Fizik Merceği:** Sağ paneldeki mercek seçicisinden `shape2_bowl (+6,61)`, `shape2_shear (-7,53)`, `lag1_grad_consensus (+4,70)` ve `along2_fnn_neg (+2,03)` haritalarını doğrudan gerçek yangın üzerine bindirerek kara kutu olmadığını kanıtlayın.
- **Klavye Kısayolları:** `1` Uydu Yangın, `2` İHA Aviyonik, `3` 5$ Silisyum Çip, `S` Güneş Fırtınası (`BER 1e-3`) aç/kapat, `R` Temiz yörüngeye sıfırla, `L` `EN/TR` dil değiştir.
- **Mobil Uyum:** `390x844` telefon ekranlarında bölünmüş ekran otomatik alt-alta yüksek kontrastlı tek sütuna geçer, tüm dokunma hedefleri rahat parmak erişimi için genişletilir ve yatay taşma oluşmaz.

---

## 2. İş Ortağı Toplantıları İçin 60 Saniyelik Canlı Sunum Akışı

Sağ üstteki **`60sn Rehberli Tur` (`60s Guided Demo`)** düğmesine tıkladığınızda kokpit bu 6 adımı otomatik oynatır:

1. **Temiz 2021 Kör Yangın (`0-10 sn`):** Gerçek 2021 ABD yangınında `247 KB` U-Net'in yeni yanacak cephede (`0,202`) basit kalıcılığa (`0,222`) yenildiğini, `456 B` Kulvar 2'nin ise (`0,440` Full / `0,233` Cephe) birinci çıktığını gösterin.
2. **Sensör Kalibrasyon Kayması (`10-20 sn`):** `Sensör kayması (0.2x-5x)` seçin. Sol paneldeki U-Net `%90,7` çökerken (`0,040`), sağ panelde tek piksel kıpırdamaz (`0,000` kayıp, `P = 1,000`).
3. **%50 Uydu/Hava Durumu Kopması (`20-30 sn`):** `%50 rastgele bant kaybı` seçin. Kulvar 2 `[WerrSoma]` kardeş-kanal onarımının kare başına `10,6` kopuk kanalı canlı onarıp `0,439 / 0,235` AP koruduğunu gösterin.
4. **Güneş Fırtınası (`30-42 sn`):** Turuncu **`Güneş fırtınası vur (BER 1e-3)`** düğmesine basın. Sol paneldeki `247 KB` U-Net `~1.981` bit hatasıyla tamamen çöker (`F1 = 0,000`), sağ paneldeki `456 B` Tam-Ağırlık 3x TMR ise `50/50` sıfır hata verir. Hemen altındaki 24 baytlık pakette bir bayta tıklayıp canlı CRC-16 yakalamasını gösterin.
5. **X-Ray Kara Kutu Testi (`42-50 sn`):** Sağ panelde `X-Ray: shape2_bowl (+6,61)` seçerek kararın hangi fiziksel yangın cebinden geldiğini gösterin.
6. **5 Dolarlık Çip Finali (`50-60 sn`):** `5$ Silisyum & C99 Çip` sekmesine geçin: `Edge U-Net` çipe sığmazken Birleşik Çift Katmanlı mimarinin tek 5 dolarlık `iCE40UP5K` çipinde yalnızca `%27,2` mantık hücresi (`1.436 LUT4`) ve `0` Blok RAM kullandığını, C99'da `89,1 kHz` hıza ulaştığını göstererek sunumu kapatın.

---

## 3. Quick Start & Technical Reference (English)

### Launching the Cockpit
- **Offline:** Open [`demo/index.html`](../demo/index.html) directly in any modern browser. Zero build step or internet connection required (web fonts fall back cleanly to system sans/mono offline).
- **Local Server:** `python -m http.server 8765 --directory demo`, then open `http://127.0.0.1:8765/`.
- **Re-exporting Real Data (on `pcworm-root`):** Run `python demo/export_real_cockpit_data.py` to rebuild `demo/cockpit_data.js` directly from the official `WildfireSpreadTS` (2018-2021) and `NanoBench` (107 flights) datasets using the exact sealed Sprint 5 (`SEED=20261230`) and Sprint 2 (`SEED=20261229`) protocols.

### Interactive Verification Features
- **Split-Screen Orbital Wildfire Arena:** Compares the 40-epoch `247,172 B` `EdgeFireSpreadUNet` directly against Track 1 (`0 B` ops + `148 B` head), Track 2 (`456 B` Full-Weight 3x TMR + `[WerrSoma]` sibling healing + `24 B CRC-16`), and Track 3 (`24 B` core / `72 B` TMR, `11.95 ms`, `4.34x` faster) across 3 blind 2021 wildfires, all 6 stress regimes (`R0-R4`), and 5 real IEEE-754 SRAM SEU bit-flip levels (`BER = 0` to `1e-3`).
- **Live Synchronized Crosshair:** Hover or tap either map to compare pixel-level probabilities and verify newly-burned frontier pixels (`fire_t == 0`, `y_{t+1} == 1`).
- **Interactive 24-Byte `<IffffBBH CRC-16` Frame:** Click any byte to inject a real single-bit SEU flip; live JavaScript IEEE CRC-32-low16 catches every corrupted frame (`192/192`), and 3x TMR majority voting restores the exact packet.
- **27g Crazyflie Avionics Playback:** Play or scrub a real unseen `NanoBench` flight (`100 Hz`, 27 onboard sensors only) across nominal flight, `5x` IMU drift, rotor EMI, `50%` sensor bus loss, and `BER = 1e-3` SRAM SEU.
- **$5 Lattice `iCE40UP5K` Die Floorplan & Bare-Metal C99 Meter:** Inspect exact `Yosys 0.33` cell counts (`1,436 / 5,280 SB_LUT4 [27.2%]`, `4/8 SB_MAC16`, `0/30 BRAM`) and `gcc 13.3 -Os` zero-malloc C99 throughput (`9,968 B` total ROM, `0 B` `.data/.bss`, `89.1 kHz` / `20.4 kHz` vs `0.97 kHz` PyTorch).

### Keyboard Shortcuts & Accessibility
- `1` / `2` / `3`: Switch between LEO Wildfire, UAV Avionics, and `$5` Silicon Die views.
- `S`: Toggle `BER = 1e-3` Solar Storm radiation injection on Wildfire view.
- `R`: Reset Wildfire view to clean nominal orbit.
- `L`: Instant `EN / TR` language toggle.
- Full keyboard focus rings, ARIA tab/radiogroup/live-region roles, WCAG AA contrast (`>= 4.5:1`), `>= 13px` readable typography, and `@media (prefers-reduced-motion: reduce)` support.
