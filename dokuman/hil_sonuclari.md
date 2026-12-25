# HIL sonuçları: ESP32 + MPU breadboard prototipi

**Tarih:** 25 Aralık 2026 · **Kart:** IMU-2026-0101 · **Firmware:** 1.1.2-hil · **ATP:** Rev C · **Operatör:** Tuğba Karayiğit

Prototip: ESP32 DevKit V1 (30 pin) + MPU modülü (WHO_AM_I = 0x70, MPU-6500 ailesi), tek breadboard, USB seri.
Prototipte akım ölçer ve 5 V ölçüm hattı yok; bu testler UYGULANMADI olarak raporlanır.

## İlk tam test (20:36)

| Grup | Sonuç |
|---|---|
| Ön kontroller (SHT-01/02, multimetreyle Ω) | 2 / 2 GEÇTİ |
| Haberleşme (bağlantı 0,3 s; 10,00 Hz; CRC hatası %0; paket kaybı %0; sıra tutarsızlığı 0) | 7 / 8 GEÇTİ, COM-08 KALDI |
| Sensör (kimlik 0x70, self-test %4,1, jiroskop sıfırı, gürültü, sıcaklık 27,6 °C, okuma sürekliliği %0 hata) | 8 / 9 GEÇTİ, SNS-03 KALDI |
| Fonksiyon (yeniden başlatma 0,3 s) | 1 / 1 GEÇTİ |
| **Toplam** | **18 GEÇTİ · 2 KALDI · 9 UYGULANMADI** |

## HIL'in ortaya çıkardığı sorunlar

Sanal kartla yapılan testlerde görünmeyen, yalnızca gerçek donanımda ortaya çıkan sorunlar:

| # | Bulgu | Kaynak | Durum |
|---|---|---|---|
| 1 | **SNS-03:** yatayda Z ekseni 1,119 g (sınır 0,95–1,05). İki farklı duruşta toplam ivme ~1,11 g: tek eksen sapması değil, ölçek (kazanç) hatası olduğu düşünülüyor. | Sensör (klon modül) | Gerçek bulgu; kart KALDI. 6 yönlü kalibrasyonla doğrulanacak. |
| 2 | **COM-08:** komut gecikmesi 50,3 ms (sınır 50 ms). Seri okuyucu her okumada 50 ms zaman aşımını bekliyordu. | İstasyon yazılımı | Düzeltildi (bekleyen bayt kadar okuma); yeniden doğrulanacak. |
| 3 | **COM-01** operatör elle ölçüm yaparken 5 s'lik pencere doluyordu. | İstasyon yazılımı | Düzeltildi; sahte seri kartla birim testi eklendi. |
| 4 | Port açılınca ESP32 yeniden başlıyor, ilk komut kayboluyordu. | USB-UART DTR/RTS | İstasyon kartın açılışını bekliyor. |
| 5 | Sensöre yazılımsal reset (0x80) gönderilince klon sensör I2C'de yanıt vermez oldu. | Firmware | Reset kaldırıldı. |
| 6 | Sensör hiçbir adreste yanıt vermiyordu; `I2C_TANI` hatların boşta (yüksek) olduğunu, multimetre süreklilik testi SDA hattının kopuk olduğunu gösterdi. | Breadboard bağlantısı | Bağlantı düzeltildi. |
| 7 | 5 V telemetride ölçülmediği için PDF raporu boş veriyle çöküyordu. | Rapor kodu | Düzeltildi. |

## Sıradaki adımlar
- Düzeltilmiş istasyonla tam testin tekrarı (gerilim ölçümleri dahil)
- Arıza gösterisi: SDA kablosu çıkarılarak SNS-01'in KALDI vermesi
- 3V3 ölçüm bölücüsünün onarımı
