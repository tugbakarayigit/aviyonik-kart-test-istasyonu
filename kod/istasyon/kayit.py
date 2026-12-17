"""Test kayıtları: her çalıştırma için bir JSON dosyası ve bütün kartların CSV özeti."""

import csv
import json
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
KAYIT_KLASORU = KOK / "kayitlar"
RAPOR_KLASORU = KOK / "raporlar"
OZET_CSV = KAYIT_KLASORU / "uretim_ozeti.csv"

OZET_SUTUNLARI = [
    "tarih", "seri_no", "model", "firmware", "operator", "ortam", "atp_rev",
    "genel_sonuc", "gecti", "kaldi", "atlandi", "uygulanmadi",
    "kalan_testler", "durdurma_nedeni",
    "v5_V", "v3v3_V", "akim_mA", "paket_hizi_Hz", "crc_yuzde", "kayip_yuzde", "ivme_z_g",
    "sure_s", "json_dosyasi", "pdf_dosyasi",
]


def dosya_adi(kayit: dict) -> str:
    """ör. IMU-2026-0001_20261218_101530"""
    zaman = datetime.fromisoformat(kayit["baslangic"]).strftime("%Y%m%d_%H%M%S")
    return f"{kayit['seri_no']}_{zaman}"


def json_kaydet(kayit: dict, klasor: Path = KAYIT_KLASORU) -> Path:
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / f"{dosya_adi(kayit)}.json"
    yol.write_text(json.dumps(kayit, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


def json_oku(yol) -> dict:
    return json.loads(Path(yol).read_text(encoding="utf-8"))


def _olculen(kayit, test_id, indeks=None):
    for s in kayit["sonuclar"]:
        if s["id"] == test_id and s["sonuc"] in ("GEÇTİ", "KALDI"):
            v = s["olculen"]
            if isinstance(v, list) and indeks is not None:
                v = v[indeks]
            return round(v, 4) if isinstance(v, (int, float)) else v
    return ""


def ozet_satiri(kayit: dict, json_yolu: Path | None = None, pdf_yolu: Path | None = None) -> dict:
    sayim = kayit.get("sayim", {})
    return {
        "tarih": kayit["baslangic"],
        "seri_no": kayit["seri_no"],
        "model": kayit.get("model", "IMU-01"),
        "firmware": kayit.get("firmware") or "",
        "operator": kayit["operator"],
        "ortam": kayit["ortam"],
        "atp_rev": kayit["atp_rev"],
        "genel_sonuc": kayit["genel_sonuc"],
        "gecti": sayim.get("GEÇTİ", 0),
        "kaldi": sayim.get("KALDI", 0),
        "atlandi": sayim.get("ATLANDI", 0),
        "uygulanmadi": sayim.get("UYGULANMADI", 0),
        "kalan_testler": " ".join(s["id"] for s in kayit["sonuclar"] if s["sonuc"] == "KALDI"),
        "durdurma_nedeni": kayit.get("durdurma_nedeni", ""),
        "v5_V": _olculen(kayit, "PWR-02"),
        "v3v3_V": _olculen(kayit, "PWR-03"),
        "akim_mA": _olculen(kayit, "PWR-01"),
        "paket_hizi_Hz": _olculen(kayit, "COM-03"),
        "crc_yuzde": _olculen(kayit, "COM-05"),
        "kayip_yuzde": _olculen(kayit, "COM-06"),
        "ivme_z_g": _olculen(kayit, "SNS-03"),
        "sure_s": kayit.get("sure_s", ""),
        "json_dosyasi": json_yolu.relative_to(KOK).as_posix() if json_yolu else "",
        "pdf_dosyasi": pdf_yolu.relative_to(KOK).as_posix() if pdf_yolu else "",
    }


def csv_ekle(satir: dict, yol: Path = OZET_CSV) -> Path:
    """Üretim özetine bir satır ekler; dosya yoksa başlık satırıyla oluşturur."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    yeni = not yol.exists()
    with yol.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OZET_SUTUNLARI)
        if yeni:
            w.writeheader()
        w.writerow(satir)
    return yol
