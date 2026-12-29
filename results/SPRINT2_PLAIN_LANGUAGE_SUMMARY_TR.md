# Sprint 2 Plain-Language Summary (TR): Gerçek İHA Uçuş Arızası ve Nano-Drone Üç Kulvar Deneyi (`UAV-SEAD` + `NanoBench`)

**Çalışma Reposu:** [`space-edge-physics-lab`](https://github.com/pCwOrM/space-edge-physics-lab)  
**Teknik Rapor ve Mühürlü Sayılar:** [`SPRINT2_UAV_3TRACK_REPORT.md`](SPRINT2_UAV_3TRACK_REPORT.md) · [`sprint2_uav_3track_results.json`](sprint2_uav_3track_results.json) (`SHA-256: 1c617ed09e43f87457c6e26e94b1264123cb512dab3e48df93ddad0df67a2a79`)

---

## 1. Bu Deneyde Gerçekte Ne Yaptık?

Bu kez uydudan inip gerçek insansız hava araçlarının (İHA) uçuş bilgisayarına girdik. İki ayrı gerçek 2026 veri setiyle toplam **1.362 gerçek uçuşu** test ettik:

1. **`UAV-SEAD` (`1.255` gerçek PX4 İHA uçuşu, 2018-2023):** Gerçek uçuşlarda yaşanan dış konum hatası, irtifa sapması, mekanik arıza ve GPS/küresel konum anomalilerini, daha önce hiç görülmemiş 28 ayrı uçuş günündeki 215 test uçuşunda (`4.835` zaman penceresi) sınadık.
2. **`NanoBench` (`107` gerçek 27 gramlık Crazyflie 2.1 nano-drone uçuşu):** Avuç içi kadar küçük bir drone hızlı manevralar yapıp pili düşerken, kart üzerindeki kendi konum kestirimcisi (EKF) gerçek konumdan `20 cm`'den fazla saptığında bunu **dış kamera olmadan, yalnız drone'un kendi sensörleriyle** yakalamaya çalıştık.

Ve tıpkı uzay deneyinde olduğu gibi, tüm modelleri (`64 KB` klasik derin 1B-TCN yapay zekâ + bizim 3 kulvar) 5 sert saha arızasının içine attık: sensör kalibrasyonunun 5 kat kayması (`0.2x-5.0x`), motor titreşimi + elektromanyetik parazit vuruşları (EMI), sensör kanallarının yarısının aniden kopması (`%50` sensör kaybı), örnekleme hızının yarıya düşmesi ve çip belleğinde bit hataları (SEU).

---

## 2. Hangi Kulvar Nerede Başarılı Oldu?

Üç büyük gerçek dünya testinin üçünde de (uydu `Sen2Fire` + PX4 `UAV-SEAD` + 27g `NanoBench`) aynı temiz tablo tekrarlandı:

### Kulvar 2 (Hibrit: Ortak Fizik + `WerrSoma` Onarım Refleksi + `24-bayt` Paket, `364-420 bayt`): "Saha Arızalarının Tartışmasız Genel Birincisi"
* **5 zorlu saha testinin ortalamasında her iki İHA verisinde de 1. oldu:** `UAV-SEAD`'de `0.640` AUROC (klasik yapay zekâ `0.615`), `NanoBench`'te **`0.958` AUROC** (klasik yapay zekâ `0.809`, yani **`+14.8` puan fark!**).
* **Sensörlerin yarısı koptuğunda mucizevi fark:** 27 gramlık drone'da sensörlerin yarısı rastgele koptuğunda klasik yapay zekânın F1 başarısı `0.841`'den `0.227`'ye, korumasız Kulvar 1'inki `0.148`'e çakılırken; Kulvar 2 bizim `WerrSoma` grup-içi onarım refleksi sayesinde **`0.968` AUROC ve `0.635` F1** ile uçuşu sapasağlam korudu. Üstelik klasik yapay zekâdan **158-175 kat daha küçük** bellekle.

### Kulvar 1 (Kamer Ali ile Ortak 1B Okunabilir Fizik, `0 bayt` operatör + `292-348 bayt` başlık): "Temiz ve Kalibrasyon Kaymalı Uçuşta Süper Keskin"
* `NanoBench` temiz uçuşta **`F1 = 0.969` (`%98.4` kesinlik, `%95.4` yakalama)** ile `64.8 KB` derin yapay zekâyı (`0.841`) **`+12.8` puan** geçti.
* Sensör ölçeği 5 kat kaydığında klasik yapay zekâ `UAV-SEAD`'de yazı-turaya (`0.540` AUROC), `NanoBench`'te `0.234` F1'e çökerken, Kulvar 1 **`0.691` AUROC (`UAV-SEAD`)** ve **`0.961` F1 (`NanoBench`)** ile neredeyse hiç etkilenmedi.
* Tek açığı sensörlerin yarısı sıfırlandığında korumasız kalması (`0.521` / `0.670`), bunu da doğrudan Kulvar 2 kapattı.

### Kulvar 3 (Saf WERR, yalnız `24 bayt` çekirdek / `72 bayt` TMR): "En Hızlı Uçuş Refleksi ve Elektromanyetik Parazit Şampiyonu"
* **Hız rekoru:** Tek bir işlemci çekirdeğinde **`628 mikrosaniye` (`saniyede 1.593 kez` kontrol döngüsü)** hızla çalıştı (`Edge TCN`'den 1,6 kat hızlı, `2.654 kat` daha küçük çekirdek!). Bu hızla en ucuz mikrodenetleyicide veya FPGA'da bile yüksek hızlı drone denetim döngüsüne doğrudan girer.
* **Elektromanyetik parazit (EMI) şampiyonu:** Motor titreşimi + ani `6 sigma` parazit vuruşları altında hem `UAV-SEAD`'de (`F1 = 0.332`, TCN `0.241`), hem `NanoBench`'te (**`AUROC = 0.946` ve `F1 = 0.365`**, TCN `0.151`) **tüm modellerin 1.'si** oldu.
* **Dürüst sınırı:** `NanoBench`'te motor PWM sayacı (`~40.000`) ile ivmeölçer (`~1.0`) çok farklı birimlerde aynı otobüste durduğu için sensörlerin yarısı rastgele koptuğunda tek global ölçekli Kulvar 3 `0.545` AUROC'a düştü; grup-içi onarım yapan Kulvar 2 ise `0.968`'de kaldı.

### Klasik Yapay Zekâ (`EdgeFlightTCN`, `62-65 KB`): "Temiz Laboratuvarda İyi, Sahada ve Radyasyonda Kırılgan"
* `UAV-SEAD` temiz uçuşta `0.707` AUROC / `0.369` F1 ile en yüksek temiz skoru aldı; ancak sensör ölçeği kaydığında `0.540` AUROC'a, EMI parazitinde `0.241` F1'e ve donanım bellek bit hatasında (`BER = 1e-3`) **her iki İHA verisinde de tamamen sıfıra (`0.000` F1)** çöktü. Kulvar 2 ve Kulvar 3'te ise `72-bayt` üçlü kilit `576/576` tek-bit hatasını onardı ve `24-bayt CRC-16` paketi `192/192` hatayı yakaladı.

---

## 3. Tek Cümlede Büyük Resim

İster alçak yörüngedeki bir küp uydu (`Sen2Fire`), ister tam boy bir PX4 İHA (`UAV-SEAD`), ister 27 gramlık bir nano-drone (`NanoBench`) olsun: **Kulvar 2 (Hibrit)** zorlu gerçek saha arızalarının 3'te 3 genel şampiyonu olurken, **Kulvar 3 (`24 bayt` Saf WERR)** en yüksek hızda (`1.593 Hz`) ve elektromanyetik parazit altında sarsılmaz bir donanım güvenlik kalkanı sunuyor.

![Sprint 2 İHA Stres Kıyaslaması](figures/fig3_sprint2_uav_stress_matrix.png)

![Sprint 2 İHA Bellek, Hız ve Donanım SEU Denetimi](figures/fig4_sprint2_uav_footprint_and_seu.png)
