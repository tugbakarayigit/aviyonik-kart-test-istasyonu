# IMU-01 Kabul Test Prosedürü (ATP)

| Belge No | Revizyon | Tarih | Hazırlayan |
|---|---|---|---|
| ATP-IMU01-001 | B | Aralık 2026 | Tuğba Karayiğit |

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
| SHT-01 | +5V–GND kısa devre | TP1 | Güç yokken multimetre ile direnç | **≥ 100 Ω** | S/F | ● |
| SHT-02 | +3V3–GND kısa devre | TP2 | Güç yokken multimetre ile direnç | **≥ 100 Ω** | S/F | ● |

**2. Güç (5,00 V, akım sınırı 300 mA)**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| PWR-01 | Boşta besleme akımı | J1 | Güç kaynağı akım ölçümü, açılıştan 0,3 s sonra | **20 – 120 mA** | S/F | ● |
| PWR-02 | Giriş gerilimi | TP1 | DC gerilim (TP3 referans) | **4,75 – 5,25 V** | S/F | ● |
| PWR-03 | Regülatör çıkışı | TP2 | DC gerilim (TP3 referans) | **3,20 – 3,40 V** | S/F | ● |
| PWR-04 | +3V3 dalgalanması | TP2 | Osiloskop, AC kuplaj | **≤ 50 mVpp** | F |  |

**3. Haberleşme (COM-03…07: 30 s UDP telemetri kaydından)**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| COM-01 | Bağlantı kurulumu | J1 | Güç verildikten ilk geçerli pakete kadar süre | **≤ 2,0 s** | S/F | ● |
| COM-02 | Seri numarası | — | KIMLIK komutu yanıtı | **IMU-YYYY-NNNN** | S/F |  |
| COM-03 | Paket hızı | — | Gelen paket sayısı / kayıt süresi | **9,5 – 10,5 Hz** | S/F |  |
| COM-04 | Paket boyutu | — | Her paketin boyu | **hepsi 62 bayt** | S/F |  |
| COM-05 | CRC hata oranı | — | CRC-16 doğrulaması başarısız paket oranı | **≤ %1,0** | S/F |  |
| COM-06 | Paket kaybı | — | Kartın zaman damgasına göre beklenen ve gelen paket farkı | **≤ %1,0** | S/F |  |
| COM-07 | Sıra no bütünlüğü | — | Sıra no ile zaman damgası birlikte ilerlemeli | **0 tutarsızlık** | S/F |  |
| COM-08 | Komut gecikmesi | — | 20 PING komutunun ortalama gidiş-dönüş süresi | **≤ 50 ms** | S/F |  |
| UART-01 | UART boşta seviyesi | TP7, TP8 | Haberleşme yokken DC gerilim | **3,00 – 3,40 V** | S/F |  |

**4. Sensör (kart yatay ve hareketsiz; SNS-03…09 telemetri kaydından)**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| SNS-01 | Sensör algılama (I2C) | — | WHOAMI (0x75) yazmacı, en çok 3 deneme | **= 0x68** | S/F | ● |
| SNS-02 | Sensör self-test | — | Üretici self-test, 6 eksenin en büyük sapması | **|sapma| ≤ %14** | S/F |  |
| SNS-03 | İvme doğruluğu | — | Z ekseni ivme ortalaması (yatayda 1 g) | **0,95 – 1,05 g** | S/F |  |
| SNS-04 | Jiroskop sıfır noktası | — | Ortalama açısal hız, her eksen | **± 20 °/s** | S/F |  |
| SNS-05 | İvme gürültüsü | — | Standart sapma, her eksen | **≤ 0,01 g** | S/F |  |
| SNS-06 | Jiroskop gürültüsü | — | Standart sapma, her eksen | **≤ 0,20 °/s** | S/F |  |
| SNS-07 | Donmuş veri | — | Art arda birebir aynı örnek sayısı | **< 10 örnek** | S/F |  |
| SNS-08 | Sıcaklık sensörü | — | MPU-6050 dahili sıcaklık ortalaması | **15 – 45 °C** | S/F |  |
| SNS-09 | Okuma sürekliliği | — | I2C hatası / zaman aşımı bayraklı örnek oranı | **≤ %1,0** | S/F |  |
| I2C-01 | I2C boşta seviyesi | TP4, TP5 | Haberleşme yokken DC gerilim | **3,00 – 3,40 V** | S/F |  |

**5. Fonksiyon**

| No | Test | TP | Ölçüm yöntemi | Kabul kriteri | Ort. | K |
|---|---|---|---|---|---|---|
| FNC-01 | LED açık | TP6 | LED_ON komutu sonrası gerilim | **1,9 – 2,3 V** | S/F |  |
| FNC-02 | LED kapalı | TP6 | LED_OFF komutu sonrası gerilim | **≤ 0,2 V** | S/F |  |
| FNC-03 | Yeniden başlatma | — | RESET komutundan telemetrinin dönmesine kadar süre | **≤ 3,0 s** | S/F |  |

## 4. Test sırası ve kritik testler

Testler tablodaki sırayla uygulanır: ön kontroller → güç → haberleşme → sensör → fonksiyon. **Kısa devre testlerinden (SHT-01/02) biri KALDI ise karta enerji verilmez.** Diğer kritik testlerden biri KALDI ise güç hemen kesilir ve sonraki bütün testler **ATLANDI** olarak işaretlenir; çünkü yanlış besleme veya haberleşmesi olmayan bir kartla devam etmek karta ya da düzeneğe zarar verebilir ve sonraki ölçümleri anlamsız kılar. Kritik olmayan bir test KALDI ise dizi devam eder ve tüm hatalar raporda listelenir. Kart yalnızca **tüm testler GEÇTİ** ise kabul edilir.

## 5. Arıza durumunda yapılacaklar

KALDI alan kart “ARIZALI” etiketiyle ayrılır ve sonuç seri numarasıyla kayda geçirilir. Onarımdan sonra ATP **baştan, tam olarak** tekrarlanır. Bir kart en fazla **2 kez** yeniden test edilir; üçüncü başarısızlıkta hurdaya ayrılır ve kayıt altına alınır.

| Kalan test | Olası neden | Yapılacak işlem |
|---|---|---|
| **SHT-01/02** | Tantal kondansatör ters, lehim köprüsü (U1, U3) | **Karta enerji verme.** Polarite ve lehimleri kontrol et, onar. |
| **PWR-01** | Kısa devre, ters bileşen, arızalı ESP32 | Gücü hemen kes. SHT testlerini tekrarla. |
| **PWR-03** | AMS1117 arızalı/yanlış, C1 eksik, aşırı yük | U3 ve C1'i kontrol et, gerekirse değiştir. |
| **COM-01** | Firmware yok, EN hattı (R3/C6), ağ ayarı | J1 bağlantısı, EN gerilimi, firmware. |
| **COM-03…06** | Kablo, konnektör, GND bağlantısı, gürültü | Kabloyu değiştir, GND'yi kontrol et, tekrar test et. |
| **COM-07** | Kart yazılımında sıra sayacı hatası | Donanım değil: yazılım ekibine bildir. |
| **SNS-01, 09** | U2 (QFN) lehimi, SDA/SCL kopuk, R1/R4, AD0 | Lehim ve I2C hattını kontrol et; adres 0x69 ise AD0. |
| **SNS-02…08** | Sensör arızası, C4/C5 yanlış değer, titreşim | Ortamı kontrol et, tekrarla; sürerse U2'yi değiştir. |
| **FNC-01/02** | D1 ters, R2 yanlış değer | D1 yönünü ve R2'yi kontrol et. |

## 6. Hata enjeksiyonu doğrulaması ve kayıt

Test istasyonunun hataları gerçekten yakaladığını kanıtlamak için sanal karta 8 arıza enjekte edilmiş; her birinin tabloda gösterilen test tarafından yakalandığı doğrulanmıştır. Her test koşusunun sonuçları (seri no, tarih-saat, operatör, yazılım sürümü, ATP revizyonu, her test için ölçülen değer, sınırlar ve sonuç) JSON/CSV olarak kaydedilir ve PDF rapora aktarılır.

| # | Enjekte edilen hata | Yakalayan test |
|---|---|---|
| 1 | Kısa devre (3V3–GND) | **SHT-02 (K)** |
| 2 | Düşük besleme (2,8 V) | **PWR-03 (K)** |
| 3 | Kopuk SDA hattı | **SNS-01 (K)** |
| 4 | Arızalı sensör | **SNS-02, 03, 04, 07, 08** |
| 5 | Sensör zaman aşımı | **SNS-09** |
| 6 | Bozuk paket (CRC) | **COM-05** |
| 7 | Paket kaybı (%5) | **COM-06, COM-03** |
| 8 | Sıra numarası atlaması | **COM-07** |

## 7. Revizyon geçmişi

| Rev. | Açıklama |
|---|---|
| A | İlk taslak, 25 test |
| B | 29 test: COM-04 paket boyutu, COM-07 sıra no bütünlüğü, COM-08 komut gecikmesi, SNS-09 okuma sürekliliği eklendi; SNS-03 “yatayda Z = 1 g”; hata enjeksiyonu tablosu plandaki 8 arızaya göre güncellendi. Sınırlar `kod/istasyon/testler.py` ile birebir aynıdır. |
