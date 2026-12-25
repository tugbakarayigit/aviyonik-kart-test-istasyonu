"""HIL ortamı uçtan uca testi: gerçek kart yerine sahte bir seri cihaz (pty) kullanılır.

Sahte cihaz ESP32 firmware'inin (firmware/src/main.cpp) seri protokolünü taklit eder:
62 baytlık ikili telemetri + JSON satırları aynı hatta. Böylece SeriDUTBaglantisi, elle ölçüm
akışı ve ATP Rev C kuralları gerçek donanım olmadan sınanır.
"""

import json
import math
import os
import pty
import random
import threading
import time
import tty

import pytest

serial = pytest.importorskip("serial")

import protokol as p
from istasyon.donanim import istasyon_olustur
from istasyon.motor import GECTI, KALDI, UYGULANMADI, TestMotoru


class SahteESP32:
    """port: sabit bir sembolik bağlantı. USB çıkarılıp takılınca yeni bir pty açılır ve bağlantı ona çevrilir
    (gerçekte Linux'un kartı /dev/ttyUSB0 yerine yeni bir adla tanıması gibi)."""

    def __init__(self, i2c_kopuk=False, tmp_path=None):
        import tempfile
        self.port = os.path.join(tmp_path or tempfile.mkdtemp(), "ttyUSB_sahte")
        self.i2c_kopuk = i2c_kopuk
        self.led = False
        self.seri = "IMU-2026-0101"
        self.cikarma_sayisi = 0
        self._tak()

    def _tak(self):
        self.ana, self.yan = pty.openpty()
        tty.setraw(self.yan)
        if os.path.lexists(self.port):
            os.remove(self.port)
        os.symlink(os.ttyname(self.yan), self.port)
        self.sira = 0
        self._calisiyor = True
        self._tampon = b""
        threading.Thread(target=self._dongu, daemon=True).start()

    def cikar(self):
        self.cikarma_sayisi += 1
        self._calisiyor = False
        time.sleep(0.15)
        os.remove(self.port)
        os.close(self.ana)
        os.close(self.yan)

    def tak(self):
        self._tak()

    def _yaz(self, b):
        try:
            os.write(self.ana, b)
        except OSError:
            pass

    def _yanit(self, nesne):
        self._yaz((json.dumps(nesne) + "\n").encode())

    def _paket(self):
        if self.i2c_kopuk:
            sens = [math.nan] * 9
            durum = p.DURUM_I2C_HATA
        else:
            ax, ay, az = (random.gauss(0, 0.003), random.gauss(0, 0.003), 1.0 + random.gauss(0, 0.003))
            r, pt = p.egim_acilari(ax, ay, az)
            sens = [ax, ay, az, *(random.gauss(0, 0.05) for _ in range(3)), r, pt, 24.0]
            durum = p.DURUM_SENSOR_OK
        if self.led:
            durum |= p.DURUM_LED
        t = p.Telemetri(self.sira, self.sira * 100, *sens, math.nan, 3.29, math.nan, durum)
        self.sira = (self.sira + 1) & 0xFFFF
        self._yaz(t.kodla())

    def _komut(self, k):
        k = k.strip().upper().split()
        if not k:
            return
        ad = k[0]
        if ad == "PING":
            self._yanit({"komut": ad, "durum": "OK"})
        elif ad == "KIMLIK":
            self._yanit({"komut": ad, "durum": "OK", "model": "IMU-01", "seri_no": self.seri, "firmware": "1.1.0-hil"})
        elif ad == "WHOAMI":
            self._yanit({"komut": ad, "durum": "HATA", "hata": "I2C_NACK"} if self.i2c_kopuk
                        else {"komut": ad, "durum": "OK", "deger": "0x70", "sensor": "MPU-6500"})
        elif ad == "SELFTEST":
            self._yanit({"komut": ad, "durum": "OK", "sensor": "MPU-6500",
                         "sapma_yuzde": {"ax": 12.0, "ay": -30.0, "az": 8.0, "gx": 5.0, "gy": 3.0, "gz": -4.0}})
        elif ad in ("LED_ON", "LED_OFF"):
            self.led = ad == "LED_ON"
            self._yanit({"komut": ad, "durum": "OK", "led": self.led})
        elif ad == "RESET":
            self._yanit({"komut": ad, "durum": "OK"})
            time.sleep(0.3)                                   # yeniden açılış
            self._yaz(b"ets Jun  8 2016 00:22:57\r\nrst:0xc\r\n")
            self.sira, self.led = 0, False
            self._yanit({"olay": "ACILIS", "model": "IMU-01"})
        else:
            self._yanit({"komut": ad, "durum": "HATA", "hata": "DESTEKLENMIYOR"})

    def _dongu(self):
        import select
        sonraki = time.monotonic()
        ana = self.ana
        while self._calisiyor:
            try:
                hazir, _, _ = select.select([ana], [], [], max(0, sonraki - time.monotonic()))
            except (OSError, ValueError):
                return
            if not self._calisiyor:
                return
            if hazir:
                try:
                    self._tampon += os.read(ana, 256)
                except OSError:
                    continue
                while b"\n" in self._tampon:
                    satir, self._tampon = self._tampon.split(b"\n", 1)
                    self._komut(satir.decode())
            if time.monotonic() >= sonraki:
                self._paket()
                sonraki += 0.1

    def kapat(self):
        self._calisiyor = False


def operator(esp):
    """Multimetreyle ölçen operatörü taklit eder; akım ölçer olmadığı için akımı boş bırakır."""
    istekler = []

    def sor(mesaj):
        istekler.append(mesaj)
        if "ÇIKARIN" in mesaj:
            esp.cikar()
            return ""
        if "takın" in mesaj:
            esp.tak()
            return ""
        if "TP2 gerilimini" in mesaj and not any("TP2 gerilimini" in m for m in istekler[:-1]):
            time.sleep(5.5)                   # operatör multimetreyle ölçerken zaman geçer
        if "direnc" in mesaj.lower() or "Ω" in mesaj:
            return "4700"
        if "mA" in mesaj:
            return ""
        if "TP1 " in mesaj:
            return "5,02"
        if "TP6 " in mesaj:
            return "2,05" if esp.led else "0,01"
        if "girin" in mesaj:
            return "3,28"
        return ""
    return sor, istekler


@pytest.mark.yavas
def test_hil_saglam_kart_gecer():
    esp = SahteESP32()
    sor, istekler = operator(esp)
    ist = istasyon_olustur("hil", port=esp.port, sor=sor)
    try:
        r = TestMotoru(ist, "test", yakalama_suresi=3.0, beklenen_seri="IMU-2026-0101").calistir()
    finally:
        ist.kapat()
        esp.kapat()
    sonuc = {s.id: s for s in r.sonuclar}
    kalan = {k: (s.olculen_metin, s.neden) for k, s in sonuc.items() if s.sonuc == KALDI}
    assert kalan == {}
    assert r.genel_sonuc == GECTI and r.ortam == "hil" and r.atp_rev == "C"
    assert sonuc["PWR-01"].sonuc == UYGULANMADI            # akım ölçer yok
    assert sonuc["SNS-01"].olculen == "0x70" and "MPU-6500" in sonuc["SNS-01"].detay
    assert sonuc["SNS-02"].sonuc == GECTI                   # %30 sapma: 6500 sınırı %50
    assert sonuc["COM-01"].olculen < 2.0                    # RESET sonrası ilk paket
    assert sonuc["COM-08"].olculen < 20                     # okuyucu yanıtı beklemeden iletmeli
    assert esp.cikarma_sayisi == 1 and any("takın" in m for m in istekler)   # gerçek çıkar/tak, yeni pty


@pytest.mark.yavas
def test_hil_i2c_kopuk_kaldi_ve_neden_dogru():
    esp = SahteESP32(i2c_kopuk=True)
    sor, _ = operator(esp)
    ist = istasyon_olustur("hil", port=esp.port, sor=sor)
    try:
        r = TestMotoru(ist, "test", yakalama_suresi=2.0, beklenen_seri="IMU-2026-0101").calistir()
    finally:
        ist.kapat()
        esp.kapat()
    sonuc = {s.id: s for s in r.sonuclar}
    assert r.genel_sonuc == KALDI
    assert sonuc["SNS-01"].sonuc == KALDI and "NACK" in sonuc["SNS-01"].neden
    assert r.durdurma_nedeni.startswith("SNS-01")
