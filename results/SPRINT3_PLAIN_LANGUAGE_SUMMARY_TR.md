# Sprint 3 Plain-Language Summary (TR): Bare-Metal C99 Hızı, 5 Dolarlık FPGA Silisyum Sentezi ve Radyasyon Çöküş Eğrileri

**Çalışma Reposu:** [`space-edge-physics-lab`](https://github.com/pCwOrM/space-edge-physics-lab)  
**Teknik Rapor ve Mühürlü Sayılar:** [`SPRINT3_HARDWARE_SILICON_REPORT.md`](SPRINT3_HARDWARE_SILICON_REPORT.md) · [`sprint3/sprint3_master_results.json`](sprint3/sprint3_master_results.json) (`SHA-256: cf3e6271d4c33be34a48a3bdcc3dd04ffde80de3f1c109aeff178fe3a36ec4f4`)

---

## 1. Sprint 3'te Ne Test Ettik?

İlk iki sprintte Python üzerinde şunu görmüştük: hem uyduda (`Sen2Fire`) hem gerçek İHA'larda (`UAV-SEAD` ve 27 gramlık `NanoBench`) bizim fizik + `WerrSoma` mimarimiz klasik derin ağlardan yüzlerce kat küçük bellekle zorlu saha arızalarını daha iyi atlatıyordu.

Sprint 3'te bu sonucu laboratuvar Python kodundan çıkarıp **gerçek uçuş bilgisayarı ve çip mühendisliği sınavına** soktuk:

1. **Saf C99 Gömülü Kod (Sıfır `malloc`):** Hiç dinamik bellek ayırmadan, standart bir drone veya küp uydu mikrodenetleyicisine doğrudan derlenecek saf C99 motorunu yazdık ve 5.776 gerçek İHA test penceresinde Python ile virgülden sonra sıfır farkla aynı sonucu verip vermediğini ölçtük.
2. **Gerçek Silisyum (Verilog RTL + 5 Dolarlık `iCE40UP5K` FPGA):** Çekirdeği donanım tanımlama dilinde (Verilog-2001) yazıp `iverilog` ile simüle ettik ve `Yosys 0.33` ile gerçek bir 5 dolarlık ultra düşük güçlü FPGA çipine (`Lattice iCE40UP5K`) sentezledik.
3. **İstatistiksel Dayanıklılık (5 Ayrı Eğitim Tohumu + 1.000 Bootstrap + 5 Noktalı Radyasyon Eğrisi):** "Belki şanslı bir rastgele eğitim denk geldi" itirazını kapatmak için klasik 1B-TCN derin ağını 5 farklı başlangıç tohumuyla yeniden eğittik, 1.000 eşleştirilmiş bootstrap örneğiyle %95 güven aralıklarını çıkardık ve 5 farklı donanım radyasyon seviyesinde (`BER = 1e-6` ile `1e-3` arası) 50 ayrı rastgele bit-bozulması deneyi yaptık.

---

## 2. Çıkan 4 Somut Sonuç

### 1) Saf C99 Motoru: `3,7 KB` Kod, Sıfır RAM, Saniyede `102.340` Karar
* `gcc -Os` ile derlenen saf C99 çekirdeği toplam **`3.759 bayt`** makine kodu (`.text`), **`0 bayt` statik RAM** (`.data = 0`, `.bss = 0`) ve **sıfır `malloc`** kullandı.
* `UAV-SEAD` (4.835 gerçek PX4 penceresi) ve `NanoBench` (941 gerçek Crazyflie penceresi) üzerinde Python ile **tam bit-birebir eşitlik (`max_abs_diff = 0.0`)** verdi.
* Tek bir işlemci çekirdeğinde **`9,77 mikrosaniye / pencere` (`102,34 kHz`)** (`UAV-SEAD`) ve **`22,84 mikrosaniye / pencere` (`43,78 kHz`)** (`NanoBench`) hızına ulaştı. Bu hız, klasik PyTorch derin 1B-TCN modelinden **49 ile 105 kat daha hızlı**.
* Çekirdeğin kendi Q16.16 karmaşık kuadratik sınır ($\partial\mathcal{M}$) + $\mathbb{Z}/9\mathbb{Z}$ karar katmanı tek başına **`22,4 - 23,3 nanosaniye`** sürüyor (saniyede ~43 milyon değerlendirme).

### 2) 5 Dolarlık `iCE40UP5K` FPGA'da %81 Boş Alan Bırakan Tam Çip
* `iverilog` donanım simülasyonunda 5 ayrı Lean 4 doğrulama vektörü (`5/5`), `72 bayt` TMR oylayıcısında tüm tek-bit hataları (`576/576`, %100) ve `24 bayt CRC-16` paket motorunda tüm tek-bit hataları (`192/192`, %100) eksiksiz geçti (`PASS`).
* Tek bir zaman-paylaşımlı 20x20 çarpıcı mimarisi sayesinde tüm entegre üst çip (`werr_space_edge_top`), gerçek `Yosys 0.33` sentezinde 5 dolarlık `iCE40UP5K` FPGA'nın yalnızca:
  * **`999 / 5.280` LUT4 mantık hücresini (%18,92)**,
  * **`174` flip-flop'unu (%3,30)**,
  * **`3 / 8` DSP çarpıcısını (%37,5)**,
  * **`0 / 30` Blok RAM'ini (%0,0)** tüketti.
* Kısacası çipin **%81'i ve tüm dahili belleği uçuş kontrolüne ve telsize tamamen boş kaldı**; değerlendirme süresi 50 MHz saatte yalnızca **`0,54 mikrosaniye` (`1,85 MHz`)**.

### 3) 1.000 Bootstrap Güven Aralığı: Fark Tesadüf Değil (`P = 1,000`)
* 27 gramlık `NanoBench` drone'unda Kulvar 2 (Hibrit), **4 ağır saha stresinin tamamında 1.000 bootstrap örneğinin 1.000'inde de (`P = 1,000`)** klasik derin TCN'yi istatistiksel olarak yendi (`R1` ölçek kayması `+0,211`, `R2` EMI `+0,216`, `R3a` %50 yardımcı sensör kaybı `+0,162`, `R3b` %50 rastgele sensör kaybı `+0,140` AUROC).
* Büyük PX4 İHA'larında (`UAV-SEAD`) Kulvar 2 yine ölçek kaymasında **`+0,131` (`P = 1,000`)** ve motor EMI darbesinde **`+0,048` (`P = 1,000`)** fark attı.
* Sadece `24 bayt` çekirdekli Kulvar 3 v2 bile `64-66 KB` derin TCN'yi her iki veri setinde sensör ölçek kaymasında (`P = 0,996` ve `P = 0,991`) ve `NanoBench` EMI parazitinde (`+0,185`, `P = 1,000`) geride bıraktı.

### 4) 5 Noktalı Radyasyon Eğrisi: `64 KB` Ağı Bitler Çökertirken `72 B` TMR Ayakta Kalıyor
* `UAV-SEAD` derin TCN'inde (`63,7 KB`) çip belleğinde henüz ortalama **5 bit** bozulduğunda (`BER = 1e-5`) ilk felaket çöküşleri (%10) başlıyor; `BER = 1e-3`'te (~503 bit dönmesi) denemelerin **%90'ında** model tamamen işlevsizleşiyor (`AUROC = 0,496`, `F1 = 0,019`).
* `NanoBench` derin TCN'inde (`66,4 KB`) aynı eğri `BER = 3e-4`'te **%80 çöküşe**, `BER = 1e-3`'te **%70 çöküşe** (`AUROC = 0,488`, `F1 = 0,041`) iniyor.
* Aynı `BER = 1e-3` radyasyon ortamında WERR `72 B` TMR bloğu (toplam 576 bit) ortalama 1 bitten bile az isabet alıyor (`0,58` bit) ve **%99,94** olasılıkla tüm parametreleri tek bit kayıpsız koruyor. 100.000 zorlamalı çok-bit Monte Carlo testinde bile 1 bit hatada **%100,00**, 2 eşzamanlı bit hatasında **%99,66**, 3 eşzamanlı bit hatasında **%98,89** tam kurtarma verdi.

---

## 3. Dürüst Mimari Çıkarım: İki Katman Birlikte Neden Daha Güçlü?

Sprint 3'te ayrıca tek başına `24 bayt` Kulvar 3'ün grup-bazlı ölçeklemeyle (`v2`), Kulvar 2'nin `%50` sensör kaybı performansına (`NanoBench 0,968`) tek başına erişip erişemeyeceğini dürüstçe sınadık. Erişemedi (`0,478-0,535`); çünkü `NanoBench`'te konum (metre), açı (derece) ve batarya (volt) gibi farklı fiziksel birimler aynı grupta yer aldığında, tek başına 24 baytlık özet kayıp kanalı telafi edemiyor; bunun için Kulvar 2'deki grup-içi kardeş sensör onarımı gerekiyor.

Böylece üç sprintin sonunda **birbirini tamamlayan iki katmanlı bir uçuş/uydu donanım mimarisi** netleşti:
* **Katman 1 (Mikrosaniye Altı Radyasyon-Dayanıklı Silisyum Refleksi, Kulvar 3):** 5 dolarlık `iCE40UP5K` FPGA'nın %19'unda (`0` BRAM) veya `3,7 KB` C99'da `102 kHz` hızla çalışan `72 B` TMR + `24 B CRC-16` güvenlik kalkanı.
* **Katman 2 (Sensör-Onaran Okunabilir Fizik, Kulvar 2 Hibrit):** Toplam `296-420 bayt` bellekle 3/3 gerçek havacılık-uzay verisinde (`Sen2Fire`, `UAV-SEAD`, `NanoBench`) en yüksek stres başarısını veren yüksek doğruluklu fizik motoru.

![Sprint 3 C99 Hızı ve iCE40UP5K FPGA Silisyum Sentezi](figures/fig5_sprint3_silicon_and_c99_hardware.png)

![Sprint 3 Eşleştirilmiş Bootstrap Güven Aralıkları ve Radyasyon SEU Eğrileri](figures/fig6_sprint3_multiseed_ci_and_seu_curves.png)
