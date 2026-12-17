"""Masaüstü uygulaması başlatıcısı: sanal kartı arka planda açar, ardından operatör arayüzünü gösterir.
Arayüz kapanınca sanal kart da kapatılır. (Masaüstü simgesi bu dosyayı çalıştırır.)

Elle çalıştırmak için:  python3 kod/uygulama.py
"""

import socket
import subprocess
import sys
import time
from pathlib import Path

KOD = Path(__file__).resolve().parent
KOK = KOD.parent
LOG = KOK / "kayitlar" / "uygulama.log"
KOMUT_PORTU = 5005


def sanal_kart_calisiyor() -> bool:
    """Komut portu doluysa sanal kart zaten açıktır (ör. terminalden başlatılmış)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(("0.0.0.0", KOMUT_PORTU))
        return False
    except OSError:
        return True
    finally:
        s.close()


def main():
    sys.path.insert(0, str(KOD))
    kart = None
    LOG.parent.mkdir(exist_ok=True)
    if not sanal_kart_calisiyor():
        log = LOG.open("a", encoding="utf-8")
        kart = subprocess.Popen([sys.executable, str(KOD / "sanal_dut.py")], cwd=KOK,
                                stdout=log, stderr=subprocess.STDOUT)
        time.sleep(0.8)                       # kartın açılıp telemetriye başlaması için
    try:
        import arayuz
        return arayuz.main()
    finally:
        if kart is not None:
            kart.terminate()
            try:
                kart.wait(timeout=2)
            except subprocess.TimeoutExpired:
                kart.kill()


if __name__ == "__main__":
    sys.exit(main())
