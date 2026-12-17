"""Protokol birim testleri: python3 -m pytest testler/ -v"""

import math

import pytest

import protokol as p


def ornek_paket(**degistir):
    alanlar = dict(sira_no=42, zaman_ms=123456, ax=0.01, ay=-0.02, az=1.0,
                   gx=0.5, gy=-0.3, gz=0.1, roll=-1.1, pitch=-0.6, sicaklik=31.0,
                   v5=5.0, v3v3=3.3, akim=72.0, durum=p.DURUM_SENSOR_OK)
    alanlar.update(degistir)
    return p.Telemetri(**alanlar)


def test_crc_bilinen_deger():
    # CRC-16/CCITT-FALSE için standart kontrol değeri
    assert p.crc16_ccitt(b"123456789") == 0x29B1


def test_paket_boyu():
    assert len(ornek_paket().kodla()) == p.PAKET_BOYU == 62


def test_kodla_coz_ayni_veriyi_verir():
    t = ornek_paket()
    geri = p.coz(t.kodla())
    assert geri.sira_no == 42 and geri.zaman_ms == 123456 and geri.durum == t.durum
    for alan in ("ax", "ay", "az", "v3v3", "akim"):
        assert math.isclose(getattr(geri, alan), getattr(t, alan), rel_tol=1e-6)


def test_bozuk_bayt_crc_ile_yakalanir():
    b = bytearray(ornek_paket().kodla())
    b[20] ^= 0x01                      # tek bir bit bozuldu
    with pytest.raises(p.PaketHatasi, match="CRC"):
        p.coz(bytes(b))


def test_eksik_paket_reddedilir():
    with pytest.raises(p.PaketHatasi, match="boy"):
        p.coz(ornek_paket().kodla()[:-1])


def test_sira_no_65535_sonra_sifira_doner():
    assert p.coz(ornek_paket(sira_no=65536).kodla()).sira_no == 0


def test_yatay_kartta_egim_sifir():
    roll, pitch = p.egim_acilari(0.0, 0.0, 1.0)
    assert abs(roll) < 1e-9 and abs(pitch) < 1e-9
