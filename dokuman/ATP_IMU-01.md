# IMU-01 Kabul Test Prosedürü (ATP)

| Belge No | Revizyon | Tarih | Hazırlayan |
|---|---|---|---|
| ATP-IMU01-001 | A (Taslak) | Aralık 2026 | Tuğba Karayiğit |

## 1. Amaç ve kapsam

Bu prosedür, üretimden çıkan her IMU-01 kartının kabul edilip edilmeyeceğine karar vermek için uygulanacak testleri tanımlar. Her test için ölçüm yöntemi, kabul sınırları ve geçti/kaldı kriteri verilmiştir.

Prosedür iki ortamda uygulanabilir:

- **Sanal (S):** Test istasyonu, IMU-01 simülatörüne UDP üzerinden bağlanır. Şu anki proje kapsamı budur.
- **Fiziksel (F):** Gerçek kart, güç kaynağı, USB-UART dönüştürücü ve ölçü aletleriyle test edilir (hedef, HIL aşaması).

## 2. Referans belgeler

| Belge | İçerik |
|---|---|
| `dokuman/kart_tanimi.md` | Bileşenler, netler, test noktaları, seri numarası formatı |
| `dokuman/test_duzenegi.md` | Test düzeneği diyagramları, TP beklenen değerleri |
| MPU-6050 Ürün Belgesi (InvenSense) | Sensör kimliği, self-test ve sıfır noktası sınırları |
| AMS1117 Veri Sayfası | Regülatör çıkış toleransı |

## 3. Tanımlar

| Terim | Açıklama |
|---|---|
| ATP | Acceptance Test Procedure (Kabul Test Prosedürü) |
| DUT | Device Under Test (test edilen kart) |
| TP | Test Point (test noktası) |
| GEÇTİ / KALDI | Ölçülen değer sınırlar içindeyse GEÇTİ, dışındaysa KALDI |
| Kritik test | Başarısız olursa test dizisinin durdurulduğu test (kartı veya düzeneği korumak için) |

## 4. Test ekipmanı

| Ekipman | Sanal | Fiziksel |
|---|---|---|
| Test istasyonu yazılımı (Python) | ✓ | ✓ |
| IMU-01 simülatörü (sanal DUT) | ✓ | — |
| Laboratuvar güç kaynağı (5 V, akım sınırlı) | — | ✓ |
| USB-UART dönüştürücü (3,3 V seviye) | — | ✓ |
| Dijital multimetre | — | ✓ |
| Osiloskop (≥ 20 MHz) | — | ✓ |
| Pogo-pin test fikstürü | — | ✓ |

## 5. Test koşulları

- Ortam sıcaklığı: 23 ± 5 °C
- Besleme: 5,00 V, akım sınırı 300 mA
- Kart, sensör testleri boyunca **yatay ve hareketsiz** durmalıdır (Z ekseni yukarı).
- Fiziksel testlerde ESD bilekliği kullanılmalıdır.

## 6. Test adımları

Sütunlar: **ID** test kimliği, **Ort.** uygulanabildiği ortam (S: sanal, F: fiziksel), **Alt / Üst** kabul sınırları, **K** kritik test.

### 6.1 Ön kontroller

| ID | Test | Ort. | Yöntem | Alt | Üst | Birim | K |
|---|---|---|---|---|---|---|---|
| ATP-VIS-01 | Görsel kontrol | F | Lehim köprüsü, eksik/ters bileşen, polarite (C1, C2, D1) kontrolü | — | — | GEÇTİ/KALDI | ✓ |
| ATP-SHT-01 | +5V–GND kısa devre kontrolü | F | Güç yokken multimetre ile direnç ölçümü (TP1–TP3) | 100 | — | Ω | ✓ |
| ATP-SHT-02 | +3V3–GND kısa devre kontrolü | F | Güç yokken multimetre ile direnç ölçümü (TP2–TP3) | 100 | — | Ω | ✓ |

### 6.2 Güç testleri

| ID | Test | Ort. | Yöntem | Alt | Üst | Birim | K |
|---|---|---|---|---|---|---|---|
| ATP-PWR-01 | Boşta besleme akımı | S, F | Güç kaynağı göstergesi; ESP32 boşta, Wi-Fi kapalı | 20 | 120 | mA | ✓ |
| ATP-PWR-02 | Giriş gerilimi (TP1) | S, F | TP1–TP3 arası DC gerilim | 4,75 | 5,25 | V | ✓ |
| ATP-PWR-03 | Regülatör çıkışı (TP2) | S, F | TP2–TP3 arası DC gerilim | 3,20 | 3,40 | V | ✓ |
| ATP-PWR-04 | +3V3 dalgalanması | F | Osiloskop, AC kuplaj, TP2 | — | 50 | mVpp | |

### 6.3 Haberleşme testleri

| ID | Test | Ort. | Yöntem | Alt | Üst | Birim | K |
|---|---|---|---|---|---|---|---|
| ATP-COM-01 | Bağlantı kurulumu | S, F | Güç verildikten sonra ilk geçerli telemetri paketine kadar geçen süre | — | 2,0 | s | ✓ |
| ATP-COM-02 | Seri numarası | S, F | Kimlik paketinden okunur; `IMU-YYYY-NNNN` formatına uymalı | — | — | Format | |
| ATP-COM-03 | Telemetri hızı | S, F | 30 s boyunca alınan paket sayısı / 30 | 9,5 | 10,5 | Hz | |
| ATP-COM-04 | CRC hata oranı | S, F | 30 s boyunca CRC-16 doğrulaması başarısız paket oranı | — | 1,0 | % | |
| ATP-COM-05 | Paket kaybı | S, F | Sıra numarası atlamalarından hesaplanan kayıp oranı | — | 1,0 | % | |
| ATP-UART-01 | UART boşta seviyeleri (TP7, TP8) | F | Haberleşme yokken DC gerilim | 3,00 | 3,40 | V | |

### 6.4 Sensör testleri

| ID | Test | Ort. | Yöntem | Alt | Üst | Birim | K |
|---|---|---|---|---|---|---|---|
| ATP-SNS-01 | Sensör kimliği | S, F | MPU-6050 `WHO_AM_I` (0x75) yazmacı okunur; beklenen 0x68 | 0x68 | 0x68 | hex | ✓ |
| ATP-SNS-02 | Sensör self-test | S, F | Üretici self-test fonksiyonu; fabrika değerine göre sapma | −14 | +14 | % | |
| ATP-SNS-03 | Durağan ivme büyüklüğü | S, F | 100 örnek ortalaması, √(ax² + ay² + az²) | 0,95 | 1,05 | g | |
| ATP-SNS-04 | Jiroskop sıfır noktası | S, F | 100 örnek ortalaması, her eksen ayrı | −20 | +20 | °/s | |
| ATP-SNS-05 | İvme gürültüsü | S, F | 100 örnek standart sapması, her eksen ayrı | — | 0,01 | g | |
| ATP-SNS-06 | Jiroskop gürültüsü | S, F | 100 örnek standart sapması, her eksen ayrı | — | 0,20 | °/s | |
| ATP-SNS-07 | Donmuş veri kontrolü | S, F | Art arda tamamen aynı gelen örnek sayısı | — | 10 | örnek | |
| ATP-SNS-08 | Sıcaklık sensörü | S, F | MPU-6050 dahili sıcaklık okuması | 15 | 45 | °C | |
| ATP-I2C-01 | I2C boşta seviyeleri (TP4, TP5) | F | Haberleşme yokken DC gerilim | 3,00 | 3,40 | V | |

### 6.5 Fonksiyon testleri

| ID | Test | Ort. | Yöntem | Alt | Üst | Birim | K |
|---|---|---|---|---|---|---|---|
| ATP-FNC-01 | LED açık | S, F | `LED_ON` komutu sonrası TP6 gerilimi (sanalda durum bayrağı) | 1,9 | 2,3 | V | |
| ATP-FNC-02 | LED kapalı | S, F | `LED_OFF` komutu sonrası TP6 gerilimi (sanalda durum bayrağı) | — | 0,2 | V | |
| ATP-FNC-03 | Yeniden başlatma | S, F | `RESET` komutundan sonra telemetrinin yeniden gelmesine kadar geçen süre | — | 3,0 | s | |

## 7. Test sırası ve durdurma kuralları

1. Testler bu belgedeki sırayla uygulanır: ön kontroller → güç → haberleşme → sensör → fonksiyon.
2. **Kritik (K) bir test KALDI sonucu verirse test dizisi durdurulur** ve güç kesilir. Bunun nedeni, kısa devre veya yanlış besleme gerilimiyle devam etmenin karta ya da düzeneğe zarar verebilmesidir.
3. Kritik olmayan bir test KALDI sonucu verirse dizi devam eder. Tüm hatalar raporda listelenir.
4. Kart yalnızca **tüm testler GEÇTİ** ise kabul edilir.
5. KALDI alan kart onarım sonrası en fazla **2 kez** yeniden test edilir. Üçüncü başarısızlıkta kart hurdaya ayrılır ve kayıt altına alınır.

## 8. Hata enjeksiyonu doğrulama matrisi

Test istasyonunun hataları gerçekten yakalayabildiğini kanıtlamak için simülatöre 8 hata tipi enjekte edilir. Her hata, aşağıdaki testlerden en az biri tarafından yakalanmalıdır.

| # | Enjekte edilen hata | Yakalaması beklenen test |
|---|---|---|
| 1 | +3V3 gerilim düşümü (ör. 3,05 V) | ATP-PWR-03 |
| 2 | Yanlış sensör kimliği (ör. 0x00) | ATP-SNS-01 |
| 3 | Donmuş sensör verisi | ATP-SNS-07 |
| 4 | Aşırı sensör gürültüsü | ATP-SNS-05, ATP-SNS-06 |
| 5 | Jiroskop sıfır noktası kayması | ATP-SNS-04 |
| 6 | CRC bozulması | ATP-COM-04 |
| 7 | Paket kaybı | ATP-COM-05, ATP-COM-03 |
| 8 | Haberleşme kesilmesi (zaman aşımı) | ATP-COM-01 |

## 9. Kayıt ve raporlama

Her test koşusu için şu bilgiler JSON ve CSV olarak kaydedilir ve PDF rapora aktarılır:

- Kart seri numarası, tarih-saat, operatör adı, istasyon yazılım sürümü, ATP revizyonu
- Her test için: ID, ölçülen değer, alt/üst sınır, birim, sonuç (GEÇTİ/KALDI), süre
- Genel sonuç ve (varsa) durdurma nedeni

Kayıt örneği:

```json
{
  "seri_no": "IMU-2026-0001",
  "atp_rev": "A",
  "tarih": "2026-12-18T10:30:00+03:00",
  "operator": "T. Karayiğit",
  "sonuclar": [
    {"id": "ATP-PWR-03", "olculen": 3.31, "alt": 3.20, "ust": 3.40, "birim": "V", "sonuc": "GECTI"}
  ],
  "genel_sonuc": "GECTI"
}
```

## 10. Revizyon geçmişi

| Rev. | Tarih | Açıklama |
|---|---|---|
| A | Aralık 2026 | İlk taslak |
