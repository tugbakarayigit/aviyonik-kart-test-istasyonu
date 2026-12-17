# Kart Tanımı – IMU-01 Aviyonik Sensör Kartı

Revizyon: 1.0 (şematikle uyumlu)

## 1. Kartın Görevi

IMU-01, bir İHA üzerinde ivme ve açısal hız verisini ölçüp telemetri olarak
yer istasyonuna gönderen küçük bir aviyonik karttır. Bu projede kart,
üretim sonrası test edilen "Test Edilen Birim" (DUT – Device Under Test) olarak kullanılır.

## 2. Kart Bileşenleri

| Ref | Bileşen | Değer | Görevi |
|-----|---------|-------|--------|
| U1 | ESP32-WROOM-32 | – | Ana işlemci, Wi-Fi/UDP telemetri |
| U2 | MPU-6050 | – | 3 eksenli ivmeölçer + 3 eksenli jiroskop (I2C, adres 0x68) |
| U3 | AMS1117-3.3 | – | 5 V → 3,3 V gerilim regülatörü |
| D1 | LED | Yeşil | Durum göstergesi |
| R1 | Direnç | 4,7 kΩ | I2C SDA pull-up |
| R2 | Direnç | 220 Ω | LED akım sınırlama |
| R3 | Direnç | 10 kΩ | ESP32 EN pull-up |
| R4 | Direnç | 4,7 kΩ | I2C SCL pull-up |
| C1 | Kondansatör (polarize) | 10 µF | Regülatör çıkış filtresi (3,3 V) |
| C2 | Kondansatör (polarize) | 10 µF | Regülatör giriş filtresi (5 V) |
| C3 | Kondansatör | 100 nF | ESP32 besleme dekuplajı |
| C4 | Kondansatör | 100 nF | MPU-6050 REGOUT (datasheet şartı) |
| C5 | Kondansatör | 2,2 nF | MPU-6050 CPOUT (datasheet şartı) |
| C6 | Kondansatör | 100 nF | ESP32 EN gecikmesi (güvenli açılış) |
| J1 | 4 pinli konnektör | – | 1: +5V, 2: GND, 3: UART_TX, 4: UART_RX |

## 3. Test Noktaları

| Test Noktası | Hat | Beklenen Değer | Kullanılan Test |
|--------------|-----|----------------|-----------------|
| TP1 | +5V | 5,0 V ± 0,25 V | Giriş gerilimi |
| TP2 | +3V3 | 3,3 V ± 0,1 V | Besleme gerilimi |
| TP3 | GND | 0 V (referans) | Tüm ölçümler |
| TP4 | SDA | Boşta 3,3 V (pull-up) | Sensör hattı sürekliliği |
| TP5 | SCL | Boşta 3,3 V (pull-up) | Sensör hattı sürekliliği |
| TP6 | LED_A | LED yanarken yaklaşık 2 V | Durum göstergesi |
| TP7 | UART_TX | 115200 baud veri | Seri haberleşme |
| TP8 | UART_RX | 115200 baud veri | Seri haberleşme |

## 4. Bağlantı Listesi (Netlist Özeti)

| Hat | Bağlı pinler |
|-----|--------------|
| +5V | J1-1, U3 VI, C2(+), TP1 |
| +3V3 | U3 VO, C1(+), C3, U1 VDD, U2 VDD, U2 VLOGIC, R1, R3, R4, TP2 |
| GND | J1-2, U3 GND, U1 GND, U2 GND/AD0/FSYNC/CLKIN, C1–C6, D1 katot, TP3 |
| SDA | U1 IO21, U2 SDA, R1, TP4 |
| SCL | U1 IO22, U2 SCL, R4, TP5 |
| EN | U1 EN, R3, C6 |
| UART_TX | U1 TXD0, J1-3, TP7 |
| UART_RX | U1 RXD0, J1-4, TP8 |
| LED_CTRL | U1 IO2, R2 |
| LED_A | R2, D1 anot, TP6 |
| REGOUT | U2 REGOUT, C4 |
| CPOUT | U2 CPOUT, C5 |

## 5. Elektriksel Özellikler

| Özellik | Değer |
|---------|-------|
| Giriş gerilimi | 5 V (J1) |
| Çalışma gerilimi | 3,3 V |
| Normal akım tüketimi | 80–150 mA (Wi-Fi açıkken) |
| MPU-6050 I2C adresi | 0x68 (AD0 = GND) |
| Telemetri hızı | 10 Hz (UDP) |
| Seri haberleşme | 115200 baud |

## 6. Seri Numarası Formatı

`IMU-YYYY-NNNN` → Örnek: `IMU-2026-0001`
