# IMU-01 Test Düzeneği

Bu belge, IMU-01 kartının üretim sonrası testinde kullanılan düzeneği tanımlar.
Proje iki seviyede çalışır: **sanal test** (şu an) ve **fiziksel test** (kart üretildiğinde, HIL).

## 1. Sanal test düzeneği

```mermaid
flowchart LR
    subgraph PC["Test Bilgisayarı (Ubuntu)"]
        TS["Test İstasyonu<br/>(Python + Tkinter)"]
        LOG[("Kayıtlar<br/>JSON / CSV")]
        RPT["PDF Test Raporu"]
    end
    subgraph SIM["Sanal DUT"]
        DUT["IMU-01 Simülatörü"]
        FI["Hata Enjeksiyonu<br/>(8 hata tipi)"]
    end
    DUT -- "UDP telemetri<br/>10 Hz + CRC-16" --> TS
    TS -- "Komutlar<br/>(self-test, LED, reset)" --> DUT
    FI -. "hata ekler" .-> DUT
    TS --> LOG
    TS --> RPT
```

## 2. Fiziksel test düzeneği (hedef)

```mermaid
flowchart LR
    PSU["Laboratuvar Güç Kaynağı<br/>5 V, akım sınırı 300 mA"] -- "+5V / GND" --> J1
    PC["Test Bilgisayarı"] -- "USB" --> UART["USB-UART<br/>Dönüştürücü (3.3 V)"]
    UART -- "TX / RX" --> J1
    subgraph DUT["IMU-01 (DUT)"]
        J1["J1 Konnektör"]
        TP["TP1–TP8<br/>Test Noktaları"]
    end
    FIX["Pogo-pin Test Fikstürü"] --> TP
    FIX --> DMM["Multimetre"]
    FIX --> OSC["Osiloskop"]
    DMM -- "ölçüm" --> PC
    OSC -- "ölçüm" --> PC
```

## 3. Test noktaları ve beklenen değerler

| TP | Net | Ölçüm | Beklenen değer | Not |
|---|---|---|---|---|
| TP1 | +5V | DC gerilim | 4,75 – 5,25 V | Giriş beslemesi |
| TP2 | +3V3 | DC gerilim | 3,20 – 3,40 V | AMS1117 çıkışı |
| TP3 | GND | Referans | 0 V | Tüm ölçümlerin referansı |
| TP4 | SDA | Boşta gerilim / dalga şekli | ≈ 3,3 V (pull-up) | I2C, 4,7 kΩ pull-up |
| TP5 | SCL | Boşta gerilim / dalga şekli | ≈ 3,3 V (pull-up) | I2C, 4,7 kΩ pull-up |
| TP6 | LED_A | DC gerilim | Yanarken ≈ 1,9 – 2,3 V, sönükken ≈ 0 V | Yeşil LED anodu |
| TP7 | UART_TX | Boşta gerilim / dalga şekli | ≈ 3,3 V | UART boşta yüksek |
| TP8 | UART_RX | Boşta gerilim / dalga şekli | ≈ 3,3 V | UART boşta yüksek |

Bu değerler, Aşama 4'teki Kabul Test Prosedürü'nün (ATP) temelini oluşturur.

## 4. Test akışı (özet)

1. Görsel kontrol (lehim, yön, eksik bileşen)
2. Güç vermeden önce kısa devre kontrolü (+5V–GND, +3V3–GND)
3. Akım sınırlı güç verme, besleme akımının ölçülmesi
4. TP1, TP2 gerilim ölçümü
5. UART bağlantısı ve seri numarası okuma
6. I2C üzerinden MPU-6050 kimlik kontrolü (WHO_AM_I = 0x68)
7. Sensör verisi kontrolü (durağan kartta ivme ≈ 1 g)
8. LED testi (TP6)
9. Sonuçların kaydı ve PDF rapor
