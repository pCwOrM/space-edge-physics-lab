# Technical Roadmap & Aerospace Target Architecture (TR)

**Tarih:** 28-31 Aralık 2026  
**Kapsam:** Uydu orman yangını tespiti ve yayılımı (`Sen2Fire`, `WildfireSpreadTS`), gerçek İHA/mikrodron uçuş arıza refleksi (`UAV-SEAD`, `NanoBench`), sıfır-`malloc` C99 ve 5 dolarlık `Lattice iCE40UP5K` FPGA silisyum sentezi ile canlı **Space-Edge Mission Cockpit** yol haritası.

---

## 1. Üç Kulvarlı Mimari ve Açık Kaynak Sınırları

- **Kulvar 1 (`[Readable-Physics / EPC-GF180-V1]`):** Ağırlıksız okunabilir 2B/1B fizik operatörleri (`shape(g)`, `along(g)`, `Lag-1`, `Patch P6`), ölçek değişmezliği ve biçimsel Lean 4.21.0 doğrulaması.
- **Kulvar 2 (Hibrit Füzyon):** Kulvar 1 operatörleri + `[WerrSoma / SomaOrbit]` açık Zenodo v2.0.0 arayüzü (`DOI: 10.5281/zenodo.25570131`, `%50` sensör/bant onarımı, GABA yumuşak şönt, Tam-Ağırlık 3x TMR) + `[NASA Space Apps 2026: OrbitalSAR Reflex & AegisSat]` `24-bayt <IffffBBH CRC-16` alarm çerçevesi.
- **Kulvar 3 (Saf WERR Native):** Kulvar 1/2'den tamamen bağımsız `24-bayt` çekirdek / `72-bayt` TMR Q16.16 Karmaşık Kuadratik Sınır Dinamikleri ($\partial\mathcal{M}$) ve $\mathbb{Z}/9\mathbb{Z}$ Modüler Kalan Halkası.

*(Gizli donanım/imalat ayrıntıları bu açık repoda yer almaz; yalnızca NDA kapsamında paylaşılır.)*

---

## 2. Tamamlanan 5 Mühendislik Sprinti + Canlı Kokpit

1. **Sprint 1 (`Sen2Fire`, 2.466 Sentinel-2/5P karosu):** Kör `scene4` testinde Kulvar 2 (`296 B`) `0,725` stres AUROC ile `238 KB` Edge CNN'i (`0,705`) geçti; Kulvar 3 (`24 B`) hızda (`79,7 ms`) ve AP'de lider oldu.
2. **Sprint 2 (`UAV-SEAD` 1.255 PX4 uçuşu + `NanoBench` 107 Crazyflie 2.1 uçuşu):** `NanoBench`'te Kulvar 2 `0,958` stres AUROC ile `66 KB` 1B-TCN'i (`0,809`, `4/4 P = 1,000`) geçti.
3. **Sprint 3 & 4 (Sıfır-`malloc` C99 + 5 Dolarlık `Lattice iCE40UP5K` FPGA):** Toplam `< 10 KB` flash, `0 B` statik RAM, `89,1 / 23,0 / 20,4 kHz` tek-çekirdek hız; Birleşik Çift Katmanlı çip tek 5$ FPGA'da `1.436 / 5.280 SB_LUT4 (%27,2)`, `4/8` DSP, `0/30` BRAM (`%72,8` boş) ve `BER = 1e-3` radyasyonda `50/50` `%0` çöküş.
4. **Sprint 5 (`WildfireSpreadTS`, 2018-2021 Kör 2021 Sezonu):** `40` epoch eğitilmiş `247 KB` U-Net yeni yanacak cephede (`0,202`) basit kalıcılığa (`0,222`) yenilip radyasyonda `%100` çökerken; Kulvar 2 (`456 B` Tam 3x TMR) `0,440 / 0,233` temiz, `0,426 / 0,227` stres AP ve `50/50` `%0` çöküşle birinci oldu.
5. **Canlı Space-Edge Mission Cockpit:** https://pcworm.github.io/space-edge-physics-lab/ (`1440px / 768px / 390px` mobil tam uyumlu, `EN/TR`, `60sn Rehberli Tur`, gerçek 2021 yangın + 27g İHA + 5$ FPGA kalıp haritası).

---

## 3. Sonraki Açık Araştırma ve İş Birliği Alanları

- **Uydu & Kenar NPU Ortak Pilotları (`Plan-S`, `ISERA TURQ NPU`, `OroraTech`-sınıfı LEO görevleri):** `24-bayt CRC-16` yangın refleks katmanı + `< 10 KB` C99 / `1.436 LUT4` RTL ön-işleme entegrasyonu.
- **Kenar Kamera & Orman Devriye İHA (`PyroNear`) + Endüstriyel Termal Video (`FLIR` / Lazer Isıl İşlem):** Yüksek kare hızlı termal videolarda `Lag-1` + `Patch P6` sıcak-nokta anomali testi.
- **Giyilebilir Biyosensör & Kardiyoloji (`BIOWM`, `OpenRing`, `OpenEarable`):** Düşük güçlü biyosensör kenar doğrulaması.
