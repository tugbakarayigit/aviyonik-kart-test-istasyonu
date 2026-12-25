# HIL sonuçları: ESP32 + MPU breadboard prototipi

**Tarih:** 25 Aralık 2026 · **Kart:** IMU-2026-0101 · **Firmware:** 1.1.2-hil · **ATP:** Rev C · **Operatör:** Tuğba Karayiğit

Prototip: ESP32 DevKit V1 (30 pin) + MPU modülü (WHO_AM_I = 0x70, MPU-6500 ailesi), tek breadboard, USB seri.

## Kayıtlı test: [IMU-2026-0101_20261225_210825](../raporlar/IMU-2026-0101_20261225_210825.pdf)

Bu testte elle (multimetreyle) yapılan ölçümler girilmedi; bu testler raporda UYGULANMADI olarak görünür.
Aşağıdaki değerlerin hepsini istasyon kartla haberleşerek kendisi ölçtü.

| Test | Sonuç |
|---|---|
| COM-01 bağlantı kurulumu (USB takıldıktan sonra ilk geçerli paket) | 0,2 s · GEÇTİ |
| COM-02 seri numarası (kartın kalıcı belleğinden) | IMU-2026-0101 · GEÇTİ |
| COM-03…07 paket hızı / boyutu / CRC / kayıp / sıra (30 s kayıt) | 10,03 Hz · 0 · %0 · %0 · 0 · GEÇTİ |
| COM-08 komut gecikmesi (20 PING) | 4,6 ms · GEÇTİ |
| **SNS-01 sensör algılama** | **ZAMAN_ASIMI · KALDI** → test durduruldu |

**SNS-01 neden kaldı:** aynı akşam sensör çalışırken yapılan denemelerden sonra SDA hattı gevşedi.
Multimetre süreklilik testi ESP32 D21 ile sensörün SDA pini arasında bağlantı olmadığını gösterdi;
`I2C_TANI` komutu hatların boşta (yüksek) olduğunu ve hiçbir adresin yanıt vermediğini doğruladı.
İstasyon bu gerçek bağlantı arızasını kritik test kuralıyla yakaladı ve sonraki testleri uygulamadı.

## Sensör okunabildiğindeki ölçümler

Sensör bağlantısı sağlamken (aynı akşam, 20:36 ve 20:41) istasyonun telemetriden ölçtüğü değerler.
Bu denemelerde elle girilen değerler doğrulanamadığı için kayıtları depodan çıkarıldı; aşağıdakiler yalnızca
istasyonun kendi ölçtüğü değerlerdir.

| Test | Değer | Sonuç |
|---|---|---|
| SNS-01 sensör kimliği | 0x70 (MPU-6500 ailesi) | GEÇTİ |
| SNS-02 self-test (fabrika değerine göre en büyük sapma) | %4,1 | GEÇTİ |
| **SNS-03 yatayda Z ekseni** | **1,118 / 1,119 g** (sınır 0,95–1,05) | **KALDI** |
| SNS-04 jiroskop sıfır noktası | en büyük 0,61 °/s | GEÇTİ |
| SNS-05/06 gürültü (kart hareketsizken) | ivme ≤ 0,0055 g, jiroskop ≤ 0,06 °/s | GEÇTİ |
| SNS-08 sıcaklık | 27,6 °C | GEÇTİ |
| SNS-09 okuma sürekliliği | %0 hatalı okuma (300 örnek) | GEÇTİ |
| FNC-03 yeniden başlatma | 0,3 s | GEÇTİ |

**SNS-03:** iki farklı duruşta toplam ivme ~1,11 g çıktı; tek eksen sapması değil, büyük ihtimalle ölçek (kazanç) hatası.
MPU-6500 veri sayfasındaki sıfır noktası toleransının dışında; klon modülde gerçek bir bulgu. 6 yönlü kalibrasyonla doğrulanacak.

## HIL'in ortaya çıkardığı sorunlar

Sanal kartla yapılan testlerde görünmeyen, yalnızca gerçek donanımda ortaya çıkan sorunlar:

| # | Bulgu | Kaynak | Durum |
|---|---|---|---|
| 1 | Yatayda Z ekseni 1,119 g | Sensör (klon modül) | Gerçek bulgu, kart KALDI |
| 2 | Komut gecikmesi 50,3 ms: seri okuyucu her okumada 50 ms zaman aşımını bekliyordu | İstasyon yazılımı | Düzeltildi, kartta doğrulandı (4,6 ms) |
| 3 | Operatör elle ölçüm yaparken COM-01'in 5 s'lik penceresi doluyordu | İstasyon yazılımı | Düzeltildi, kartta doğrulandı (0,2 s) |
| 4 | USB çıkarılıp takılınca bağlantı kurulamıyordu (eski port açık kalıyor) | İstasyon yazılımı | Port operatör adımında kapatılıp yeniden açılıyor; kayıtlı testte bağlantı 0,2 s |
| 5 | Port açılınca ESP32 yeniden başlıyor, ilk komut kayboluyordu | USB-UART DTR/RTS | İstasyon kartın açılışını bekliyor |
| 6 | Sensöre yazılımsal reset (0x80) gönderilince klon sensör yanıt vermez oldu | Firmware | Reset kaldırıldı |
| 7 | SDA hattında gevşek temas | Breadboard | İstasyon yakaladı (SNS-01); onarım bekliyor |
| 8 | 5 V telemetride ölçülmediği için PDF raporu çöküyordu | Rapor kodu | Düzeltildi |

## Sıradakiler
- SDA bağlantısının onarımı ve tam testin tekrarı (multimetre ölçümleriyle)
- SNS-03 için 6 yönlü ivme kalibrasyonu
- 3V3 ölçüm bölücüsünün onarımı
