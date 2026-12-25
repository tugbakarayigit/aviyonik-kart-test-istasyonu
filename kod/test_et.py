"""IMU-01 test istasyonu: ATP testlerini çalıştırır ve sonuçları ekrana yazar.

Kullanım (önce başka bir terminalde sanal kartı çalıştırın: python3 kod/sanal_dut.py):
  python3 kod/test_et.py
  python3 kod/test_et.py --sure 10 --operator "T. Karayiğit"

Gerçek kartla (HIL, ESP32 USB'ye takılı; ölçümler multimetreyle elle girilir):
  python3 kod/test_et.py --ortam hil --port /dev/ttyUSB0 --seri IMU-2026-0101
"""

import argparse
import sys

from istasyon import kayit
from istasyon.donanim import OlcumHatasi, istasyon_olustur
from istasyon.motor import ATLANDI, GECTI, KALDI, UYGULANMADI, TestMotoru, rapor_sozluk

RENK = {GECTI: "\033[92m", KALDI: "\033[91m", ATLANDI: "\033[93m", UYGULANMADI: "\033[90m"}
SIFIRLA, KALIN = "\033[0m", "\033[1m"
if not sys.stdout.isatty():
    RENK = {k: "" for k in RENK}
    SIFIRLA = KALIN = ""


def renkli(sonuc):
    return f"{RENK[sonuc]}{sonuc:<11}{SIFIRLA}"


def main():
    ap = argparse.ArgumentParser(description="IMU-01 kabul testi (ATP)")
    ap.add_argument("--ortam", choices=["sanal", "hil", "fiziksel"], default="sanal")
    ap.add_argument("--ip", default="127.0.0.1", help="kartın IP adresi")
    ap.add_argument("--port", default="/dev/ttyUSB0", help="HIL: kartın seri portu")
    ap.add_argument("--sure", type=float, default=30.0, help="telemetri dinleme süresi (s)")
    ap.add_argument("--operator", default="—")
    ap.add_argument("--seri", default=None, help="kartın etiketindeki seri no (ör. IMU-2026-0001)")
    ap.add_argument("--kaydetme", action="store_true", help="JSON, CSV ve PDF kaydı oluşturma")
    args = ap.parse_args()

    try:
        ist = istasyon_olustur(args.ortam, args.ip, port=args.port)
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
        rapor = TestMotoru(ist, args.operator, args.sure, beklenen_seri=args.seri).calistir(ilerleme, bilgi)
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
        from istasyon.pdf_rapor import pdf_olustur    # matplotlib/reportlab sadece burada gerekir
        veri = rapor_sozluk(rapor)
        json_yolu = kayit.json_kaydet(veri)
        pdf_yolu = pdf_olustur(veri, kayit.RAPOR_KLASORU / f"{kayit.dosya_adi(veri)}.pdf")
        csv_yolu = kayit.csv_ekle(kayit.ozet_satiri(veri, json_yolu, pdf_yolu))
        print()
        for ad, yol in (("Kayıt (JSON)", json_yolu), ("Rapor (PDF) ", pdf_yolu), ("Özet (CSV)  ", csv_yolu)):
            print(f"{ad}: {yol.relative_to(kayit.KOK)}")
    return 0 if rapor.genel_sonuc == GECTI else 1


if __name__ == "__main__":
    sys.exit(main())
