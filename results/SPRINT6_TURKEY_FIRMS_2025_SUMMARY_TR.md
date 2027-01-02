# Türkçe Özet: 2025 Yazı Türkiye Orman Yangınları Sıfır-Eğitim Testi ve Yönetici Kokpiti

**Canlı Yönetici & Rektör Sunum Kokpiti:** `https://pcworm.github.io/space-edge-physics-lab/executive.html`  
**Tam Mühendislik Kokpiti (Korundu):** `https://pcworm.github.io/space-edge-physics-lab/`  
**Mühürlü Sonuç Dosyası:** [turkey_firms_2025_results.json](sprint6_turkey_firms/turkey_firms_2025_results.json) (`SHA-256: 4ba7152218edd80f104e7b7c1a8d92e544b9b1e633f9ac5fc1221a46ae6cb80c`)

---

## Ne Test Ettik?

ABD 2018-2020 uydu verisinde eğitilmiş ve **Türkiye verisini hiç görmemiş** 4 modeli (247 KB Derin Ağ U-Net + bizim 148 B Fizik, 456 B Hibrit TMR ve 24 B WERR motorlarımız) doğrudan **2025 yazının 7 büyük Türkiye orman yangınında** sıfır yeniden eğitimle yarıştırdık:
- **İzmir (Çeşme / Seferihisar / Urla):** 30 Haziran - 5 Temmuz 2025 (`23.739 MW` toplam FRP, `478` VIIRS tespiti)
- **Çanakkale / Tekirdağ (Gelibolu / Şarköy):** 15 - 17 Temmuz 2025 (`14.287 MW` FRP)
- **Sakarya / Bilecik (Taraklı / Geyve / Göynük):** 27 - 30 Haziran 2025 (`11.382 MW` FRP)
- **Bilecik / Sakarya (Osmaneli / Geyve 2. Dalga):** 21 - 24 Temmuz 2025 (`7.766 MW` FRP)
- **Karabük (Safranbolu / Ovacık):** 23 - 27 Temmuz 2025 (5 gün kesintisiz, `6.350 MW` FRP)
- **Bursa (Orhaneli / Harmancık):** 27 - 29 Temmuz 2025 (`4.840 MW` FRP)
- **İzmir (Ödemiş / Tosunlar / Beydağ):** 1 - 4 Temmuz 2025 (`2.082 MW` FRP)

Her yangın için gerçek **NASA FIRMS VIIRS-SNPP (375 m)** uydu kayıtları, gerçek **Open-Meteo ERA5** günlük rüzgar/sıcaklık/nem verisi ve gerçek **SRTM 90 m** Türkiye arazi yükseklik/eğim haritası kullanıldı (`11` çok-günlü geçiş, `180.224` piksel, `404` ertesi gün yeni yanan piksel).

---

## Temel Bulgular

1. **Sıfır Türkiye Eğitimiyle Kıta Transferi:** 247 KB derin ağ (U-Net) Türkiye'nin 2025 Akdeniz/Ege yangınlarında temiz görüşte bile `0,834 AUROC / 0,050 AP / F1 = 0,000` düzeyinde kalırken, **456 baytlık Hibrit motorumuz `0,957 AUROC / 0,072 AP / F1 = 0,150`** (yeni yanan cephede `0,804` vs `0,686` AUROC), 148 B Fizik `0,957 AUROC / 0,070 AP` ve **24 baytlık WERR çekirdeği bile `0,951 AUROC / 0,059 AP`** ile 247 KB derin ağı geride bıraktı.
2. **Güneş Parlaması ve Sensör Kaymasında 12 Kat Fark:** Güneş parlamasında (0,2x-5,0x kalibrasyon kayması) 247 KB derin ağın AP skoru `%88` eriyerek `0,006`'ya (`0,690 AUROC`) düştü; Hibrit motorumuz `Patch P6` ölçekten bağımsız fizik operatörleriyle **`0,072 AP / 0,957 AUROC` (`12,0 kat` üstün)** değerini hiç kaybetmeden korudu.
3. **Radyasyon Fırtınasında 50/50 Hayatta Kalma:** `BER = 1e-3` bellek bit hatasında 247 KB derin ağ `50/50` denemede tamamen çöktü (`F1 = 0,000`), buna karşılık 456 B Hibrit (3x TMR) ve 24 B WERR (72 B TMR) **`50/50` tam koruma** ile çalışıp 24 baytlık CRC-16 alarm paketi üretmeye devam etti.
4. **Rektör ve Otonom Yangın Uçağı Sunum Kokpiti (`executive.html`):** Mevcut mühendislik kokpiti (`index.html`) hiç bozulmadan korunarak, doğrudan Türkçe açılan, tek tıkla **"Sunumu Başlat"** (4 adımlı 3 dakikalık yönetici turu), tıklanabilir Türkiye 2025 haritası, günlük rüzgar/arazi tekrar oynatımı, 5 dolarlık çip / İHA özeti ve `TS-SatFire` / `WildfireSpreadTS` literatür kıyasını barındıran ayrı bir sayfa yayınlandı.
