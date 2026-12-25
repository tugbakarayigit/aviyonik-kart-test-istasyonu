"""Gerçek karta (ESP32, USB seri) komut gönderir ve telemetriyi okunur şekilde gösterir.

PlatformIO seri monitörü ikili paketleri anlamsız karakter olarak gösterir; bu araç onları çözer.
Kullanım (sanal ortam etkin: source venv/bin/activate):
  python3 kod/seri_izle.py                       # telemetriyi canlı göster (Ctrl+C ile çık)
  python3 kod/seri_izle.py --komut WHOAMI        # tek komut gönder, yanıtı yaz
  python3 kod/seri_izle.py --komut "SERI_YAZ IMU-2026-0101"
  python3 kod/seri_izle.py --sure 10             # 10 s dinle, sonunda özet ver
"""

import argparse
import math
import sys
import time

import protokol as p
from istasyon.donanim import OlcumHatasi, SeriDUTBaglantisi


def bayraklar(d):
    adlar = [(p.DURUM_LED, "LED"), (p.DURUM_SENSOR_OK, "SENSOR_OK"),
             (p.DURUM_I2C_HATA, "I2C_HATA"), (p.DURUM_SENSOR_ZAMAN_ASIMI, "ZAMAN_ASIMI")]
    return ",".join(a for b, a in adlar if d & b) or "-"


def f(x, n=3, gen=7):
    return f"{'—':>{gen}}" if math.isnan(x) else f"{x:{gen}.{n}f}"


def main():
    ap = argparse.ArgumentParser(description="IMU-01 gerçek kart seri izleyici")
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--komut", help="gönderilecek komut (ör. WHOAMI, LED_ON, SELFTEST)")
    ap.add_argument("--sure", type=float, default=0, help="dinleme süresi (s); 0 = Ctrl+C'ye kadar")
    args = ap.parse_args()

    try:
        dut = SeriDUTBaglantisi(args.port)
    except OlcumHatasi as e:
        print(f"HATA: {e}")
        return 2

    try:
        if args.komut:
            y = dut.komut(args.komut, zaman_asimi=10.0)   # I2C_TANI sensör yokken birkaç saniye sürer
            print(y if y is not None else "Yanıt yok (kart takılı ve firmware yüklü mü?)")
            return 0 if y and y.get("durum") == "OK" else 1

        print(f"{args.port} dinleniyor... (Ctrl+C ile çık)")
        print(" sıra   zaman_s      ax      ay      az      gx      gy      gz   sıc°C   3V3_V  durum")
        bitis = time.monotonic() + args.sure if args.sure else math.inf
        toplam = hatali = 0
        while time.monotonic() < bitis:
            paket = dut.telemetri_bekle(0.5)
            if paket is None:
                continue
            toplam += 1
            try:
                t = p.coz(paket[1])
            except p.PaketHatasi as e:
                hatali += 1
                print(f"  bozuk paket: {e}")
                continue
            if toplam % 5 == 1:                       # 10 Hz akış ekranı doldurmasın: 2 satır/s
                print(f"{t.sira_no:5d} {t.zaman_ms / 1000:9.1f} {f(t.ax)} {f(t.ay)} {f(t.az)} "
                      f"{f(t.gx, 2)} {f(t.gy, 2)} {f(t.gz, 2)} {f(t.sicaklik, 1)} {f(t.v3v3, 2)}  "
                      f"{bayraklar(t.durum)}")
        print(f"\n{toplam} paket, {hatali} bozuk, {dut._cozucu.atlanan} bayt atlandı")
    except KeyboardInterrupt:
        print()
    finally:
        dut.kapat()
    return 0


if __name__ == "__main__":
    sys.exit(main())
