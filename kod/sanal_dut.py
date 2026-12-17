"""IMU-01 sanal kartı (DUT simülatörü).

Gerçek bir IMU-01 kartı gibi davranır:
  * 10 Hz'de UDP ile ikili telemetri paketi gönderir (bkz. protokol.py).
  * Komut portundan gelen ASCII komutlara JSON ile yanıt verir.
  * Ölçüm değerlerine gerçekçi gürültü ekler.
  * Komut satırından seçilen bir arızayı taklit eder.

Kullanım:
  python3 kod/sanal_dut.py                    # arızasız kart
  python3 kod/sanal_dut.py --ariza 2          # düşük besleme (2,8 V)
  python3 kod/sanal_dut.py --ariza 4 --mod sacma
  python3 kod/sanal_dut.py --liste            # arızaları listele

Komutlar (istasyon -> DUT, UDP 5005):
  Kart yazılımına giden komutlar (kart çalışmıyorsa yanıt gelmez):
    PING, KIMLIK, WHOAMI, SELFTEST, LED_ON, LED_OFF, RESET
  Ölçü aleti komutları (gerçekte multimetre / güç kaynağı yapar; simülatör taklit eder):
    OLC_GERILIM TP1..TP8, OLC_DIRENC TP1|TP2, OLC_AKIM
  Yalnızca simülatörde:
    SIM_ARIZA <0-8>
"""

import argparse
import json
import math
import random
import select
import socket
import time

import protokol as p

TELEMETRI_HZ = 10
FIRMWARE = "1.0.0"
WHO_AM_I = 0x68

ARIZALAR = {
    0: ("yok", "Arıza yok (sağlam kart)"),
    1: ("kisa_devre", "Kısa devre (3V3–GND)"),
    2: ("dusuk_besleme", "Düşük besleme (3V3 hattı 2,8 V)"),
    3: ("sda_kopuk", "Kopuk SDA hattı (sensöre ulaşılamıyor)"),
    4: ("sensor_arizali", "Arızalı sensör (--mod sabit | sacma)"),
    5: ("sensor_zaman_asimi", "Sensör zaman aşımı (okumaların ~%30'u gecikiyor)"),
    6: ("bozuk_paket", "Bozuk paket (paketlerin ~%10'unda CRC hatası)"),
    7: ("paket_kaybi", "Paket kaybı (%5)"),
    8: ("sira_atlamasi", "Sıra numarası atlaması (~2 s'de bir)"),
}

NAN = float("nan")


class KartModeli:
    """Kartın fiziksel davranışı: sensör, besleme, test noktaları."""

    def __init__(self, seri_no: str, ariza: int, mod: str):
        self.seri_no = seri_no
        self.ariza = ariza
        self.mod = mod
        self.led = False
        # Her kartın kendine özgü küçük sapmaları olur; seri numarasından türetilir,
        # böylece aynı kart her çalıştırmada aynı davranır.
        r = random.Random(seri_no)
        self.ivme_sapma = [r.uniform(-0.01, 0.01) for _ in range(3)]
        self.gyro_sapma = [r.uniform(-1.5, 1.5) for _ in range(3)]
        self.selftest = [r.uniform(-5, 5) for _ in range(6)]
        self.sabit_ornek = None

    # ---- Besleme -------------------------------------------------------
    def kart_calisiyor(self) -> bool:
        """Kısa devrede 3V3 çöker, ESP32 çalışmaz."""
        return self.ariza != 1

    def gerilim_5v(self) -> float:
        if self.ariza == 1:
            return random.gauss(1.15, 0.02)   # güç kaynağı akım sınırında, gerilim düşer
        return random.gauss(5.00, 0.01)

    def gerilim_3v3(self) -> float:
        if self.ariza == 1:
            return abs(random.gauss(0.01, 0.005))
        if self.ariza == 2:
            return random.gauss(2.80, 0.01)
        return random.gauss(3.30, 0.005)

    def akim(self) -> float:
        if self.ariza == 1:
            return 300.0 + random.gauss(0, 0.5)   # akım sınırı
        return random.gauss(72.0, 2.0) + (5.0 if self.led else 0.0)

    # ---- Sensör --------------------------------------------------------
    def sensor_oku(self):
        """(ivme[3], gyro[3], sicaklik, durum_bitleri) döndürür."""
        if self.ariza == 3:                       # SDA kopuk: sensör yanıt vermez
            return [NAN] * 3, [NAN] * 3, NAN, p.DURUM_I2C_HATA
        if self.ariza == 5 and random.random() < 0.30:
            return [NAN] * 3, [NAN] * 3, NAN, p.DURUM_SENSOR_ZAMAN_ASIMI

        ivme = [
            self.ivme_sapma[0] + random.gauss(0, 0.004),
            self.ivme_sapma[1] + random.gauss(0, 0.004),
            1.0 + self.ivme_sapma[2] + random.gauss(0, 0.004),
        ]
        gyro = [self.gyro_sapma[i] + random.gauss(0, 0.05) for i in range(3)]
        sicaklik = 31.0 + random.gauss(0, 0.1)

        if self.ariza == 4:
            if self.mod == "sabit":               # veri donmuş: hep aynı örnek
                if self.sabit_ornek is None:
                    self.sabit_ornek = (ivme, gyro, sicaklik)
                ivme, gyro, sicaklik = self.sabit_ornek
            else:                                 # saçma değerler
                ivme = [0.02, -0.01, -7.9]
                gyro = [250.0, -250.0, 250.0]
                sicaklik = -40.0
        return ivme, gyro, sicaklik, p.DURUM_SENSOR_OK

    def whoami(self):
        if self.ariza == 3:
            return None, "I2C_NACK"
        if self.ariza == 5 and random.random() < 0.30:
            return None, "ZAMAN_ASIMI"
        return WHO_AM_I, None

    def selftest_sonuc(self):
        eksen = ["ax", "ay", "az", "gx", "gy", "gz"]
        if self.ariza == 3:
            return None, "I2C_NACK"
        if self.ariza == 4:
            degerler = [63.0, -71.5, 88.2, 95.0, -90.4, 77.7]
        else:
            degerler = [v + random.gauss(0, 0.3) for v in self.selftest]
        return {e: round(v, 2) for e, v in zip(eksen, degerler)}, None

    # ---- Test noktaları (ölçü aleti) -------------------------------------
    def tp_gerilim(self, tp: str):
        v3 = self.gerilim_3v3()
        degerler = {
            "TP1": self.gerilim_5v(),
            "TP2": v3,
            "TP3": abs(random.gauss(0, 0.001)),
            "TP4": v3 - 0.01,                     # I2C boşta: pull-up ile yüksek
            "TP5": v3 - 0.01,
            "TP6": random.gauss(2.05, 0.02) if (self.led and self.kart_calisiyor()) else abs(random.gauss(0, 0.002)),
            "TP7": v3 - 0.02,                     # UART boşta yüksek
            "TP8": v3 - 0.02,
        }
        return degerler.get(tp)

    def tp_direnc(self, tp: str):
        """Güç yokken TP ile GND arası direnç (Ω)."""
        if tp == "TP1":
            return random.gauss(8200, 150)
        if tp == "TP2":
            return 0.35 if self.ariza == 1 else random.gauss(3300, 80)
        return None


class SanalDUT:
    def __init__(self, args):
        self.model = KartModeli(args.seri, args.ariza, args.mod)
        self.hedef = (args.hedef, args.tele_port)
        self.sessiz = args.sessiz

        self.tele = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.komut = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.komut.bind(("0.0.0.0", args.komut_port))

        self.acilis = time.monotonic()
        self.acilis_bitis = self.acilis + 0.5     # açılış süresi: bu sürede paket yok
        self.sira = 0
        self.gonderilen = 0

    # ---- Telemetri ---------------------------------------------------------
    def paket_olustur(self) -> p.Telemetri:
        m = self.model
        ivme, gyro, sicaklik, durum = m.sensor_oku()
        if math.isnan(ivme[0]):
            roll = pitch = NAN
        else:
            roll, pitch = p.egim_acilari(*ivme)
        if m.led:
            durum |= p.DURUM_LED
        zaman_ms = int((time.monotonic() - self.acilis) * 1000)
        return p.Telemetri(self.sira, zaman_ms, *ivme, *gyro, roll, pitch, sicaklik,
                           m.gerilim_5v(), m.gerilim_3v3(), m.akim(), durum)

    def telemetri_gonder(self):
        if not self.model.kart_calisiyor() or time.monotonic() < self.acilis_bitis:
            return
        paket = self.paket_olustur().kodla()
        ariza = self.model.ariza

        if ariza == 8 and self.sira > 0 and self.sira % 20 == 0:
            self.sira += random.randint(3, 10)    # sıra no atlar, ama paket kaybolmaz
            paket = self.paket_olustur().kodla()
        self.sira = (self.sira + 1) & 0xFFFF

        if ariza == 7 and random.random() < 0.05:
            return                                # paket kayboldu
        if ariza == 6 and random.random() < 0.10:
            b = bytearray(paket)
            b[random.randrange(4, len(b) - 2)] ^= 0xFF   # veri bozuldu, CRC tutmaz
            paket = bytes(b)

        self.tele.sendto(paket, self.hedef)
        self.gonderilen += 1
        if not self.sessiz and self.gonderilen % 50 == 0:
            print(f"[DUT] {self.gonderilen} paket gönderildi (sıra no {self.sira})")

    # ---- Komutlar ------------------------------------------------------------
    def komut_isle(self, metin: str) -> dict | None:
        parca = metin.strip().upper().split()
        if not parca:
            return {"durum": "HATA", "hata": "BOS_KOMUT"}
        k, arg = parca[0], (parca[1] if len(parca) > 1 else None)
        m = self.model
        yanit = {"komut": k}

        # Ölçü aleti komutları: kart çalışmasa da yanıt verir
        if k == "OLC_GERILIM":
            v = m.tp_gerilim(arg)
            return yanit | ({"durum": "OK", "tp": arg, "gerilim_v": round(v, 4)} if v is not None
                            else {"durum": "HATA", "hata": "GECERSIZ_TP"})
        if k == "OLC_DIRENC":
            r = m.tp_direnc(arg)
            return yanit | ({"durum": "OK", "tp": arg, "direnc_ohm": round(r, 2)} if r is not None
                            else {"durum": "HATA", "hata": "GECERSIZ_TP"})
        if k == "OLC_AKIM":
            return yanit | {"durum": "OK", "akim_ma": round(m.akim(), 2)}
        if k == "SIM_ARIZA":
            if arg is None or not arg.isdigit() or int(arg) not in ARIZALAR:
                return yanit | {"durum": "HATA", "hata": "GECERSIZ_ARIZA"}
            m.ariza = int(arg)
            m.sabit_ornek = None
            print(f"[DUT] Arıza değişti: {arg} - {ARIZALAR[m.ariza][1]}")
            return yanit | {"durum": "OK", "ariza": m.ariza, "ad": ARIZALAR[m.ariza][0]}

        # Kart yazılımı komutları: kart çalışmıyorsa sessiz kalır (zaman aşımı)
        if not m.kart_calisiyor() or time.monotonic() < self.acilis_bitis:
            return None

        if k == "PING":
            return yanit | {"durum": "OK"}
        if k == "KIMLIK":
            return yanit | {"durum": "OK", "model": "IMU-01", "seri_no": m.seri_no, "firmware": FIRMWARE}
        if k == "WHOAMI":
            deger, hata = m.whoami()
            return yanit | ({"durum": "OK", "deger": f"0x{deger:02X}"} if hata is None
                            else {"durum": "HATA", "hata": hata})
        if k == "SELFTEST":
            sonuc, hata = m.selftest_sonuc()
            return yanit | ({"durum": "OK", "sapma_yuzde": sonuc} if hata is None
                            else {"durum": "HATA", "hata": hata})
        if k in ("LED_ON", "LED_OFF"):
            m.led = (k == "LED_ON")
            return yanit | {"durum": "OK", "led": m.led}
        if k == "RESET":
            self.acilis = time.monotonic()
            self.acilis_bitis = self.acilis + 1.5
            self.sira = 0
            m.led = False
            return yanit | {"durum": "OK"}
        return yanit | {"durum": "HATA", "hata": "BILINMEYEN_KOMUT"}

    def komutlari_dinle(self, bekleme: float):
        hazir, _, _ = select.select([self.komut], [], [], max(0.0, bekleme))
        if not hazir:
            return
        veri, adres = self.komut.recvfrom(1024)
        metin = veri.decode("ascii", errors="replace")
        yanit = self.komut_isle(metin)
        if not self.sessiz and not metin.strip().upper().startswith("PING"):
            print(f"[DUT] Komut: {metin.strip()!r} -> {'yanıt yok' if yanit is None else yanit['durum']}")
        if yanit is not None:
            self.komut.sendto(json.dumps(yanit, ensure_ascii=False).encode("utf-8"), adres)

    # ---- Ana döngü -----------------------------------------------------------
    def calistir(self):
        periyot = 1.0 / TELEMETRI_HZ
        sonraki = time.monotonic()
        while True:
            simdi = time.monotonic()
            if simdi >= sonraki:
                self.telemetri_gonder()
                sonraki += periyot
                if simdi - sonraki > 1.0:         # bilgisayar uyuduysa zamanlamayı yenile
                    sonraki = simdi + periyot
            self.komutlari_dinle(sonraki - time.monotonic())


def main():
    ap = argparse.ArgumentParser(description="IMU-01 sanal kart (DUT simülatörü)")
    ap.add_argument("--ariza", type=int, default=0, choices=ARIZALAR.keys(), help="arıza numarası (0-8)")
    ap.add_argument("--mod", choices=["sabit", "sacma"], default="sabit", help="arıza 4 için sensör davranışı")
    ap.add_argument("--seri", default="IMU-2026-0001", help="kart seri numarası")
    ap.add_argument("--hedef", default="127.0.0.1", help="telemetrinin gönderileceği IP")
    ap.add_argument("--tele-port", type=int, default=5006)
    ap.add_argument("--komut-port", type=int, default=5005)
    ap.add_argument("--sessiz", action="store_true", help="konsola durum yazma")
    ap.add_argument("--liste", action="store_true", help="arıza listesini göster ve çık")
    ap.add_argument("--tohum", type=int, default=None, help="rastgele sayı tohumu (tekrarlanabilir deneme için)")
    args = ap.parse_args()
    if args.tohum is not None:
        random.seed(args.tohum)

    if args.liste:
        for n, (ad, aciklama) in ARIZALAR.items():
            print(f"  {n}: {ad:<20} {aciklama}")
        return

    dut = SanalDUT(args)
    print("=" * 60)
    print(f" IMU-01 sanal kart | seri no {args.seri} | firmware {FIRMWARE}")
    print(f" Telemetri -> {args.hedef}:{args.tele_port} ({TELEMETRI_HZ} Hz, {p.PAKET_BOYU} bayt)")
    print(f" Komutlar  <- UDP {args.komut_port}")
    print(f" Arıza     : {args.ariza} - {ARIZALAR[args.ariza][1]}")
    print("=" * 60)
    try:
        dut.calistir()
    except KeyboardInterrupt:
        print("\n[DUT] Kapatıldı.")


if __name__ == "__main__":
    main()
