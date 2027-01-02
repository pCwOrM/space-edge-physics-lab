# Sprint 7 Türkçe Özet: PyroNear Erken Duman Kamerası (Orman Kulesi ve Fabrika Güvenliği)

Bu sprintte uydu tarafındaki `+24 saat` yangın yayılım kokpitine ek olarak, ilk duman çıkışını saniyeler içinde yakalayan gerçek kamera hattını (`pyronear/pyro-sdis`, Apache-2.0, **12.378 gerçek 1280x720 kamera karesi**, Fransa itfaiye kuleleri ve **ENGIE** endüstriyel enerji sahaları) 3 kulvarda sınadık ve doğrudan Yönetici Sunum Kokpitine entegre ettik.

## 1. NASA FIRMS 2026 Türkiye Verisi Kontrolü
2 Ocak 2027 itibarıyla NASA FIRMS'in yıllık kesin ülke arşivlerini (`viirs-snpp`, `modis`, `viirs-j1`, `viirs-j2`) canlı olarak sorguladık. NASA kesinleşmiş yıllık ülke CSV dosyalarını yıl bitiminden yaklaşık 10 ay sonra yayımladığı için (`2025` arşivi `10 Ekim 2026`'da yayımlandı), `2026` dosyaları şu an `HTTP 404` dönüyor. Bu nedenle en güncel kesin yıllık arşiv olan `2025` kullanıldı ve bu bilgi kokpite şeffaf biçimde işlendi; NASA `2026` dosyasını açtığı gün aynı kod tek komutla işleyebilir.

## 2. 12.378 Gerçek Kamera Karesinde 3 Kulvar Sonuçları

Tüm modeller yalnızca tek bir RGB kareden (`320x180 -> 16x9` sektör ızgarası) sıfır zaman-kısayoluyla değerlendirildi (`1.129` resmi doğrulama karesi, `162.576` sektör, `121` kronolojik yangın dizisi ve `143` zor yanlış-alarm dizisi):

- **Bellek Farkı:** Geleneksel `EdgeSmokeCNN` **`287 KB`** (`286.916 B`) yer kaplarken, Kulvar 1 **`148 B`** (`1.939x` küçük), Kulvar 2 Hibrit + 3x TMR **`456 B`** (`629x` küçük), Kulvar 3 WERR çekirdeği ise **`24 B`** (`11.955x` küçük).
- **Temiz Görüş ve İlk Tespit Süresi:** Kulvar 2 (`456 B`), `0,845` sektör AUROC ile `287 KB` CNN'i (`0,839`) yakalayıp geçiyor; `121` gerçek yangın dizisinin **`%81,8`'ini ilk görünür duman karesinde (`0,0 sn` medyan gecikme)** yakalıyor (CNN: `%57,9`). Tamamen hiç görülmemiş `41` yeni kamerada (`2.278` kare) `0,825` AUROC korunuyor.
- **Güneş Parlaması (`0,25x-3,5x` pozlama kayması):** `287 KB` CNN `0,766` AUROC'a gerilerken (`%40,5` ilk-kare yakalama), Kulvar 1 ve Kulvar 2 sıfır kayıpla **`0,845` AUROC** değerinde sabit kalıyor.
- **Fabrika Buharı ve Yoğun Pus (`R2`):** `287 KB` CNN `0,661` AUROC'a düşüp medyan tepkiyi `32 sn` geciktirirken, Kulvar 2 **`0,833` AUROC (`+0,172` fark)** ve `0,0 sn` medyan gecikmeyle önde kalıyor.
- **RGB Kamera Kanal Arızası (`R3` — WerrSoma Katkısının Kanıtı):** Kamera sensöründe tek renk kanalı koptuğunda `287 KB` CNN `0,685`'e, korumasız Kulvar 1 `0,657`'ye (`F1 = 0,000`) düşerken; WerrSoma kanal onarımlı Kulvar 2 **`0,827` AUROC (`+0,170` kurtarma, `%93,4` dizi yakalama)** ile ayakta kalıyor.
- **Radyasyon Fırtınası (`BER 1e-3`, 50 deneme):** `287 KB` CNN `2.324` bit hatasıyla **`50/50` (`%100`) çökerken**, Kulvar 2 (`456 B TMR`) ve Kulvar 3 (`72 B TMR`) **`50/50` tam koruma** sağlıyor.
- **Gömülü C99 Hızı (`gcc -O3`, sıfır `malloc`):** Python ile `< 1.3e-6` farkla bit-tutarlı; tek çekirdekte Kulvar 1 **`136.173 FPS`**, Kulvar 2 **`6.453 FPS`**, Kulvar 3 **`165.480 FPS`**.

## 3. Dürüst Sınır Notu
Temiz görüşte yüksek kapasiteli `287 KB` CNN, bulut ile ince dumanı ayırırken daha az yanlış alarm üretiyor (`%77,6` dumansız dizi reddi vs tek-kare Kulvar 2 `%31,5`). Bu nedenle orman kuleleri ve fabrika/tesis güvenliğinde en verimli mimari, `456 B` Hibrit motorun 5 dolarlık çipte `6.453 FPS` hızla ve sıfır bulutla sürekli nöbet tutması, alarm verdiği sektörü 24 baytlık CRC-16 paketiyle veya isteğe bağlı ikincil doğrulayıcıyla teyit etmesidir.

- Mühürlü sonuç dosyası: [sprint7_pyronear_results.json](sprint7_pyronear/sprint7_pyronear_results.json) (`SHA-256: 6698319fb858...`)
- Canlı Yönetici Sunumu: https://pcworm.github.io/space-edge-physics-lab/executive.html#pyronear-smoke
