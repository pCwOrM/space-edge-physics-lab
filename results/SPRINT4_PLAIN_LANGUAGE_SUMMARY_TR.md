# Sprint 4 Plain-Language Summary (TR): Üç Kulvarın Tamamı C99'da, Tek 5 Dolarlık FPGA'da Çift Katmanlı Çip ve Tam-Ağırlık Radyasyon Zırhı

**Çalışma Reposu:** [`space-edge-physics-lab`](https://github.com/pCwOrM/space-edge-physics-lab)  
**Teknik Rapor ve Mühürlü Sayılar:** [`SPRINT4_ALL3_HARDWARE_SILICON_REPORT.md`](SPRINT4_ALL3_HARDWARE_SILICON_REPORT.md) · [`sprint4/sprint4_all3_hardware_results.json`](sprint4/sprint4_all3_hardware_results.json) (`SHA-256: 83c05f555e64045e5fe3a4cf637b7f1adc8a51cfb6591b42837b18b4799f9a16`)  
**Ortaklık / Donanım Yönetici Özeti (EN + TR):** [`docs/SPACE_EDGE_EXECUTIVE_HARDWARE_BRIEF_EN_TR.md`](../docs/SPACE_EDGE_EXECUTIVE_HARDWARE_BRIEF_EN_TR.md)

---

## 1. Sprint 4'te Neyi Tamamladık?

Sprint 3'te yalnız Kulvar 3'ü (`24 B`) saf C99 ve 5 dolarlık FPGA'ya indirmiştik. Sprint 4'te iki kritik eksiği tamamen kapattık:

1. **Kulvar 1 ve Kulvar 2'yi de sıfır-`malloc` saf C99'a ve gerçek 5 dolarlık FPGA silisyumuna indirdik.** Böylece 3 kulvarın tamamı ilk kez gerçek mikrodenetleyici hızı ve gerçek FPGA mantık hücresi bütçesiyle yan yana çıktı.
2. **Kulvar 2'nin tüm doğrusal ağırlıklarını da 3x TMR kilit altına aldık (`900-1.068 bayt`).** "Tamam Kulvar 3'ün 72 baytı radyasyona dayanıyor da, Kulvar 2'nin 300 baytlık ağırlıkları uzay radyasyonunda bozulursa ne olur?" sorusunu 50 tekrarlı 5 kademeli Monte Carlo bit-bozulması deneyiyle doğrudan test ettik.

---

## 2. Çıkan 3 Büyük Sonuç

### 1) Üç Kulvarın Tamamı `< 10 KB` Saf C99 Flash'ta, Sıfır RAM ve `6-89 kHz` Hızda
* `gcc -Os` ile derlenen sıfır-`malloc` C99 kodu toplam **`6.209 bayt`** (Kulvar 1 + Kulvar 2) ve **`3.759 bayt`** (Kulvar 3) tuttu; statik RAM kullanımı her ikisinde de **`0 bayt`**.
* 5.776 gerçek İHA penceresinde (temiz ve `%50` sensör kopması dahil) Python ile fark **`0.0` ile `8,9e-8`** (float32 tek-bit yuvarlama sınırı) çıktı.
* Tek işlemci çekirdeğinde gerçek zamanlı hızlar (`UAV-SEAD` / `NanoBench`):
  * Klasik PyTorch 1B-TCN: `0,97 kHz` / `0,89 kHz`
  * **Kulvar 1 (Ortak Okunabilir Fizik, C99):** **`23,03 kHz`** (`43,4 us`) / **`8,15 kHz`** (`122,6 us`) -> TCN'den **9-24 kat hızlı**
  * **Kulvar 2 (Hibrit + Tam TMR, C99):** **`20,42 kHz`** (`49,0 us`) / **`6,77 kHz`** (`147,7 us`); sensörlerin yarısı koptuğunda aktif onarım çalışırken bile **`14,39 kHz` / `5,91 kHz`**!
  * **Kulvar 3 (Saf WERR `24 B`, C99):** **`89,12 kHz`** (`11,2 us`) / **`47,41 kHz`** (`21,1 us`) -> TCN'den **53-92 kat hızlı**

### 2) Tek Bir 5 Dolarlık `iCE40UP5K` FPGA'da Hem Kulvar 2 Hem Kulvar 3 Birlikte Sığdı
`iverilog` simülasyonunda 4 kat ölçek değişmezliği, `%50` kanal onarımı, `-4000` EMI darbesinin sıfırlanması, `48/48` akan ağırlık TMR kurtarması ve çift katmanlı refleks hakemi eksiksiz geçti (`PASS`). Gerçek `Yosys 0.33` sentez sonuçları:

* **Kulvar 1 (`track1_readable_physics_top`):** `471 / 5.280 LUT4` (**%8,92**), `1 / 8` DSP, `0` BRAM -> **Sığdı (%91 boş)**
* **Kulvar 2 (`track2_hybrid_space_edge_top`):** `665 / 5.280 LUT4` (**%12,59**), `1 / 8` DSP, `0` BRAM -> **Sığdı (%87 boş)**
* **Kulvar 3 (`werr_space_edge_top`):** `999 / 5.280 LUT4` (**%18,92**), `3 / 8` DSP, `0` BRAM -> **Sığdı (%81 boş)**
* **Birleşik Çift Katmanlı Uzay-Kenar Çipi (`werr_dual_tier_avionics_top`):** Hem Katman A (Kulvar 3) hem Katman B (Kulvar 2) birlikte yalnızca **`1.436 / 5.280 LUT4` (%27,20)**, **`4 / 8` DSP (%50)** ve **`0 / 30` BRAM (%0)** tüketti. Yani tek bir 5 dolarlık çipin **%72,8'i ve tüm dahili belleği hâlâ uçuş kontrolüne boş kaldı**.

### 3) Tam-Ağırlık 3x TMR Farkı: Korumasız `300 B` Bile Çökerken Tam-TMR `%100` Ayakta
Ağır alçak yörünge radyasyonu seviyesinde (`BER = 1e-3`, her denemede rastgele SRAM bit dönmesi):
* **Klasik 1B-TCN (`64-66 KB`):** Denemelerin **%70-90'ında** tamamen çöktü (`AUROC ~ 0,49`, `F1 = 0,02-0,04`).
* **Korumasız Kulvar 1 (`296-352 B`, TMR yok):** Küçücük belleğe rağmen üs bitine gelen isabetler yüzünden denemelerin **%4-6'sında** çöktü ve `NanoBench` F1'i `0,969`'dan `0,883`'e geriledi.
* **Tam-Ağırlık 3x TMR Kulvar 2 (`900-1.068 B`, TCN'den 62-71 kat küçük):** Her denemede 3 kopyaya ortalama `6,7-8,5` bit hatası düşmesine rağmen, 50 deneyin **50'sinde de (%100,0)** tek bit kayıpsız iyileşti (`%0,0` çöküş, `NanoBench AUROC = 0,972`, `F1 = 0,961`).
* **Kulvar 3 (`72 B` TMR):** 50 deneyin **50'sinde de (%100,0)** tek bit kayıpsız ayakta kaldı.

---

## 3. Tek Cümlede Büyük Resim

Artık elimizde yalnız Python'da çalışan bir fikir değil; **üç gerçek havacılık-uzay verisinde kanıtlanmış**, **`< 10 KB` saf C99 kodunda `6-89 kHz` çalışan**, **tek bir 5 dolarlık FPGA'nın yalnızca %27'sine `0` BRAM ile sığan** ve **ağır yörünge radyasyonunda %0 çöküş veren** uçtan uca bir uzay-kenar donanım mimarisi var.

![Sprint 4 Üç Kulvar C99 Hızı ve Çift Katmanlı FPGA Matrisi](figures/fig7_sprint4_all3_c99_and_dual_tier_fpga.png)

![Sprint 4 Tam-Ağırlık 3x TMR vs Korumasız SRAM SEU Eğrileri](figures/fig8_sprint4_full_tmr_seu_all_tracks.png)
