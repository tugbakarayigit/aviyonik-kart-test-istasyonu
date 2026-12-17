"""Telemetri analizi ve değerlendirme birim testleri."""

import protokol as p
from istasyon.analiz import analiz_et
from istasyon.motor import degerlendir
from istasyon.testler import Olcum, TESTLER

TEST = {t.id: t for t in TESTLER}


def paket(sira, zaman_ms, az=1.0):
    return p.Telemetri(sira, zaman_ms, 0.0, 0.0, az, 0.1, 0.1, 0.1, 0.0, 0.0, 31.0,
                       5.0, 3.3, 72.0, p.DURUM_SENSOR_OK).kodla()


def akis(n, kayip=(), sira_atla=None, bozuk=()):
    """n paketlik sahte telemetri akışı üretir: [(varış_s, baytlar)]."""
    cikti, sira = [], 0
    for i in range(n):
        if sira_atla and i == sira_atla:
            sira += 5
        veri = paket(sira, i * 100)
        if i in bozuk:
            b = bytearray(veri)
            b[10] ^= 0xFF
            veri = bytes(b)
        if i not in kayip:
            cikti.append((i * 0.1, veri))
        sira += 1
    return cikti


def test_saglam_akis():
    a = analiz_et(akis(100), 10.0)
    assert a.crc_hatali == 0 and a.kayip == 0 and a.sira_tutarsizlik == 0
    assert abs(a.hiz_hz - 10.0) < 0.01


def test_paket_kaybi_kayip_olarak_sayilir_sira_hatasi_sayilmaz():
    a = analiz_et(akis(100, kayip={10, 20, 30, 40, 50}), 10.0)
    assert a.kayip == 5 and a.sira_tutarsizlik == 0


def test_sira_atlamasi_kayip_degil_sira_hatasidir():
    a = analiz_et(akis(100, sira_atla=50), 10.0)
    assert a.kayip == 0 and a.sira_tutarsizlik == 1


def test_bozuk_paket_crc_hatasidir_kayip_degildir():
    a = analiz_et(akis(100, bozuk={5, 6, 7}), 10.0)
    assert a.crc_hatali == 3 and a.kayip == 0 and a.sira_tutarsizlik == 0


def test_sinir_degerlendirme():
    t = TEST["PWR-03"]                                  # 3,20 – 3,40 V
    assert degerlendir(t, Olcum(3.30))
    assert not degerlendir(t, Olcum(2.80))
    assert not degerlendir(t, Olcum(None))              # ölçüm yoksa KALDI
    assert not degerlendir(TEST["SNS-04"], Olcum([1.0, 25.0, 0.0]))   # tek eksen bile dışarıdaysa KALDI


def test_kritik_testler():
    kritik = {t.id for t in TESTLER if t.kritik}
    assert {"SHT-01", "SHT-02", "PWR-03", "COM-01", "SNS-01"} <= kritik
