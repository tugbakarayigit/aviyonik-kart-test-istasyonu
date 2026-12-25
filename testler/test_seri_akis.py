"""Seri akış çözücüsü birim testleri: ikili paket + JSON satırları + çöp baytların ayrılması."""

import json
import math

import protokol as p
from istasyon.seri_akis import SeriAkisCozucu


def paket(sira, az=1.0):
    return p.Telemetri(sira, sira * 100, 0.0, 0.0, az, 0, 0, 0, 0, 0, 25.0,
                       math.nan, 3.3, math.nan, p.DURUM_SENSOR_OK).kodla()


def satir(nesne):
    return (json.dumps(nesne) + "\n").encode()


def hepsini_cozu(veri, parca=1):
    c = SeriAkisCozucu()
    cikti = []
    for i in range(0, len(veri), parca):
        cikti += list(c.besle(veri[i:i + parca]))
    return c, cikti


def test_karisik_akis_her_parca_boyunda_ayrilir():
    rom = b"ets Jun  8 2016 00:22:57\r\nrst:0xc (SW_CPU_RESET)\r\n\x00\xff"
    veri = (rom + satir({"olay": "ACILIS"}) + paket(0) + paket(1)
            + satir({"komut": "PING", "durum": "OK"}) + paket(2))
    for parca in (1, 3, 7, 62, 1000):
        c, cikti = hepsini_cozu(veri, parca)
        turler = [t for t, _ in cikti]
        assert turler == ["json", "paket", "paket", "json", "paket"], parca
        assert [p.coz(o).sira_no for t, o in cikti if t == "paket"] == [0, 1, 2]
        assert cikti[3][1] == {"komut": "PING", "durum": "OK"}
        assert c.atlanan == len(rom) and c.crc_hatali == 0


def test_bozuk_paket_kaybolmaz_crc_hatasi_olarak_iletilir():
    bozuk = bytearray(paket(1))
    bozuk[20] ^= 0xFF
    c, cikti = hepsini_cozu(paket(0) + bytes(bozuk) + paket(2), 5)
    assert [t for t, _ in cikti] == ["paket"] * 3
    assert c.crc_hatali == 1
    assert cikti[1][1] == bytes(bozuk)        # istasyon analizi COM-05'te CRC hatası sayar


def test_cop_icindeki_sahte_baslik_atlanir():
    cop = b"\x5a\xa5" + b"\x00" * 70          # başlığa benziyor ama paket değil
    c, cikti = hepsini_cozu(cop + paket(7), 4)
    assert [p.coz(o).sira_no for t, o in cikti if t == "paket"] == [7]


def test_gecersiz_json_satiri_atlanir():
    c, cikti = hepsini_cozu(b"{bu json degil}\n" + satir({"komut": "WHOAMI", "deger": "0x70"}))
    assert cikti == [("json", {"komut": "WHOAMI", "deger": "0x70"})]
