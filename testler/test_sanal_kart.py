"""Sanal kartın arıza modelleri ve uçtan uca (gerçek UDP ile) test istasyonu testleri."""

import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

import protokol as p
from sanal_dut import KartModeli

KOD = Path(__file__).resolve().parents[1] / "kod"


# ---- Kart modeli: arızalar doğru fiziksel belirtiyi veriyor mu? --------------------
def kart(ariza, mod="sabit"):
    return KartModeli("IMU-2026-0001", ariza, mod)


def test_saglam_kart_degerleri():
    k = kart(0)
    assert 3.2 < k.gerilim_3v3() < 3.4 and k.tp_direnc("TP2") > 100 and k.whoami() == (0x68, None)
    ivme, _, _, durum = k.sensor_oku()
    assert abs(ivme[2] - 1.0) < 0.05 and durum & p.DURUM_SENSOR_OK


def test_kisa_devre_kart_calismaz_direnc_dusuk():
    k = kart(1)
    assert not k.kart_calisiyor() and k.tp_direnc("TP2") < 1 and k.akim() >= 299


def test_dusuk_besleme():
    assert abs(kart(2).gerilim_3v3() - 2.8) < 0.05


def test_sda_kopuk_sensor_yanit_vermez():
    k = kart(3)
    assert k.whoami() == (None, "I2C_NACK")
    assert k.sensor_oku()[3] == p.DURUM_I2C_HATA


def test_donmus_sensor_hep_ayni_ornek():
    k = kart(4, "sabit")
    assert k.sensor_oku()[:3] == k.sensor_oku()[:3]


def test_sacma_sensor_degeri():
    ivme, gyro, sicaklik, _ = kart(4, "sacma").sensor_oku()
    assert ivme[2] < 0 and abs(gyro[0]) > 20 and sicaklik < 15


# ---- Uçtan uca: gerçek sanal kart süreci + gerçek UDP ------------------------------------
def bos_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def sanal_kart():
    """Rastgele boş portlarda bir sanal kart açar; testten sonra kapatır."""
    acilanlar = []

    def ac(*args):
        komut, tele = bos_port(), bos_port()
        surec = subprocess.Popen([sys.executable, str(KOD / "sanal_dut.py"), "--sessiz", "--tohum", "7",
                                  "--komut-port", str(komut), "--tele-port", str(tele), *args],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        acilanlar.append(surec)
        time.sleep(0.8)
        return komut, tele

    yield ac
    for s in acilanlar:
        s.terminate()
        s.wait(timeout=3)


def istasyonla_test(komut, tele, seri="IMU-2026-0001"):
    from istasyon.donanim import istasyon_olustur
    from istasyon.motor import TestMotoru
    ist = istasyon_olustur("sanal", "127.0.0.1", komut, tele)
    try:
        return TestMotoru(ist, "pytest", 3.0, beklenen_seri=seri).calistir()
    finally:
        ist.kapat()


@pytest.mark.yavas
def test_uctan_uca_saglam_kart_gecer(sanal_kart):
    rapor = istasyonla_test(*sanal_kart())
    assert rapor.genel_sonuc == "GEÇTİ", [(s.id, s.neden) for s in rapor.sonuclar if s.sonuc == "KALDI"]
    assert rapor.telemetri is not None and len(rapor.telemetri["paket"]) > 20


@pytest.mark.yavas
def test_uctan_uca_kisa_devre_durdurur(sanal_kart):
    rapor = istasyonla_test(*sanal_kart("--ariza", "1"))
    sonuc = {s.id: s.sonuc for s in rapor.sonuclar}
    assert sonuc["SHT-02"] == "KALDI" and sonuc["PWR-01"] == "ATLANDI" and sonuc["FNC-03"] == "ATLANDI"


@pytest.mark.yavas
def test_uctan_uca_yanlis_seri_no_yakalanir(sanal_kart):
    rapor = istasyonla_test(*sanal_kart(), seri="IMU-2026-0099")
    com02 = next(s for s in rapor.sonuclar if s.id == "COM-02")
    assert com02.sonuc == "KALDI" and "eşleşmiyor" in com02.neden
