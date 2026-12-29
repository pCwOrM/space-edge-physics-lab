# Sprint 5 Halk Diliyle Özet: Gerçek Çok-Günlü Uydu Orman Yangını Yayılımında (`WildfireSpreadTS`) 3 Kulvar Sınavı

**Tarih:** 30 Aralık 2026  
**İngilizce Tam Teknik Rapor:** [`results/SPRINT5_WILDFIRESPREADTS_REPORT.md`](SPRINT5_WILDFIRESPREADTS_REPORT.md)  
**Mühürlü Sonuç Dosyası:** [`results/sprint5/sprint5_wildfirespreadts_results.json`](sprint5/sprint5_wildfirespreadts_results.json) (`SHA-256: c2118be4...`)

---

## 1. Bu Sprinti Neden Yaptık?

İlk dört sprintte hem tek-kare uydu yangın tespitini (`Sen2Fire`), hem gerçek İHA uçuş arızalarını (`UAV-SEAD`, `NanoBench`), hem de 5 dolarlık FPGA silisyum sentezini doğruladık. Ancak Kamer Ali'nin de yerinde şekilde vurguladığı gibi, ortak geliştirdiğimiz **Okunabilir Fizik (`shape`, `along`, `Lag-1`, `Patch P6`)** operatörlerinin asıl doğal evi **uzay-zamansal (`2B + Zaman`)** alanlardır: yani bir yangının rüzgâr, nem, kuruluk, bitki örtüsü ve yamaç eğimi altında **bugünden yarına hangi yöne sıçrayacağını** tahmin etmek.

Bu yüzden Sprint 5'te ABD'deki gerçek orman yangınlarını kapsayan resmi **WildfireSpreadTS (2018-2021, Zenodo 8006177, 23 kanallı VIIRS + hava durumu + 24 saatlik rüzgâr tahmini + arazi eğimi)** veri setini doğrudan `pcworm-root` sunucumuza indirip katı bir **gelecek-yıl kör testi** kurduk:
- **Eğitim:** `2018 + 2019` yangınları (`31` gerçek yangın, `155` çok-günlü üçlü)
- **Doğrulama:** `2020` yangınları (`17` gerçek yangın, `96` üçlü)
- **Kör Test (hiç görülmemiş gelecek sezon):** `2021` yangınları (`14` gerçek yangın, `82` üçlü, **`1.343.488`** kesin piksel)

Ayrıca 2026 yılında literatürde (`Zenodo 21989741`) ortaya çıkan "çevre-halkası kısayolu" tuzağına düşmemek için bütün modelleri iki ayrı sınavdan geçirdik:
1. **Tüm Sahne Ertesi Gün Yangın Tahmini (`Full AP`)**
2. **Sadece Yeni Yanacak Sıçrama Cephesi (`Anti-Tautology Frontier AP`):** Bugün zaten yanan pikselleri tamamen dışlayıp, yangının yarın *ilk kez* sıçrayacağı yeni sınır şeridini (0,375-3,0 km) gerçekten bilip bilemediğimizi ölçtük.

---

## 2. Ne Sonuç Çıktı? (5 Rakip Aynı Pistte)

Karşılaştırmamızın adil olması için `247 KB` ağırlıklı derin öğrenme rakibimizi (`EdgeFireSpreadUNet`, `61.793` parametre) NeurIPS-2023 standartlarında `40` epoch eğiterek **`0,429` temiz AP** alan güçlü bir temel haline getirdik.

| Model / Kulvar | Ağırlık Hafızası | Temiz 2021 (`Full AP` / `Yeni Cephe AP`) | 5 Stres Ortalaması (`R1-R4`) (`Full AP` / `Yeni Cephe AP`) | 1-Çekirdek Hız (`p50`) | Radyasyon SEU (`BER = 1e-3`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Kalıcılık Halkası (Kısayol Ölçer)** | `0 B` | `0,395 / 0,222` | `0,390 / 0,221` | N/A | N/A |
| **Edge Spatiotemporal U-Net (`FP32`)** | `247.172 B` | `0,429 / 0,202` | `0,251 / 0,157` | `51,90 ms` | **`%100` çöküş (`AP = 0,011`, `F1 = 0,000`)** |
| **Kulvar 1: Ortak 2B+Zaman Fizik** | **`0 B` op. + `148 B`** | `0,439 / 0,229` | `0,411 / 0,212` | `21,31 ms` (`2,4x` hızlı) | `%2` çöküş (korumasız SRAM) |
| **Kulvar 2: Hibrit + Tam 3x TMR** | **`456 B` (3x TMR)** | **`0,440 / 0,233`** | **`0,426 / 0,227`** | `28,41 ms` (`1,8x` hızlı) | **`%0` çöküş (`%100` bit-birebir, 50/50)** |
| **Kulvar 3: Saf WERR Native** | **`24 B` (`72 B` TMR)** | `0,417 / 0,224` (`AUROC 0,970`) | `0,410 / 0,219` (`AUROC 0,970`) | **`11,95 ms` (`4,3x` hızlı)** | **`%0` çöküş (`%100` bit-birebir, 50/50)** |

![Sprint 5 WildfireSpreadTS Stres ve Yeni Yanacak Cephe Karşılaştırması](figures/fig9_sprint5_wsts_spatiotemporal_stress.png)

---

## 3. Sade Dille 5 Temel Keşif

1. **Derin U-Net "Yeni Yanacak Cephe" Testinde Basit Kalıcılığa Yenildi, Üç Kulvarımız da Geçti:**
   `247 KB` ağırlıklı U-Net, tüm sahneye bakıldığında (`0,429`) güçlü görünse de, bugün zaten yanan pikseller çıkarılıp yalnızca *yarın yeni yanacak sınır şeridine* bakıldığında (`0,202`) basit kalıcılık halkasının (`0,222`) bile gerisinde kaldı. Buna karşılık **1.670 kat küçük Kulvar 1 (`0,229`)**, **542 kat küçük Hibrit Kulvar 2 (`0,233`, Cephe F1'i U-Net'in `2,8` katı)** ve **10.299 kat küçük 24 baytlık Kulvar 3 (`0,224`)** hem kalıcılığı hem de U-Net'i geride bıraktı.
2. **Kara Kutu Yok: Yangını Yöneten Fiziksel Terimler Kendiliğinden İlk Sıraya Çıktı:**
   Kulvar 1'in `148` baytlık açık ağırlık tablosu okunduğunda en baskın belirleyicilerin doğrudan ortak `p16b.py` ve `families_74_77.py` operatörlerimiz olduğu görüldü: içbükey yangın ceplerinin hızla dolması (`shape2_bowl: +6,61`), makaslanmış yan kanatların yayılımı frenlemesi (`shape2_shear: -7,53`), iki gün üst üste aynı yöne yürüyen tutarlı cephe eğimi (`lag1_grad_consensus: +4,70`), cephe hızı (`dfire_dt_s2p5: +3,84`) ve jeodezik normal eğrilik (`along2_fnn_neg: +2,03`).
3. **Gerçek 2021 Uydu Verisinde Bile Hava Durumu Kopukluğunu Kulvar 2 Kendiliğinden Onardı:**
   - Sensör parlaklık/kalibrasyon kaymasında (`R1`, `0,2x-5,0x`), U-Net **`%90,7` çökerken** (`0,429 -> 0,040`), üç kulvarımız da **`0,000` kayıpla** ayakta kaldı (`P = 1,000`).
   - Çözünürlük yarıya düştüğünde (`R4`, `375 m -> 750 m`), U-Net **`%58,6` eridi** (`0,429 -> 0,178`); Kulvar 2 ise **`0,439` Full AP / `0,237` Cephe AP** ile neredeyse hiç etkilenmedi.
   - Gerçek temiz 2021 uydu karelerinde bile kare başına ortalama `1,04` eksik meteoroloji/uydu kanalı vardı; Kulvar 2'nin `[WerrSoma]` kardeş-kanal onarım refleksi bunları otomatik tamamladı. Kanalların `%50`'sini kasten kestiğimizde (`R3b`, ortalama `10,6` kopuk kanal), çıplak Kulvar 1 `0,361`'e düşerken **Kulvar 2 `+0,078` Full AP ve `+0,056` Cephe AP geri kazanarak `0,439 / 0,235` ile zirvede kaldı**.
4. **24 Baytlık Kulvar 3 Gürültü + Proton Parazitinde (`R2`) ve Hızda Birinci:**
   Kulvar 1 ve 2'den tamamen bağımsız çalışan `24` baytlık Saf WERR Native çekirdeği, tek çekirdekte U-Net'ten **`4,34` kat hızlı** (`11,95 ms` vs `51,90 ms`), %5 gürültü + %0,3 VIIRS sıcak-piksel proton parazitinde (`R2`) **`0,403` Full AP / `0,219` Cephe AP** ile tüm rakipleri geçti ve 6 rejimin tamamında **`0,970` genel AUROC** ile zirveye oturdu.
5. **Yörünge Radyasyonu (`SRAM SEU`) Altında Gece ile Gündüz Farkı:**
   `BER = 1e-5`'te (yaklaşık 20 bit hatası) çökmeye başlayan `247 KB` U-Net, `BER = 1e-4`'te **`%90`**, `BER = 3e-4` ve `1e-3`'te ise **`%100` tamamen çöktü (`F1 = 0,000`)**. Korumasız `152` baytlık Kulvar 1 `BER = 3e-4..1e-3` bandında `%2-4` çöküş yaşarken, **Tam-Ağırlık 3x TMR Korumalı Kulvar 2 (`456 B`, `3.648/3.648` tek-bit doğrulanmış)** ve **72 B TMR Kulvar 3 (`576/576`)** beş radyasyon seviyesinin tamamında **50 deneyin 50'sinde de (`%100,0`) tek bit kayıpsız** çalıştı ve her kare için `24` baytlık `CRC-16` (`192/192` hata yakalama) alarm paketi üretti.

![Sprint 5 En Baskın Okunabilir Fiziksel Terimler ve Monte Carlo Radyasyon SEU Eğrileri](figures/fig10_sprint5_wsts_interpretability_and_seu.png)
