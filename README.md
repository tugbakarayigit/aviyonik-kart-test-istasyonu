# Aviyonik Kart Test İstasyonu

![Demo: sağlam ve arızalı kartın test edilmesi](gorseller/demo.gif)

Bir İHA aviyonik sensör kartı (**IMU-01**: ESP32 + MPU-6050) için **üretim sonrası kabul testi istasyonu**.
Kartı KiCad'de tasarladım, kabul test prosedürünü (ATP) yazdım ve kartı bire bir taklit eden bir sanal kart
üzerinde çalışan, testleri otomatik koşturan, arızanın olası nedenini söyleyen ve imzalanabilir PDF rapor üreten
bir test istasyonu geliştirdim.

*An end-of-line acceptance test station for a UAV avionics sensor board: KiCad design, ATP, virtual DUT with
fault injection, automated test engine with hardware abstraction, PDF reporting and a Tkinter operator GUI.*

| | |
|---|---|
| **29 test** | kısa devre, besleme, akım, UDP haberleşme (CRC-16, kayıp, sıra, gecikme), sensör, fonksiyon |
| **9 / 9** | enjekte edilen arıza doğru testle yakalandı |
| **0 / 20** | sağlam kartta yanlış alarm |
| **49** | otomatik birim ve uçtan uca test (`pytest`), sahte seri kartla HIL testleri dahil |
| **HIL** | ESP32 + MPU breadboard prototipinde gerçek donanımla çalıştırıldı ([sonuçlar](dokuman/hil_sonuclari.md)) |

---

## İçindekiler
1. [Mimari](#mimari)
2. [Donanım: IMU-01 kartı](#donanım-imu-01-kartı)
3. [Kabul Test Prosedürü (ATP)](#kabul-test-prosedürü-atp)
4. [Arıza senaryoları ve doğrulama](#arıza-senaryoları-ve-doğrulama)
5. [Operatör arayüzü ve örnek rapor](#operatör-arayüzü-ve-örnek-rapor)
6. [Kurulum](#kurulum)
7. [Çalıştırma](#çalıştırma)
8. [Proje yapısı](#proje-yapısı)
9. [Gerçek donanımda test (HIL)](#gerçek-donanımda-test-hil)

---

## Mimari

```mermaid
flowchart LR
    subgraph ISTASYON["Test istasyonu (Python)"]
        GUI["Operatör arayüzü<br/>Tkinter"] --> MOTOR["Test motoru<br/>29 ATP testi"]
        MOTOR --> HAL["Donanım soyutlama katmanı<br/>Multimetre · Güç kaynağı · Kart bağlantısı"]
        MOTOR --> RAPOR["Kayıt ve rapor<br/>JSON · CSV · PDF"]
    end
    subgraph DUT["Sanal kart: IMU-01 simülatörü"]
        SIM["Kart modeli<br/>gürültülü ölçümler"]
        ARIZA["Arıza enjeksiyonu<br/>8 arıza tipi"] -.-> SIM
    end
    HAL -- "komutlar (UDP 5005)" --> SIM
    SIM -- "telemetri 10 Hz, 62 bayt, CRC-16 (UDP 5006)" --> HAL
```

- **Sanal kart** (`kod/sanal_dut.py`): kendini gerçek kart gibi tanıtır, 10 Hz'de ikili telemetri paketi
  gönderir (başlık, sıra no, zaman damgası, ivme/açı, besleme, CRC-16) ve komut satırından seçilen arızayı taklit eder.
- **Test motoru** (`kod/istasyon/motor.py`): testleri ATP sırasıyla çalıştırır; kritik bir test kalırsa gücü keser
  ve sonraki testleri **ATLANDI** yapar; her **KALDI** için olası arıza nedenini yazar.
- **Donanım soyutlama katmanı** (`kod/istasyon/donanim.py`): test motoru ölçü aletlerine ve karta yalnızca bu
  arayüzlerle erişir. Gerçek karta geçerken sadece bu katman değişir.

## Donanım: IMU-01 kartı

| Şematik | PCB (üstten, Gerber'den) | 3D görünüm |
|---|---|---|
| ![Şematik](gorseller/sematik.png) | ![PCB](gorseller/pcb_ust.png) | ![3D](gorseller/imu01_3d.png) |

- ESP32-WROOM-32, MPU-6050 (I2C, 0x68), AMS1117-3.3 regülatör, 8 test noktası (TP1–TP8), 4 pinli J1 konnektör
- 55 × 45 mm, 2 katman; güç hatları 0,5 mm (elle), sinyaller Freerouting, arka yüzde GND dolgusu,
  ESP32 anteni kart dışında (keep-out)
- ERC ve DRC: 0 hata. Üretim dosyaları: [Gerber + delik](donanim/IMU-01/IMU-01/gerber), [BOM](donanim/IMU-01/IMU-01/IMU-01_BOM.csv)
- Ayrıntılar: [kart tanımı](dokuman/kart_tanimi.md), [test düzeneği](dokuman/test_duzenegi.md)

## Kabul Test Prosedürü (ATP)

Tam belge: [ATP_IMU-01.pdf](dokuman/ATP_IMU-01.pdf) (Rev. B, 2 sayfa)

| Grup | Testler | Örnek kabul kriterleri |
|---|---|---|
| Ön kontroller | VIS-01, SHT-01/02 | +3V3–GND ≥ 100 Ω (kısa devre varsa karta enerji verilmez) |
| Güç | PWR-01…04 | akım 20–120 mA, 3V3 = 3,20–3,40 V |
| Haberleşme (30 s UDP kaydı) | COM-01…08, UART-01 | hız 9,5–10,5 Hz, CRC hatası ≤ %1, kayıp ≤ %1, sıra tutarsızlığı 0, gecikme ≤ 50 ms |
| Sensör | SNS-01…09, I2C-01 | WHOAMI = 0x68, yatayda Z = 0,95–1,05 g, self-test ±%14 |
| Fonksiyon | FNC-01…03 | LED, yeniden başlatma ≤ 3 s |

Kritik testler (SHT, PWR-01…03, COM-01, SNS-01) başarısız olursa test durdurulur ve sonraki testler **ATLANDI** olur.

## Arıza senaryoları ve doğrulama

Her arıza sanal karta tek tek enjekte edildi ve 20 farklı sağlam kart test edildi
(`python3 kod/dogrulama.py`). Tam sonuçlar: [doğrulama raporu](dokuman/dogrulama_raporu.md)

| # | Enjekte edilen arıza | Kalan test | İstasyonun verdiği neden (özet) |
|---|---|---|---|
| 1 | Kısa devre (3V3–GND) | SHT-02 (+26 ATLANDI) | +3V3–GND 0,35 Ω: kısa devre, karta enerji verilmedi |
| 2 | Düşük besleme (2,8 V) | PWR-03 (+23 ATLANDI) | AMS1117 arızalı ya da aşırı yük |
| 3 | Kopuk SDA hattı | SNS-01 (+12 ATLANDI) | I2C NACK: SDA/SCL kopuk ya da U2 lehimi |
| 4 | Arızalı sensör (sabit / saçma) | SNS-07 / SNS-03, 04, 08 | sensör kilitlenmiş / ivmeölçer arızalı |
| 5 | Sensör zaman aşımı | SNS-09 | okumaların %28'i zaman aşımı |
| 6 | Bozuk paket | COM-05 | CRC hatası %11: hatta gürültü |
| 7 | Paket kaybı (%5) | COM-06 | paket kaybı %5 |
| 8 | Sıra numarası atlaması | COM-07 | paket kaybı yok ama sıra no atlıyor: yazılım hatası |

Sonuç: **9/9 arıza doğru testle yakalandı, 20 sağlam kartın hiçbiri yanlışlıkla KALDI almadı.**
7 ile 8 numaralı arızalar istasyon tarafından birbirinden ayrılır: kartın zaman damgası da atlıyorsa paket
gerçekten kaybolmuştur, sadece sıra numarası atlıyorsa sorun kartın yazılımındadır.

## Operatör arayüzü ve örnek rapor

![Operatör arayüzü](gorseller/arayuz.png)

Seri no ve operatör girişi, canlı test listesi (yeşil / kırmızı / gri), canlı telemetri grafiği, anlık log,
büyük GEÇTİ / KALDI göstergesi, tek tıkla PDF rapor. Sanal testte sağ üstteki menüden arıza enjekte edilebilir.

| Rapor sayfa 1: kart bilgileri ve test tablosu | Rapor sayfa 2: grafikler ve imza alanı |
|---|---|
| ![Rapor 1](gorseller/rapor_sayfa1.png) | ![Rapor 2](gorseller/rapor_sayfa2.png) |

Her test JSON olarak kaydedilir ve bütün kartlar [üretim özetine (CSV)](kayitlar/uretim_ozeti.csv) eklenir.

## Kurulum

Ubuntu 22.04 ve Python 3.10 ile test edildi.

```bash
git clone https://github.com/tugbakarayigit/aviyonik-kart-test-istasyonu.git
cd aviyonik-kart-test-istasyonu
sudo apt install python3-tk python3-venv
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
bash kurulum/masaustu_kur.sh        # isteğe bağlı: masaüstü simgesi ve uygulama menüsü
```

## Çalıştırma

| Ne | Komut |
|---|---|
| Masaüstü uygulaması (sanal kart otomatik açılır) | masaüstündeki **IMU-01 Test İstasyonu** simgesi ya da `python3 kod/uygulama.py` |
| Sanal kart (ayrı terminalde) | `python3 kod/sanal_dut.py` · arızalı: `--ariza 1` … `--ariza 8` · liste: `--liste` |
| Arayüz | `python3 kod/arayuz.py` |
| Komut satırından test | `python3 kod/test_et.py --seri IMU-2026-0001 --operator "Ad Soyad"` |
| Telemetri izleme | `python3 kod/izle.py --sure 30` |
| Kayıttan PDF rapor üretme | `python3 kod/rapor_olustur.py --hepsi --csv` |
| Doğrulama (9 arıza + 20 sağlam kart) | `python3 kod/dogrulama.py` |
| Birim testleri ve kapsam | `python3 -m pytest` · `python3 -m pytest --cov=istasyon --cov=protokol` |

## Proje yapısı

```
donanim/IMU-01/        KiCad şematik ve PCB, BOM, Gerber ve delik dosyaları
dokuman/               kart tanımı, test düzeneği, ATP (PDF + md), doğrulama raporu
kod/
  protokol.py          telemetri paket formatı ve CRC-16/CCITT
  sanal_dut.py         sanal kart (DUT simülatörü) ve 8 arıza tipi
  istasyon/
    donanim.py         donanım soyutlama katmanı (HAL): UDP, USB seri, elle ölçüm
    seri_akis.py       seri hatta ikili paket + JSON ayırıcı
    testler.py         ATP test tanımları, sınırlar, olası arıza nedenleri
    motor.py           test motoru
    analiz.py          telemetri analizi (hız, CRC, kayıp, sıra, gecikme, sensör istatistikleri)
    kayit.py           JSON kayıt ve üretim özeti (CSV)
    grafikler.py       matplotlib grafikleri
    pdf_rapor.py       PDF test raporu (reportlab)
  arayuz.py            Tkinter operatör arayüzü
  uygulama.py          masaüstü başlatıcı
  test_et.py           komut satırından test (--ortam sanal | hil)
  seri_izle.py         gerçek kartın telemetrisini çözerek izleme, komut gönderme
  dogrulama.py         istasyon doğrulaması
testler/               pytest: protokol, analiz, motor, rapor, sanal kart, seri akış, HIL (sahte seri kart), uçtan uca
firmware/              ESP32 kart yazılımı (C++, PlatformIO)
kayitlar/ raporlar/    örnek test kayıtları ve PDF raporlar
```

## Gerçek donanımda test (HIL)

Test motoru ve ATP gerçek kartta **değişmeden** kullanılır; yalnızca [`donanim.py`](kod/istasyon/donanim.py)
içindeki sınıflar değişir. Prototip: ESP32 DevKit V1 + MPU modülü (breadboard), USB seri bağlantı.

| Arayüz | Sanal ortam | HIL ortamı (prototip) |
|---|---|---|
| `DUTBaglantisi` | UDP | `SeriDUTBaglantisi`: USB seri; ikili telemetri ve JSON yanıtlar aynı hatta ([`seri_akis.py`](kod/istasyon/seri_akis.py)) |
| `Multimetre` | sanal kartın `OLC_*` komutları | `ElleMultimetre`: istasyon test noktasını söyler, operatör multimetreyle ölçüp girer |
| `GucKaynagi` | kartı yeniden başlatma | `HilGucKaynagi`: operatör USB'yi çıkarır/takar, açılış RESET ile tekrarlanır |

Kartın kendi ADC'si ölçü aleti yerine kullanılmaz: kart kendini ölçerse kendi arızasını gizleyebilir.

**Firmware** ([`firmware/`](firmware/), C++ / PlatformIO): sanal kartla aynı 62 baytlık paket ve aynı komutlar,
10 Hz telemetri, MPU-6050 ve MPU-6500 ailesi desteği, gerçek self-test (fabrika değerleriyle karşılaştırma),
I2C hattı kilitlenince kurtarma, seri numarasının kalıcı belleğe yazılması (`SERI_YAZ`), I2C tanı komutu (`I2C_TANI`).

**ATP Rev C** (HIL için): sensör kimliği 0x68 ya da 0x70; self-test sınırı sensör tipine göre (6050 ±%14, 6500 ±%50);
operatörün yapmadığı elle ölçümler KALDI değil UYGULANMADI sayılır.

```bash
cd firmware && pio run -t upload && cd ..                     # firmware'i yükle
python3 kod/seri_izle.py --komut "SERI_YAZ IMU-2026-0101"     # üretimde bir kez
python3 kod/seri_izle.py --sure 10                            # telemetriyi çözerek izle
python3 kod/test_et.py --ortam hil --seri IMU-2026-0101 --operator "Ad Soyad"
python3 kod/arayuz.py --ortam hil --port /dev/ttyUSB0         # arayüzle
```

İlk gerçek donanım sonuçları ve HIL'in ortaya çıkardığı sorunlar: [dokuman/hil_sonuclari.md](dokuman/hil_sonuclari.md).

---

**Tuğba Karayiğit** · Eskişehir Osmangazi Üniversitesi, Elektrik-Elektronik Mühendisliği ·
[LinkedIn](https://linkedin.com/in/tugbakarayigit) · [GitHub](https://github.com/tugbakarayigit)
