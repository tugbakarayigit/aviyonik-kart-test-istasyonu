"""Kayıtlı JSON test sonuçlarından PDF rapor üretir (testi yeniden çalıştırmadan).

Kullanım:
  python3 kod/rapor_olustur.py kayitlar/IMU-2026-0001_20261218_101530.json
  python3 kod/rapor_olustur.py --hepsi          # kayitlar/ içindeki bütün JSON'lar
  python3 kod/rapor_olustur.py --hepsi --csv    # üretim özetini (CSV) baştan oluştur
"""

import argparse
from pathlib import Path

from istasyon import kayit
from istasyon.pdf_rapor import pdf_olustur


def main():
    ap = argparse.ArgumentParser(description="JSON kayıttan PDF test raporu üret")
    ap.add_argument("dosyalar", nargs="*", type=Path)
    ap.add_argument("--hepsi", action="store_true", help="kayitlar/ klasöründeki bütün kayıtlar")
    ap.add_argument("--csv", action="store_true", help="uretim_ozeti.csv dosyasını baştan oluştur")
    args = ap.parse_args()

    dosyalar = sorted(kayit.KAYIT_KLASORU.glob("*.json")) if args.hepsi else args.dosyalar
    if not dosyalar:
        ap.error("en az bir JSON dosyası verin ya da --hepsi kullanın")
    if args.csv and kayit.OZET_CSV.exists():
        kayit.OZET_CSV.unlink()

    for yol in dosyalar:
        veri = kayit.json_oku(yol)
        pdf = pdf_olustur(veri, kayit.RAPOR_KLASORU / f"{kayit.dosya_adi(veri)}.pdf")
        if args.csv:
            kayit.csv_ekle(kayit.ozet_satiri(veri, yol.resolve(), pdf))
        print(f"{veri['genel_sonuc']:<6} {veri['seri_no']:<15} -> {pdf.relative_to(kayit.KOK)}")


if __name__ == "__main__":
    main()
