"""Test motoru birim testleri: ağ ya da sanal kart olmadan, sahte donanım ve sahte testlerle.

Burada test edilen motorun KURALLARIdır: sıra, kritik test durdurması, ATLANDI / UYGULANMADI,
ölçüm hatası, sınır değerlendirmesi ve genel sonuç.
"""

import pytest

from istasyon.donanim import OlcumHatasi
from istasyon.motor import ATLANDI, GECTI, KALDI, UYGULANMADI, TestMotoru, degerlendir, rapor_sozluk
from istasyon.testler import Olcum, TestTanimi


class SahteGuc:
    def __init__(self):
        self.kapatildi = 0

    def ac(self, *a):
        pass

    def kapat(self):
        self.kapatildi += 1

    def akim_olc(self):
        return 70.0


class SahteIstasyon:
    def __init__(self, ortam="sanal"):
        self.ortam = ortam
        self.guc = SahteGuc()
        self.dut = self.multimetre = None

    @property
    def sanal(self):
        return self.ortam == "sanal"


def sahte_test(test_id, deger, alt=None, ust=None, kritik=False, ortam="S/F", hata=False):
    """Sabit bir değer ölçen (ya da ölçüm hatası veren) sahte test."""
    def olc(b):
        if hata:
            raise OlcumHatasi("cihaz yanıt vermedi")
        return Olcum(deger)
    return TestTanimi(test_id, f"Test {test_id}", "Grup", "TP1", alt, ust, "V", kritik, ortam, olc,
                      neden=lambda o: f"{test_id} sınır dışı")


def calistir(testler, ortam="sanal"):
    ist = SahteIstasyon(ortam)
    rapor = TestMotoru(ist, "operatör", 0.1, testler=testler).calistir()
    return rapor, {s.id: s for s in rapor.sonuclar}, ist


def test_hepsi_gecerse_genel_sonuc_gecti():
    rapor, s, _ = calistir([sahte_test("A", 3.3, 3.2, 3.4), sahte_test("B", 5.0, 4.75, 5.25)])
    assert rapor.genel_sonuc == GECTI and s["A"].sonuc == s["B"].sonuc == GECTI


def test_testler_verilen_sirayla_calisir():
    sira = []
    testler = [sahte_test(x, 1.0, 0, 2) for x in ("C", "A", "B")]
    TestMotoru(SahteIstasyon(), testler=testler).calistir(basladi=lambda i, n, t: sira.append(t.id))
    assert sira == ["C", "A", "B"]


def test_kritik_test_kalinca_sonrakiler_atlanir_ve_guc_kesilir():
    rapor, s, ist = calistir([
        sahte_test("A", 1.0, 0, 2),
        sahte_test("SHT", 0.3, alt=100, kritik=True),          # kısa devre
        sahte_test("B", 1.0, 0, 2),
        sahte_test("C", 1.0, 0, 2),
    ])
    assert s["A"].sonuc == GECTI and s["SHT"].sonuc == KALDI
    assert s["B"].sonuc == s["C"].sonuc == ATLANDI
    assert "SHT" in s["B"].neden
    assert ist.guc.kapatildi == 1
    assert rapor.genel_sonuc == KALDI and "SHT" in rapor.durdurma_nedeni


def test_kritik_olmayan_test_kalinca_devam_edilir():
    rapor, s, ist = calistir([sahte_test("A", 9.0, 0, 2), sahte_test("B", 1.0, 0, 2)])
    assert s["A"].sonuc == KALDI and s["B"].sonuc == GECTI
    assert s["A"].neden == "A sınır dışı"
    assert ist.guc.kapatildi == 0 and rapor.durdurma_nedeni == ""


def test_fiziksel_test_sanal_ortamda_uygulanmaz_ve_sonucu_bozmaz():
    rapor, s, _ = calistir([sahte_test("OSC", 0.0, ust=50, ortam="F"), sahte_test("A", 1.0, 0, 2)])
    assert s["OSC"].sonuc == UYGULANMADI
    assert rapor.genel_sonuc == GECTI


def test_fiziksel_test_fiziksel_ortamda_uygulanir():
    _, s, _ = calistir([sahte_test("OSC", 10.0, ust=50, ortam="F")], ortam="fiziksel")
    assert s["OSC"].sonuc == GECTI


def test_olcum_hatasi_kaldi_ve_aciklayici_neden_verir():
    _, s, _ = calistir([sahte_test("A", None, 0, 2, hata=True)])
    assert s["A"].sonuc == KALDI
    assert "Ölçüm yapılamadı" in s["A"].neden and "cihaz yanıt vermedi" in s["A"].neden


@pytest.mark.parametrize("deger, beklenen", [
    (3.20, True), (3.40, True),          # sınırlar dahil
    (3.199, False), (3.401, False),
    (float("nan"), False), (None, False),
    ([3.3, 3.25], True), ([3.3, 3.5], False),   # çok eksenli: hepsi içeride olmalı
])
def test_sinir_degerlendirmesi(deger, beklenen):
    t = sahte_test("PWR", None, 3.20, 3.40)
    assert degerlendir(t, Olcum(deger)) is beklenen


def test_tek_tarafli_sinirlar():
    assert degerlendir(sahte_test("S", None, alt=100), Olcum(100.0))
    assert not degerlendir(sahte_test("S", None, alt=100), Olcum(0.35))
    assert degerlendir(sahte_test("U", None, ust=1.0), Olcum(0.0))


def test_olcum_kendi_kararini_verebilir():
    # ör. WHOAMI = 0x68 kontrolü: sınır yok, kararı ölçüm fonksiyonu verir
    assert degerlendir(sahte_test("W", None), Olcum("0x68", gecti=True))
    assert not degerlendir(sahte_test("W", None), Olcum("0x00", gecti=False))


def test_rapor_json_icin_temizlenir():
    rapor, _, _ = calistir([sahte_test("A", float("nan"), 0, 2)])
    d = rapor_sozluk(rapor)
    assert d["sonuclar"][0]["olculen"] is None            # NaN JSON'a yazılamaz
    assert d["sayim"][KALDI] == 1 and d["genel_sonuc"] == KALDI
