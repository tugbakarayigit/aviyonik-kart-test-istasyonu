"""IMU-01 test istasyonu: ATP testlerini çalıştırır ve sonuçları ekrana yazar.

Kullanım (önce başka bir terminalde sanal kartı çalıştırın: python3 kod/sanal_dut.py):
  python3 kod/test_et.py
  python3 kod/test_et.py --sure 10 --operator "T. Karayiğit"
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from istasyon.donanim import OlcumHatasi, istasyon_olustur
from istasyon.motor import ATLANDI, GECTI, KALDI, UYGULANMADI, TestMotoru, rapor_sozluk

RENK = {GECTI: "\033[92m", KALDI: "\033[91m", ATLANDI: "\033[93m", UYGULANMADI: "\033[90m"}
SIFIRLA, KALIN = "\033[0m", "\033[1m"
if not sys.stdout.isatty():
    RENK = {k: "" for k in RENK}
    SIFIRLA = KALIN = ""

KAYIT_KLASORU = Path(__file__).resolve().parents[1] / "kayitlar"


def renkli(sonuc):
    return f"{RENK[sonuc]}{sonuc:<11}{SIFIRLA}"


def main():
    ap = argparse.ArgumentParser(description="IMU-01 kabul testi (ATP)")
    ap.add_argument("--ortam", choices=["sanal", "fiziksel"], default="sanal")
    ap.add_argument("--ip", default="127.0.0.1", help="kartın IP adresi")
    ap.add_argument("--sure", type=float, default=30.0, help="telemetri dinleme süresi (s)")
    ap.add_argument("--operator", default="—")
    ap.add_argument("--kaydetme", action="store_true", help="JSON kaydı oluşturma")
    args = ap.parse_args()

    try:
        ist = istasyon_olustur(args.ortam, args.ip)
    except OlcumHatasi as e:
        print(f"HATA: {e}")
        return 2

    print(f"{KALIN}IMU-01 Kabul Testi{SIFIRLA}  |  ortam: {args.ortam}  |  operatör: {args.operator}")
    print("-" * 96)
    grup = None

    def ilerleme(sira, toplam, s):
        nonlocal grup
        if s.grup != grup:
            grup = s.grup
            print(f"{KALIN}{grup}{SIFIRLA}")
        kritik = "K" if s.kritik else " "
        print(f" [{sira:2d}/{toplam}] {kritik} {s.id:<8} {s.ad:<36} {s.olculen_metin:>22} "
              f"{s.birim:<5} {renkli(s.sonuc)}")

    def bilgi(mesaj):
        print(f"          ... {mesaj}")

    try:
        rapor = TestMotoru(ist, args.operator, args.sure).calistir(ilerleme, bilgi)
    finally:
        ist.kapat()

    print("-" * 96)
    sayim = rapor.sayim()
    print(f"Seri no: {rapor.seri_no}   " + "   ".join(f"{k}: {v}" for k, v in sayim.items()))
    print(f"{KALIN}GENEL SONUÇ: {renkli(rapor.genel_sonuc)}{SIFIRLA}")
    if rapor.durdurma_nedeni:
        print(f"Test durduruldu: {rapor.durdurma_nedeni}")

    kalanlar = [s for s in rapor.sonuclar if s.sonuc == KALDI]
    if kalanlar:
        print(f"\n{KALIN}Kalan testler ve olası nedenler:{SIFIRLA}")
        for s in kalanlar:
            print(f"  {RENK[KALDI]}{s.id}{SIFIRLA} {s.ad}: {s.neden}")
            if s.detay:
                print(f"           ({s.detay})")

    if not args.kaydetme:
        KAYIT_KLASORU.mkdir(exist_ok=True)
        zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
        dosya = KAYIT_KLASORU / f"{rapor.seri_no}_{zaman}.json"
        dosya.write_text(json.dumps(rapor_sozluk(rapor), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nKayıt: {dosya.relative_to(KAYIT_KLASORU.parent)}")
    return 0 if rapor.genel_sonuc == GECTI else 1


if __name__ == "__main__":
    sys.exit(main())
