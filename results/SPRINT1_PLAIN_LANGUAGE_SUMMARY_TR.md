# Sprint 1 Plain-Language Summary (TR): Uydu Orman Yangını Üç Kulvar Deneyi (`Sen2Fire`)

**Çalışma Reposu:** [`space-edge-physics-lab`](https://github.com/pCwOrM/space-edge-physics-lab)  
**Veri Seti:** Resmi `Sen2Fire` (Avustralya gerçek orman yangınları, 2.466 Sentinel-2 + Sentinel-5P uydu karesi, Zenodo `10881058`)  
**Teknik Rapor ve Mühürlü Sayılar:** [`SPRINT1_SEN2FIRE_3TRACK_REPORT.md`](SPRINT1_SEN2FIRE_3TRACK_REPORT.md) · [`sen2fire_3track_results.json`](sen2fire_3track_results.json) (`SHA-256: adee1ec048271a8fcad1195583a50f482533065e6183f46cfcd1c0744f39a782`)

---

## 1. Bu Deneyde Gerçekte Ne Yaptık?

Alçak yörüngede dönen küçük bir küp uydunun (ayakkabı kutusu boyutunda), ormanların üzerinden geçerken yangını büyümeden yakalayıp yere haber verdiğini düşünelim. Bu deneyde dört farklı sistemi birebir aynı resmi coğrafi bölünmede (`scene1+2` eğitim, `scene3` ayar, daha önce hiç görülmemiş `scene4` kör test: **504 gerçek uydu karesi**) ve uzayda gerçekten başa gelen 5 zorlu koşulda sınadık:

1. **Güneş parlaması / karanlık (`0.2x-5.0x`):** Görüntü parlaklığı bir anda 5 kat azalıyor ya da 5 kat artıyor.
2. **Sensör gürültüsü + kozmik ışın vuruşu:** Kameraya uzaydan proton çarpıp rastgele bembeyaz sahte sıcak noktalar ("sıcak piksel") yakıyor.
3. **Kameranın yarısının bozulması (`%50` bant kaybı):** Uydunun 12 renk/kızılötesi kanalından 6'sı aniden kararıyor.
4. **Bulanık / düşük çözünürlüklü kamera (`10 m -> 20 m`):** Görüntü 2 kat kabalaştırılıyor (modelin gerçekten yangını mı yoksa piksel dokusu kısayolunu mu okuduğu ölçülüyor).
5. **Çip belleğine radyasyon çarpması (SEU):** Uzay radyasyonu, uydunun belleğindeki `0` ve `1` bitlerinden bazılarını rastgele ters çeviriyor.

---

## 2. Hangi Kulvar Nerede Başarılı Oldu?

Tek bir "her şeyde tek kazanan" yerine, uzay mühendisliği açısından çok net ve öğretici bir iş bölümü ortaya çıktı: **Yörüngede anlık "yangın var, alarm çal!" kararında Kulvar 3 ve Kulvar 2, kendilerinden binlerce kat büyük klasik yapay zekâyı geride bıraktı.**

### Kulvar 3: Saf WERR (`track3_werr_native/`, yalnız `24 bayt` çekirdek / `72 bayt` TMR)
* **Kaynak:** `%100` bağımsız `[WerrSoma / SomaOrbit]` (Sabit-Depolamalı 24-Bayt $O(1)$ Prosedürel Sentez, `Q16.16` Karmaşık Kuadratik Sınır Dinamikleri $\partial\mathcal{M}$, $\mathbb{Z}/9\mathbb{Z}$ Modüler Kalan Halkası, GABAerjik E/I homeostazı; halka açık Zenodo v2.0.0 çekirdeği) + `[NASA Space Apps 2026: OrbitalSAR Reflex]` `24-bayt CRC-16` paketi. Kulvar 1'den sıfır kod alır.
* **Nerede birinci?** "Bu karede yangın var mı?" sorusunun yanlış alarm ile yakalama dengesini ölçen **`Patch AP` skorunda 6 testin 6'sında birinci** oldu (`0.586` temizde, `0.586` parlamada, `0.576` kozmik ışında, `0.586` yarım kamerada, `0.440` rastgele yarım kamerada, `0.580` bulanık kamerada). Kesin alarm F1 skorunda (`Patch F1`) 6 testin 5'inde birinci geldi (`0.590-0.600`).
* **Hız ve bellek:** Klasik yapay zekâdan neredeyse **10 bin kat küçük (`24 bayt` karşılık `238.436 bayt`)** ve **en hızlısı (`79.7 ms` karşılık `115.8 ms`)**. Güneş parlamasında ve kozmik ışın vuruşunda F1 skoru hiç düşmedi (`0.590`).

### Kulvar 2: Hibrit Birleşim (`track2_hybrid_fusion/`, `296 bayt`, `72 bayt` TMR kilitli)
* **Kaynak:** Kulvar 1 (`[Readable-Physics]`) + `[NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]` `24-bayt CRC-16` paketi + `[WerrSoma / SomaOrbit]` otonom `%50` bant-kaybı onarım refleksi ve `72-bayt` TMR kilidi.
* **Nerede birinci?** 5 farklı uzay kazasının tamamının **genel sıralama ortalamasında (AUROC `0.725`) tüm modellerin birincisi** oldu (`238 KB` Edge CNN `0.705`'te kaldı).
* **Neyi kanıtladı?** Kameranın yarısı bozulduğunda (`%50` yardımcı bant kaybı) tek başına Kulvar 1 `0.561`'e düşerken, Kulvar 2'deki `WerrSoma` onarım refleksi ölen kanalları komşu dalga boylarından telafi ederek skoru **`+17.5` puan kurtarıp `0.736`'ya** taşıdı. Kozmik ışın testinde de en yüksek AUROC'u (`0.721`) verdi.

### Kulvar 1: Ortak Okunabilir Fizik (`track1_joint_readable_physics/`, `0 bayt` operatör + `224 bayt` başlık)
* **Kaynak:** `[Readable-Physics / EPC-GF180-V1]` (Kamer Ali Yuksel, Volkan Dagli, Daghan Dagli: ağırlıksız okunabilir operatörler, `Patch P6`, `Lag-1`).
* **Nerede birinci?** Temiz havada (`0.751` AUROC), güneş parlamasında (`0.751`) ve bulanık `20 m` kamerada (`0.760`) **en yüksek genel ayrıştırma puanını** aldı; kamera sağlamken hiç sinir ağı ağırlığı saklamadan klasik yapay zekâyı geçti.
* **Sınırı:** Kameranın yarısı kapandığında korumasız oranların paydası bozulduğu için `0.561`'e geriledi; bu açık Kulvar 2 birleşimiyle kapandı.

### Klasik Yapay Zekâ Baz Modeli (`EdgeFireNet`, `238.4 KB` FP32 / `59.6 KB` INT8)
* **İyi olduğu tek yer:** `Sen2Fire` piksel etiketleri 1 km'lik MODIS duman+yangın poligonlarından türetildiği için yoğun duman altındaki geniş alanların piksel haritasını çizmede (`0.125` temiz piksel F1) yerel fizik kulvarlarından (`0.044-0.058`) daha önde kaldı.
* **Çöktüğü kritik yerler:**
  * **Güneş parlaması:** Alarm F1 skoru `0.521 -> 0.350`'ye, piksel F1 yarıya (`0.125 -> 0.069`) düştü.
  * **Kozmik ışın:** Yanlış alarm alanı yaklaşık 3 kat büyüdü, alarm F1 `0.382`'ye indi.
  * **Uzay radyasyonu (SEU):** Çip belleğindeki 1,9 milyon bitten sadece `166` tanesi ters döndüğünde (`BER = 1e-4`), klasik yapay zekâ **yazı-tura seviyesinin bile altına (`0.477` AUROC, `0.005` piksel F1) düşüp tamamen bozuldu.** Buna karşılık Kulvar 2 ve Kulvar 3'te `72-bayt` TMR `576/576` tek-bit hatasını birebir onardı, `24-bayt CRC-16` paketi `192/192` tek-bit hatasını yakaladı ve `13.6 MB`'lik ham uydu karesini **`567.979 kat` küçülterek** `24 baytlık` alarm paketine indirdi.

---

## 3. Tek Cümlede Uzay Operasyon Özeti

Küp uydunun üzerinde **Kulvar 3 (`24 bayt`)** veya **Kulvar 2 (`296 bayt`)** radyasyondan, güneş parlamasından ve kamera arızasından etkilenmeden anlık *"şurada yangın var"* alarmını `24 baytlık` korumalı paketle yere indirir; duman altındaki geniş alanın detaylı piksel haritası gerekiyorsa o kare yere indiğinde yer istasyonunda çizilir.

![Sprint 1 Uydu Yörünge Stres Kıyaslaması](figures/fig1_sen2fire_3track_orbital_stress.png)

![Sprint 1 Bellek Ayak İzi ve LEO Radyasyon SEU Denetimi](figures/fig2_sen2fire_footprint_and_seu.png)
