"""IMU-01 haberleşme protokolü.

İki kanal vardır:
  * Telemetri (DUT -> istasyon): ikili (binary) paket, 10 Hz, CRC-16 korumalı.
  * Komut (istasyon -> DUT): kısa ASCII komut; DUT JSON metinle yanıt verir.

Telemetri paket yapısı (little-endian, toplam 62 bayt):

  Alan            Tip      Bayt  Açıklama
  -------------   ------   ----  ------------------------------------------
  baslik          uint16   2     Sabit 0xA55A (paketin başını tanımak için)
  versiyon        uint8    1     Protokol sürümü (1)
  tip             uint8    1     0x01 = telemetri
  sira_no         uint16   2     Her pakette 1 artar, 65535'ten sonra 0'a döner
  zaman_ms        uint32   4     Kart açıldığından beri geçen süre (ms)
  ax, ay, az      float32  12    İvme (g)
  gx, gy, gz      float32  12    Açısal hız (°/s)
  roll, pitch     float32  8     Eğim açıları (°), ivmeden hesaplanır
  sicaklik        float32  4     Sensör sıcaklığı (°C)
  v5, v3v3        float32  8     Besleme gerilimleri (V)
  akim            float32  4     Besleme akımı (mA)
  durum           uint16   2     Durum bayrakları (aşağıda)
  crc             uint16   2     CRC-16/CCITT-FALSE (önceki 60 baytın)
"""

import math
import struct
from dataclasses import dataclass, fields

BASLIK = 0xA55A
VERSIYON = 1
TIP_TELEMETRI = 0x01

# Durum bayrakları (durum alanındaki bitler)
DURUM_LED = 1 << 0             # LED açık
DURUM_SENSOR_OK = 1 << 1       # Sensörden geçerli veri okundu
DURUM_I2C_HATA = 1 << 2        # I2C hattında iletişim hatası
DURUM_SENSOR_ZAMAN_ASIMI = 1 << 3  # Sensör zamanında yanıt vermedi

_GOVDE = struct.Struct("<HBBHI12fH")   # CRC hariç tüm alanlar
_CRC = struct.Struct("<H")
PAKET_BOYU = _GOVDE.size + _CRC.size   # 62


def crc16_ccitt(veri: bytes, crc: int = 0xFFFF) -> int:
    """CRC-16/CCITT-FALSE: polinom 0x1021, başlangıç 0xFFFF.

    Her bayt sırayla işlenir; her bit için en üst bit 1 ise polinomla XOR yapılır.
    Bilinen test değeri: crc16_ccitt(b"123456789") == 0x29B1
    """
    for bayt in veri:
        crc ^= bayt << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


@dataclass
class Telemetri:
    sira_no: int
    zaman_ms: int
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float
    roll: float
    pitch: float
    sicaklik: float
    v5: float
    v3v3: float
    akim: float
    durum: int

    def kodla(self) -> bytes:
        """Paketi baytlara çevirir ve sonuna CRC ekler."""
        govde = _GOVDE.pack(
            BASLIK, VERSIYON, TIP_TELEMETRI,
            self.sira_no & 0xFFFF, self.zaman_ms & 0xFFFFFFFF,
            self.ax, self.ay, self.az, self.gx, self.gy, self.gz,
            self.roll, self.pitch, self.sicaklik, self.v5, self.v3v3, self.akim,
            self.durum,
        )
        return govde + _CRC.pack(crc16_ccitt(govde))

    def sozluk(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


class PaketHatasi(Exception):
    """Paket çözülemediğinde fırlatılır (boy, başlık veya CRC hatası)."""


def coz(veri: bytes) -> Telemetri:
    """Baytları Telemetri nesnesine çevirir; bozuk paketi reddeder."""
    if len(veri) != PAKET_BOYU:
        raise PaketHatasi(f"boy hatası: {len(veri)} bayt (beklenen {PAKET_BOYU})")
    govde, crc_bayt = veri[:-2], veri[-2:]
    (gelen_crc,) = _CRC.unpack(crc_bayt)
    hesap_crc = crc16_ccitt(govde)
    if gelen_crc != hesap_crc:
        raise PaketHatasi(f"CRC hatası: gelen 0x{gelen_crc:04X}, hesaplanan 0x{hesap_crc:04X}")
    alanlar = _GOVDE.unpack(govde)
    baslik, versiyon, tip = alanlar[0], alanlar[1], alanlar[2]
    if baslik != BASLIK:
        raise PaketHatasi(f"başlık hatası: 0x{baslik:04X}")
    if versiyon != VERSIYON or tip != TIP_TELEMETRI:
        raise PaketHatasi(f"desteklenmeyen sürüm/tip: {versiyon}/{tip}")
    return Telemetri(*alanlar[3:])


def egim_acilari(ax: float, ay: float, az: float) -> tuple[float, float]:
    """İvme vektöründen roll ve pitch açılarını (derece) hesaplar."""
    roll = math.degrees(math.atan2(ay, az))
    pitch = math.degrees(math.atan2(-ax, math.hypot(ay, az)))
    return roll, pitch
