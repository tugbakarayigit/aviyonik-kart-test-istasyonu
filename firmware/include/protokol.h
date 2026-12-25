// IMU-01 telemetri protokolü (kod/protokol.py ile birebir aynı).
// Paket: 62 bayt, little-endian, son 2 bayt önceki 60 baytın CRC-16/CCITT-FALSE değeri.
#pragma once
#include <stdint.h>
#include <stddef.h>

static const uint16_t PAKET_BASLIK = 0xA55A;
static const uint8_t  PAKET_VERSIYON = 1;
static const uint8_t  PAKET_TIP_TELEMETRI = 1;

static const uint16_t DURUM_LED = 1 << 0;
static const uint16_t DURUM_SENSOR_OK = 1 << 1;
static const uint16_t DURUM_I2C_HATA = 1 << 2;
static const uint16_t DURUM_SENSOR_ZAMAN_ASIMI = 1 << 3;

#pragma pack(push, 1)
struct TelemetriPaketi {
  uint16_t baslik;
  uint8_t  versiyon;
  uint8_t  tip;
  uint16_t sira_no;
  uint32_t zaman_ms;
  float ax, ay, az;        // g
  float gx, gy, gz;        // °/s
  float roll, pitch;       // derece
  float sicaklik;          // °C
  float v5, v3v3;          // V
  float akim;              // mA
  uint16_t durum;
  uint16_t crc;
};
#pragma pack(pop)

static_assert(sizeof(TelemetriPaketi) == 62, "paket 62 bayt olmali");

// Python tarafıyla aynı: crc16("123456789") == 0x29B1
inline uint16_t crc16_ccitt(const uint8_t *veri, size_t n, uint16_t crc = 0xFFFF) {
  for (size_t i = 0; i < n; i++) {
    crc ^= (uint16_t)veri[i] << 8;
    for (int b = 0; b < 8; b++)
      crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
  }
  return crc;
}
