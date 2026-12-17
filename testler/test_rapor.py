"""Kayıt (JSON/CSV) ve PDF rapor testleri."""

import csv

from istasyon import kayit
from istasyon.analiz import analiz_et, telemetri_ozeti
from istasyon.pdf_rapor import pdf_olustur
from test_analiz import akis


def ornek_kayit(genel="GEÇTİ", telemetri=True):
    a = analiz_et(akis(100, kayip={10, 11}, bozuk={30}), 10.0, baslangic=0.0)
    return {
        "model": "IMU-01", "seri_no": "IMU-2026-0042", "firmware": "1.0.0", "ortam": "sanal",
        "operator": "Test", "atp_rev": "B", "yazilim": "0.7.0",
        "baslangic": "2026-12-18T10:00:00+03:00", "bitis": "2026-12-18T10:00:40+03:00", "sure_s": 40.0,
        "genel_sonuc": genel, "durdurma_nedeni": "",
        "sayim": {"GEÇTİ": 1, "KALDI": 1, "ATLANDI": 0, "UYGULANMADI": 0},
        "sonuclar": [
            {"id": "PWR-03", "ad": "Regülatör çıkışı", "grup": "Güç", "tp": "TP2", "kriter": "3,20 – 3,40 V",
             "birim": "V", "kritik": True, "olculen": 3.3, "olculen_metin": "3,30", "sonuc": "GEÇTİ",
             "neden": "", "detay": "", "sure_s": 0.01},
            {"id": "COM-06", "ad": "Paket kaybı", "grup": "Haberleşme", "tp": "—", "kriter": "≤ 1,0 %",
             "birim": "%", "kritik": False, "olculen": 2.0, "olculen_metin": "2,0", "sonuc": "KALDI",
             "neden": "Paket kaybı %2,0", "detay": "", "sure_s": 0.01},
        ],
        "telemetri": telemetri_ozeti(a) if telemetri else None,
    }


def test_telemetri_ozeti_kayip_ve_bozugu_tasir():
    t = ornek_kayit()["telemetri"]
    assert len(t["paket"]) == 97 and len(t["bozuk"]) == 1


def test_json_ve_csv(tmp_path):
    k = ornek_kayit()
    j = kayit.json_kaydet(k, tmp_path)
    assert kayit.json_oku(j)["seri_no"] == "IMU-2026-0042"
    csv_yolu = tmp_path / "ozet.csv"
    kayit.csv_ekle(kayit.ozet_satiri(k), csv_yolu)
    kayit.csv_ekle(kayit.ozet_satiri(ornek_kayit("KALDI")), csv_yolu)
    satirlar = list(csv.DictReader(csv_yolu.open(encoding="utf-8")))
    assert len(satirlar) == 2 and satirlar[0]["v3v3_V"] == "3.3" and satirlar[1]["kalan_testler"] == "COM-06"


def test_pdf_olusur(tmp_path):
    for i, k in enumerate((ornek_kayit(), ornek_kayit("KALDI", telemetri=False))):
        yol = pdf_olustur(k, tmp_path / f"rapor{i}.pdf")
        assert yol.read_bytes()[:4] == b"%PDF" and yol.stat().st_size > 20_000
