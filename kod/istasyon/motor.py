"""Test motoru: ATP testlerini sırayla çalıştırır ve her birini değerlendirir.

Kurallar (ATP Bölüm 4):
  * Testler tablodaki sırayla uygulanır.
  * Kritik bir test KALDI ise sonraki bütün testler ATLANDI olarak işaretlenir ve güç kesilir.
  * Sadece fiziksel ortamda yapılabilen testler sanal testte UYGULANMADI olarak işaretlenir.
"""

import math
import time
from dataclasses import dataclass, field
from datetime import datetime

from . import analiz as analiz_modulu
from .donanim import Istasyon, OlcumHatasi, OlcumYapilmadi
from .testler import ATP_REVIZYON, TESTLER, Olcum, TestTanimi, gecerli_mi, sayi

GECTI, KALDI, ATLANDI, UYGULANMADI = "GEÇTİ", "KALDI", "ATLANDI", "UYGULANMADI"
YAZILIM_SURUMU = "0.9.0"


@dataclass
class TestSonucu:
    __test__ = False                 # pytest bunu test sınıfı sanmasın
    id: str
    ad: str
    grup: str
    tp: str
    kriter: str
    birim: str
    kritik: bool
    sonuc: str
    olculen: object = None
    olculen_metin: str = "—"
    neden: str = ""
    detay: str = ""
    sure_s: float = 0.0


@dataclass
class Rapor:
    seri_no: str
    ortam: str
    operator: str
    atp_rev: str = ATP_REVIZYON
    yazilim: str = YAZILIM_SURUMU
    baslangic: str = ""
    bitis: str = ""
    sonuclar: list = field(default_factory=list)
    genel_sonuc: str = ""
    durdurma_nedeni: str = ""
    model: str = "IMU-01"
    firmware: str | None = None
    sure_s: float = 0.0
    telemetri: dict | None = None

    def sayim(self):
        return {s: sum(1 for r in self.sonuclar if r.sonuc == s)
                for s in (GECTI, KALDI, ATLANDI, UYGULANMADI)}


class Baglam:
    """Testlerin paylaştığı durum: donanım, seri no, telemetri kaydı."""

    def __init__(self, ist: Istasyon, yakalama_suresi: float, bilgi, beklenen_seri=None):
        self.ist = ist
        self.yakalama_suresi = yakalama_suresi
        self.bilgi = bilgi
        self.beklenen_seri = beklenen_seri or None          # kartın etiketindeki / girilen seri no
        self.seri_no = self.beklenen_seri or "BILINMIYOR"
        self.firmware = None
        self.guc_acilis = None
        self.son_whoami_hata = None
        self.sensor = None
        self._analiz = None

    def analiz(self):
        """Telemetriyi bir kez kaydeder; sonraki testler aynı kaydı kullanır."""
        if self._analiz is None:
            self.bilgi(f"{self.yakalama_suresi:.0f} s boyunca telemetri dinleniyor...")
            self.ist.dut.telemetri_temizle()
            t0 = time.monotonic()
            paketler = self.ist.dut.telemetri_topla(self.yakalama_suresi)
            self._analiz = analiz_modulu.analiz_et(paketler, time.monotonic() - t0, baslangic=t0)
        return self._analiz


def degerlendir(t: TestTanimi, o: Olcum) -> bool:
    if o.gecti is not None:
        return o.gecti
    degerler = o.deger if isinstance(o.deger, (list, tuple)) else [o.deger]
    if not degerler or not all(gecerli_mi(v) for v in degerler):
        return False
    return all((t.alt is None or v >= t.alt) and (t.ust is None or v <= t.ust) for v in degerler)


class TestMotoru:
    __test__ = False                 # pytest bunu test sınıfı sanmasın
    def __init__(self, ist: Istasyon, operator="—", yakalama_suresi=30.0, testler=TESTLER,
                 beklenen_seri=None):
        self.ist = ist
        self.beklenen_seri = beklenen_seri
        self.operator = operator
        self.yakalama_suresi = yakalama_suresi
        self.testler = testler

    def calistir(self, ilerleme=None, bilgi=None, basladi=None) -> Rapor:
        """Geri çağırmalar (ekran / arayüz için):
        basladi(sira, toplam, test_tanimi) her test başlarken, ilerleme(sira, toplam, sonuc) her testten
        sonra, bilgi(mesaj) uzun süren adımlarda çağrılır."""
        ilerleme = ilerleme or (lambda *a: None)
        basladi = basladi or (lambda *a: None)
        bilgi = bilgi or (lambda m: None)
        b = Baglam(self.ist, self.yakalama_suresi, bilgi, self.beklenen_seri)
        rapor = Rapor(seri_no=b.seri_no, ortam=self.ist.ortam, operator=self.operator,
                      baslangic=datetime.now().astimezone().isoformat(timespec="seconds"))
        durduran = None
        t_bas = time.monotonic()

        for sira, t in enumerate(self.testler, 1):
            s = TestSonucu(t.id, t.ad, t.grup, t.tp, t.kriter(), t.birim, t.kritik, sonuc=GECTI)
            bas = time.monotonic()
            basladi(sira, len(self.testler), t)

            if durduran is not None:
                s.sonuc = ATLANDI
                s.neden = f"Kritik test {durduran} KALDI; güvenlik için uygulanmadı."
            elif t.olc is None or (t.ortam == "F" and self.ist.sanal):
                s.sonuc = UYGULANMADI
                s.neden = "Sadece fiziksel test ortamında uygulanır."
            else:
                olcum_hatasi = None
                try:
                    o = t.olc(b)
                except OlcumYapilmadi as e:
                    s.sonuc = UYGULANMADI
                    s.neden = f"Ölçüm yapılmadı ({e})."
                    s.sure_s = time.monotonic() - bas
                    rapor.sonuclar.append(s)
                    ilerleme(sira, len(self.testler), s)
                    continue
                except OlcumHatasi as e:
                    olcum_hatasi = str(e)
                    o = Olcum(None, gecti=False, detay=olcum_hatasi)
                s.olculen = o.deger
                s.olculen_metin = sayi(o.deger, t.basamak)
                s.detay = o.detay
                if degerlendir(t, o):
                    s.sonuc = GECTI
                else:
                    s.sonuc = KALDI
                    if olcum_hatasi:
                        s.neden = (f"Ölçüm yapılamadı ({olcum_hatasi}). Ölçü aletlerinin ve kartın "
                                   "bağlantısını kontrol et; sanal testte sanal kartın çalıştığından emin ol.")
                    else:
                        s.neden = t.neden(o) if t.neden else "Ölçülen değer sınırların dışında."
                    if t.kritik:
                        durduran = t.id
                        rapor.durdurma_nedeni = f"{t.id} ({t.ad}) KALDI"
                        try:
                            self.ist.guc.kapat()      # kritik hatada güç hemen kesilir
                        except NotImplementedError:
                            pass

            s.sure_s = time.monotonic() - bas
            rapor.sonuclar.append(s)
            ilerleme(sira, len(self.testler), s)

        rapor.seri_no = b.seri_no
        rapor.firmware = b.firmware
        rapor.sure_s = time.monotonic() - t_bas
        if b._analiz is not None:
            rapor.telemetri = analiz_modulu.telemetri_ozeti(b._analiz)
        rapor.bitis = datetime.now().astimezone().isoformat(timespec="seconds")
        rapor.genel_sonuc = KALDI if any(r.sonuc in (KALDI, ATLANDI) for r in rapor.sonuclar) else GECTI
        return rapor


def rapor_sozluk(r: Rapor) -> dict:
    """JSON kaydı için düz sözlük (NaN değerler None olur)."""
    def temiz(v):
        if isinstance(v, float) and math.isnan(v):
            return None
        if isinstance(v, (list, tuple)):
            return [temiz(x) for x in v]
        return v
    return {
        "model": r.model, "seri_no": r.seri_no, "firmware": r.firmware,
        "ortam": r.ortam, "operator": r.operator,
        "atp_rev": r.atp_rev, "yazilim": r.yazilim,
        "baslangic": r.baslangic, "bitis": r.bitis, "sure_s": round(r.sure_s, 1),
        "genel_sonuc": r.genel_sonuc, "durdurma_nedeni": r.durdurma_nedeni,
        "sayim": r.sayim(),
        "sonuclar": [{
            "id": s.id, "ad": s.ad, "grup": s.grup, "tp": s.tp, "kriter": s.kriter,
            "birim": s.birim, "kritik": s.kritik, "olculen": temiz(s.olculen),
            "olculen_metin": s.olculen_metin,
            "sonuc": s.sonuc, "neden": s.neden, "detay": s.detay, "sure_s": round(s.sure_s, 3),
        } for s in r.sonuclar],
        "telemetri": r.telemetri,
    }
