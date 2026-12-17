"""Telemetri izleyici: sanal kartın paketlerini alır, doğrular ve özetler.

Kullanım:
  python3 kod/izle.py              # her saniye bir özet satırı yazar
  python3 kod/izle.py --sure 30    # 30 s dinler, sonra rapor verir
"""

import argparse
import math
import socket
import time

import protokol as p


def main():
    ap = argparse.ArgumentParser(description="IMU-01 telemetri izleyici")
    ap.add_argument("--port", type=int, default=5006)
    ap.add_argument("--sure", type=float, default=0, help="dinleme süresi (s); 0 = Ctrl+C'ye kadar")
    args = ap.parse_args()

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", args.port))
    s.settimeout(0.2)
    print(f"UDP {args.port} dinleniyor... (Ctrl+C ile çık)")

    gecerli = crc_hata = kayip = bozuk_arada = 0
    onceki_sira = None
    son = None
    baslangic = time.monotonic()
    son_yazdirma = baslangic
    saniye_paket = 0

    try:
        while True:
            simdi = time.monotonic()
            if args.sure and simdi - baslangic >= args.sure:
                break
            try:
                veri, _ = s.recvfrom(2048)
            except socket.timeout:
                veri = None

            if veri is not None:
                try:
                    t = p.coz(veri)
                except p.PaketHatasi as e:
                    crc_hata += 1
                    bozuk_arada += 1          # bu paketin sıra no'su okunamadı
                    print(f"  ! {e}")
                else:
                    gecerli += 1
                    saniye_paket += 1
                    if onceki_sira is not None:
                        fark = (t.sira_no - onceki_sira) & 0xFFFF
                        eksik = fark - 1 - bozuk_arada   # bozuk gelenler kayıp sayılmaz
                        if eksik > 0:
                            kayip += eksik
                            print(f"  ! sıra no atladı: {onceki_sira} -> {t.sira_no} ({eksik} paket eksik)")
                    onceki_sira = t.sira_no
                    bozuk_arada = 0
                    son = t

            if simdi - son_yazdirma >= 1.0:
                if son is None:
                    print("  ... telemetri yok")
                else:
                    sensor = ("I2C HATA" if son.durum & p.DURUM_I2C_HATA else
                              "ZAMAN AŞIMI" if son.durum & p.DURUM_SENSOR_ZAMAN_ASIMI else
                              f"a=({son.ax:+.3f},{son.ay:+.3f},{son.az:+.3f}) g")
                    if not math.isnan(son.roll):
                        sensor += f"  roll={son.roll:+.1f}° pitch={son.pitch:+.1f}°"
                    print(f"{saniye_paket:2d} Hz | sıra {son.sira_no:5d} | 5V={son.v5:.2f} "
                          f"3V3={son.v3v3:.2f} V | {son.akim:5.1f} mA | {sensor}")
                saniye_paket = 0
                son_yazdirma = simdi
    except KeyboardInterrupt:
        pass

    toplam = gecerli + crc_hata + kayip
    sure = time.monotonic() - baslangic
    print("\n--- Özet ---")
    print(f"Süre          : {sure:.1f} s")
    print(f"Geçerli paket : {gecerli}  ({gecerli / sure:.2f} Hz)")
    if toplam:
        print(f"CRC hatası    : {crc_hata}  (%{100 * crc_hata / toplam:.1f})")
        print(f"Kayıp (sıra)  : {kayip}  (%{100 * kayip / toplam:.1f})")


if __name__ == "__main__":
    main()
