# IMU-01 Kabul Test Prosedürü (ATP)

| Belge No | Revizyon | Tarih | Hazırlayan |
|---|---|---|---|
| ATP-IMU01-001 | A (Taslak) | Aralık 2026 | Tuğba Karayiğit |

> Resmî sürüm: `ATP_IMU-01.pdf`. Bu dosya aynı içeriğin GitHub'da okunabilir hâlidir.

## 1. Amaç ve kapsam

Bu prosedür, üretimden çıkan her IMU-01 kartının (ESP32-WROOM-32 + MPU-6050 + AMS1117-3.3) kabul edilip edilmeyeceğine karar vermek için uygulanacak testleri tanımlar. Testler iki ortamda uygulanabilir: **S** (sanal: test istasyonu UDP ile IMU-01 simülatörüne bağlanır) ve **F** (fiziksel: gerçek kart ve ölçü aletleri). Referans belgeler: `kart_tanimi.md`, `test_duzenegi.md`, MPU-6050 ürün belgesi, AMS1117 veri sayfası.

## 2. Test ekipmanı ve koşullar

**Ekipman:** test istasyonu yazılımı (Python); sanal testte IMU-01 simülatörü; fiziksel testte akım sınırlı laboratuvar güç kaynağı, 3,3 V USB-UART dönüştürücü, dijital multimetre, osiloskop (≥ 20 MHz) ve pogo-pin test fikstürü.

**Koşullar:** 23 ± 5 °C, besleme 5,00 V / akım sınırı 300 mA, sensör testlerinde kart yatay ve hareketsiz (Z ekseni yukarı), ESD bilekliği takılı.

## 3. Test adımları

**Kabul kriteri:** ölçülen değer “Kabul kriteri” sütunundaki aralıkta veya koşulda ise test **GEÇTİ**, değilse **KALDI**. Test numaraları “ATP-” ön ekiyle kullanılır (ör. ATP-PWR-03). **K** sütununda işaretli testler kritiktir (bkz. Bölüm 4). Ölçümlerde referans TP3 (GND).


**1. Ön kontroller (güç verilmeden)**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| VIS-01 | Görsel kontrol | — | Lehim köprüsü, eksik/ters bileşen, C1–C2 tantal ve D1 yönü | **Kusur yok** | F | ● |
| SHT-01 | +5V–GND kısa devre | TP1–TP3 | Güç yokken multimetre ile direnç | **≥ 100 Ω** | F | ● |
| SHT-02 | +3V3–GND kısa devre | TP2–TP3 | Güç yokken multimetre ile direnç | **≥ 100 Ω** | F | ● |

**2. Güç**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| PWR-01 | Boşta besleme akımı | J1 | Güç kaynağı göstergesi, Wi-Fi kapalı | **20 – 120 mA** | S/F | ● |
| PWR-02 | Giriş gerilimi | TP1 | DC gerilim (TP3 referans) | **4,75 – 5,25 V** | S/F | ● |
| PWR-03 | Regülatör çıkışı | TP2 | DC gerilim (TP3 referans) | **3,20 – 3,40 V** | S/F | ● |
| PWR-04 | +3V3 dalgalanması | TP2 | Osiloskop, AC kuplaj | **≤ 50 mVpp** | F |  |

**3. Haberleşme**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| COM-01 | Bağlantı kurulumu | J1 | Güç verildikten ilk geçerli pakete kadar süre | **≤ 2,0 s** | S/F | ● |
| COM-02 | Seri numarası | — | Kimlik paketinden okunur | **IMU-YYYY-NNNN formatı** | S/F |  |
| COM-03 | Telemetri hızı | — | 30 s'de alınan paket sayısı / 30 | **9,5 – 10,5 Hz** | S/F |  |
| COM-04 | CRC hata oranı | — | 30 s boyunca CRC-16 hatalı paket oranı | **≤ %1,0** | S/F |  |
| COM-05 | Paket kaybı | — | Sıra numarası atlamalarından | **≤ %1,0** | S/F |  |
| UART-01 | UART boşta seviyesi | TP7, TP8 | Haberleşme yokken DC gerilim | **3,00 – 3,40 V** | F |  |

**4. Sensör (kart yatay ve hareketsiz)**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| SNS-01 | Sensör kimliği | — | MPU-6050 WHO_AM_I (0x75) yazmacı | **= 0x68** | S/F | ● |
| SNS-02 | Sensör self-test | — | Üretici self-test, fabrika değerine göre sapma | **± %14** | S/F |  |
| SNS-03 | Durağan ivme büyüklüğü | — | 100 örnek ort., √(ax²+ay²+az²) | **0,95 – 1,05 g** | S/F |  |
| SNS-04 | Jiroskop sıfır noktası | — | 100 örnek ortalaması, her eksen | **± 20 °/s** | S/F |  |
| SNS-05 | İvme gürültüsü | — | 100 örnek std. sapması, her eksen | **≤ 0,01 g** | S/F |  |
| SNS-06 | Jiroskop gürültüsü | — | 100 örnek std. sapması, her eksen | **≤ 0,20 °/s** | S/F |  |
| SNS-07 | Donmuş veri | — | Art arda birebir aynı örnek sayısı | **< 10 örnek** | S/F |  |
| SNS-08 | Sıcaklık sensörü | — | MPU-6050 dahili sıcaklık | **15 – 45 °C** | S/F |  |
| I2C-01 | I2C boşta seviyesi | TP4, TP5 | Haberleşme yokken DC gerilim | **3,00 – 3,40 V** | F |  |

**5. Fonksiyon**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| FNC-01 | LED açık | TP6 | LED_ON komutu sonrası gerilim (sanal: durum bayrağı) | **1,9 – 2,3 V** | S/F |  |
| FNC-02 | LED kapalı | TP6 | LED_OFF komutu sonrası gerilim (sanal: durum bayrağı) | **≤ 0,2 V** | S/F |  |
| FNC-03 | Yeniden başlatma | — | RESET komutundan telemetrinin dönmesine kadar süre | **≤ 3,0 s** | S/F |  |

## 4. Test sırası ve kritik testler

Testler tablodaki sırayla uygulanır: ön kontroller → güç → haberleşme → sensör → fonksiyon. **Kısa devre testlerinden (SHT-01/02) biri KALDI ise karta enerji verilmez.** Diğer kritik testlerden biri KALDI ise test dizisi durdurulur ve güç hemen kesilir; çünkü yanlış besleme veya haberleşmesi olmayan bir kartla devam etmek karta ya da düzeneğe zarar verebilir ve sonraki ölçümleri anlamsız kılar. Kritik olmayan bir test KALDI ise dizi devam eder ve tüm hatalar raporda listelenir. Kart yalnızca **tüm testler GEÇTİ** ise kabul edilir.

## 5. Arıza durumunda yapılacaklar

KALDI alan kart “ARIZALI” etiketiyle ayrılır ve sonuç seri numarasıyla kayda geçirilir. Onarımdan sonra ATP **baştan, tam olarak** tekrarlanır. Bir kart en fazla **2 kez** yeniden test edilir; üçüncü başarısızlıkta hurdaya ayrılır ve kayıt altına alınır.

| Kalan test | Olası neden | Yapılacak işlem |
|---|---|---|
| **SHT-01/02** | Tantal kondansatör ters, lehim köprüsü (U1, U3) | **Karta enerji verme.** Polarite ve lehimleri kontrol et, onar. |
| **PWR-01 yüksek** | Kısa devre, ters bileşen, arızalı ESP32 | Gücü hemen kes. SHT testlerini tekrarla. |
| **PWR-03** | AMS1117 arızalı/yanlış, C1 eksik, aşırı yük | U3 ve C1'i kontrol et, gerekirse değiştir. |
| **COM-01** | TX/RX ters, EN hattı (R3/C6), yazılım yüklenmemiş | J1 bağlantısı, EN gerilimi, firmware. |
| **COM-03/04/05** | Kablo, baud hızı, GND bağlantısı, gürültü | Kabloyu değiştir, GND'yi kontrol et, tekrar test et. |
| **SNS-01** | U2 (QFN) lehimi, SDA/SCL pull-up (R1/R4), AD0 | Lehimi kontrol et; adres 0x69 ise AD0 bağlantısı. |
| **SNS-02…08** | Sensör arızası, C4/C5 yanlış değer, titreşim | Ortamı kontrol et, tekrarla; sürerse U2'yi değiştir. |
| **FNC-01/02** | D1 ters, R2 yanlış değer | D1 yönünü ve R2'yi kontrol et. |

## 6. Hata enjeksiyonu doğrulaması ve kayıt

Test istasyonunun hataları gerçekten yakaladığını kanıtlamak için simülatöre 8 hata tipi enjekte edilir; her biri en az bir test tarafından yakalanmalıdır. Her test koşusunun sonuçları (seri no, tarih-saat, operatör, yazılım sürümü, ATP revizyonu, her test için ölçülen değer, sınırlar ve sonuç) JSON/CSV olarak kaydedilir ve PDF rapora aktarılır.

| # | Enjekte edilen hata | Yakalayan test |
|---|---|---|
| 1 | +3V3 gerilim düşümü | **PWR-03** |
| 2 | Yanlış sensör kimliği | **SNS-01** |
| 3 | Donmuş sensör verisi | **SNS-07** |
| 4 | Aşırı gürültü | **SNS-05, SNS-06** |
| 5 | Jiroskop sıfır kayması | **SNS-04** |
| 6 | CRC bozulması | **COM-04** |
| 7 | Paket kaybı | **COM-05, COM-03** |
| 8 | Haberleşme kesilmesi | **COM-01** |
