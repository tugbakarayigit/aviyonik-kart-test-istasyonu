# Test İstasyonu Doğrulama Raporu

Oluşturulma: 18.12.2026 02:08  ·  istasyon yazılımı 0.8.0  ·  ATP Rev. B  ·  telemetri kaydı 15 s/test  ·  toplam süre 8.7 dk

> Bu dosya `python3 kod/dogrulama.py` tarafından otomatik üretilmiştir.

## Özet

| Kontrol | Sonuç |
|---|---|
| Arıza senaryosu doğru tespit edildi | **9 / 9** |
| Sağlam kartta yanlış alarm (yanlışlıkla KALDI) | **0 / 20** |

## 1. Arıza → kalan test → verilen neden

Her arıza sanal karta ayrı ayrı enjekte edildi. *Beklenen*: arızayı yakalaması gereken test(ler). Bir senaryo, beklenen test KALDI olduğunda ve arızayla ilgisiz hiçbir test KALDI olmadığında DOĞRU sayılır.

| # | Enjekte edilen arıza | Beklenen | Kalan test(ler) | Atlanan | Verilen neden (ilk kalan test) | Sonuç |
|---|---|---|---|---|---|---|
| 1 | Kısa devre (3V3–GND) | SHT-02 | SHT-02 | 26 | SHT-02: +3V3–GND arası 0,35 Ω: +3V3 hattında kısa devre var. C1, C3, C4, U3 çıkışı, U1/U2 ve lehim köprülerini kontrol et. Karta enerji verilmedi. | ✅ DOĞRU |
| 2 | Düşük besleme (2,8 V) | PWR-03 | PWR-03 | 23 | PWR-03: 3V3 = 2,80 V (düşük): AMS1117 (U3) arızalı ya da aşırı yüklenmiş, C1 eksik olabilir. Bu gerilimde sensör ve ESP32 güvenilir çalışmaz. | ✅ DOĞRU |
| 3 | Kopuk SDA hattı | SNS-01 | SNS-01 | 12 | SNS-01: Sensör I2C üzerinden yanıt vermiyor (NACK): SDA/SCL hattında kopukluk, R1/R4 pull-up eksik ya da U2 (QFN) lehimi hatalı. | ✅ DOĞRU |
| 4a | Arızalı sensör (sabit değer) | SNS-07 | SNS-02, SNS-07 | 0 | SNS-02: Self-test sapması %95,0 (sınır %14): sensörün mekanik yapısı hasarlı. U2 değiştirilmeli. | ✅ DOĞRU |
| 4b | Arızalı sensör (saçma değer) | SNS-03, SNS-04, SNS-08 | SNS-02, SNS-03, SNS-04, SNS-07, SNS-08 | 0 | SNS-02: Self-test sapması %95,0 (sınır %14): sensörün mekanik yapısı hasarlı. U2 değiştirilmeli. | ✅ DOĞRU |
| 5 | Sensör zaman aşımı | SNS-09 veya SNS-01 | SNS-09 | 0 | SNS-09: Sensör okumalarının %28,0'i hatalı/zaman aşımına uğradı: I2C hattı gürültülü ya da uzun, pull-up değerleri uygun değil veya U2 arızalı. | ✅ DOĞRU |
| 6 | Bozuk paket (CRC hatası) | COM-05 | COM-05 | 0 | COM-05: CRC hatası %11,3: haberleşme hattında gürültü ya da bozuk bağlantı olabilir; kabloyu, konnektörü ve GND bağlantısını kontrol et. | ✅ DOĞRU |
| 7 | Paket kaybı (%5) | COM-06 | COM-03, COM-06 | 0 | COM-03: Paket hızı 9,20 Hz (beklenen 10 Hz): kartın gönderim döngüsü aksıyor ya da paketler yolda kayboluyor. | ✅ DOĞRU |
| 8 | Sıra numarası atlaması | COM-07 | COM-07 | 0 | COM-07: 11 sıra numarası tutarsızlığı: paketler kaybolmadan sıra numarası atlıyor. Bu, kart yazılımındaki sayaç hatasıdır (donanım değil). | ✅ DOĞRU |

## 2. Sağlam kartlar (20 adet)

Her kart farklı seri numarasıyla açıldı; sanal kart her seri numarasına kendine özgü küçük sensör sapmaları verir (gerçek üretimdeki kart-kart farkı gibi).

| Seri no | Genel sonuç | GEÇTİ | KALDI | UYGULANMADI | Süre |
|---|---|---|---|---|---|
| IMU-2026-0001 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0002 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0003 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0004 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0005 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0006 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0007 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0008 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0009 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0010 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0011 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0012 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0013 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0014 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0015 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0016 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0017 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0018 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0019 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |
| IMU-2026-0020 | ✅ GEÇTİ | 27 | 0 | 2 | 18 s |

## 3. Sağlam kartlarda ölçüm dağılımı ve sınırlara uzaklık

Sınıra en yakın değer bile sınırın içinde kalıyorsa, sağlam bir kartın gürültü yüzünden yanlışlıkla KALDI alma riski düşüktür.

| Test | Ölçüm | En düşük | Ortalama | En yüksek | Kabul kriteri |
|---|---|---|---|---|---|
| PWR-01 | Boşta besleme akımı | 68 | 72 | 76 | 20 – 120 mA |
| PWR-02 | Giriş gerilimi | 4,98 | 5,00 | 5,02 | 4,75 – 5,25 V |
| PWR-03 | Regülatör çıkışı | 3,29 | 3,30 | 3,31 | 3,20 – 3,40 V |
| COM-01 | Bağlantı kurulumu | 1,5 | 1,5 | 1,5 | ≤ 2,0 s |
| COM-03 | Paket hızı | 10,00 | 10,00 | 10,00 | 9,50 – 10,50 Hz |
| COM-08 | Komut gecikmesi | 0,0 | 0,1 | 0,2 | ≤ 50,0 ms |
| SNS-03 | İvme doğruluğu (yatayda Z = 1 g) | 0,990 | 0,999 | 1,009 | 0,950 – 1,050 g |
| SNS-04 | Jiroskop sıfır noktası (x/y/z) | -1,48 | 0,10 | 1,44 | ± 20,00 °/s |
| SNS-05 | İvme gürültüsü (x/y/z) | 0,0039 | 0,0041 | 0,0046 | ≤ 0,0100 g |
| FNC-03 | Yeniden başlatma | 1,6 | 1,6 | 1,6 | ≤ 3,0 s |
