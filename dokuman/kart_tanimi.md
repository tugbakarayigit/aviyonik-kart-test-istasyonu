# Kart Tanımı – IMU-01 Aviyonik Sensör Kartı

## 1. Kartın Görevi

IMU-01, bir İHA üzerinde ivme ve açısal hız verisini ölçüp telemetri olarak
yer istasyonuna gönderen küçük bir aviyonik karttır. Bu projede kart,
üretim sonrası test edilen "Test Edilen Birim" (DUT – Device Under Test) olarak kullanılır.

## 2. Kart Bileşenleri

| Ref | Bileşen | Görevi |
|-----|---------|--------|
| U1 | ESP32-WROOM-32 | Ana işlemci, Wi-Fi/UDP telemetri |
| U2 | MPU6050 | 3 eksenli ivmeölçer + 3 eksenli jiroskop (I2C) |
| U3 | AMS1117-3.3 | 5 V → 3,3 V gerilim regülatörü |
| D1 | LED (yeşil) + R1 220 Ω | Durum göstergesi |
| C1, C2 | 10 µF kondansatör | Regülatör giriş/çıkış filtresi |
| C3 | 100 nF kondansatör | MPU6050 besleme dekuplajı |
| R2, R3 | 4,7 kΩ direnç | I2C pull-up (SDA, SCL) |
| J1 | 4 pinli konnektör | 5 V, GND, UART TX, UART RX |

## 3. Test Noktaları

| Test Noktası | Sinyal | Beklenen Değer | Kullanılan Test |
|--------------|--------|----------------|-----------------|
| TP1 | 5 V giriş | 5,0 V ± 0,25 V | Giriş gerilimi |
| TP2 | 3,3 V ray | 3,3 V ± 0,1 V | Besleme gerilimi |
| TP3 | GND | 0 V (referans) | Tüm ölçümler |
| TP4 | I2C SDA | Boşta 3,3 V (pull-up) | Sensör hattı sürekliliği |
| TP5 | I2C SCL | Boşta 3,3 V (pull-up) | Sensör hattı sürekliliği |
| TP6 | LED | Çalışırken 1 Hz yanıp söner | Durum göstergesi |
| TP7 | UART TX | 115200 baud veri | Seri haberleşme |
| TP8 | UART RX | 115200 baud veri | Seri haberleşme |

## 4. Elektriksel Özellikler

| Özellik | Değer |
|---------|-------|
| Giriş gerilimi | 5 V (USB veya J1) |
| Çalışma gerilimi | 3,3 V |
| Normal akım tüketimi | 80–150 mA (Wi-Fi açıkken) |
| MPU6050 I2C adresi | 0x68 |
| Telemetri hızı | 10 Hz (UDP) |
| Seri haberleşme | 115200 baud |

## 5. Seri Numarası Formatı

`IMU-YYYY-NNNN`

- `IMU` → Kart tipi
- `YYYY` → Üretim yılı
- `NNNN` → Sıra numarası (0001'den başlar)

Örnek: `IMU-2026-0001`
