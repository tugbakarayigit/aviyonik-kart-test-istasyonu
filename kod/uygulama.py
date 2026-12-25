"""Masaüstü uygulaması başlatıcısı: sanal kartı arka planda açar, ardından operatör arayüzünü gösterir.
Arayüz kapanınca sanal kart da kapatılır. (Masaüstü simgesi bu dosyayı çalıştırır.)

Elle çalıştırmak için:  python3 kod/uygulama.py
Gerçek kartla (HIL):    python3 kod/uygulama.py --ortam hil --port /dev/ttyUSB0   (sanal kart açılmaz)
"""

import socket
import subprocess
import sys
import time
from pathlib import Path

KOD = Path(__file__).resolve().parent
KOK = KOD.parent
LOG = KOK / "kayitlar" / "uygulama.log"
KOMUT_PORTU, TELE_PORTU = 5005, 5006


def port_dolu(port) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(("0.0.0.0", port))
        return False
    except OSError:
        return True
    finally:
        s.close()


def sanal_kart_calisiyor() -> bool:
    """Komut portu doluysa sanal kart zaten açıktır (ör. terminalden başlatılmış)."""
    return port_dolu(KOMUT_PORTU)


def eski_istasyonlari_kapat() -> bool:
    """Telemetri portunu tutan eski bir istasyon varsa kullanıcıya sorup kapatır."""
    if not port_dolu(TELE_PORTU):
        return True
    import os
    import tkinter as tk
    from tkinter import messagebox
    kok = tk.Tk()
    kok.withdraw()
    cevap = messagebox.askyesno(
        "İstasyon zaten açık",
        "Arka planda açık kalmış bir test istasyonu ya da telemetri izleyici var.\n\n"
        "Kapatılıp yeni istasyon açılsın mı?")
    kok.destroy()
    if not cevap:
        return False
    desen = r"kod/(arayuz|uygulama|izle|test_et|sanal_dut)\.py"
    pidler = subprocess.run(["pgrep", "-f", desen], capture_output=True, text=True).stdout.split()
    for pid in pidler:
        if int(pid) != os.getpid():
            subprocess.run(["kill", pid])
    for _ in range(20):                       # portların boşalmasını bekle (en çok 2 s)
        if not port_dolu(TELE_PORTU) and not port_dolu(KOMUT_PORTU):
            break
        time.sleep(0.1)
    return True


def main():
    sys.path.insert(0, str(KOD))
    kart = None
    LOG.parent.mkdir(exist_ok=True)
    if not eski_istasyonlari_kapat():
        return 1
    hil = "hil" in sys.argv
    if not hil and not sanal_kart_calisiyor():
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
