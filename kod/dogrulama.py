"""Test istasyonunun doğrulanması (Aşama 9).

1. Her arıza türü sanal karta tek tek enjekte edilir; doğru testin KALDI olduğu kontrol edilir.
2. 20 farklı sağlam kart test edilir; hiçbirinin yanlışlıkla KALDI almadığı gösterilir.
3. Sonuçlar dokuman/dogrulama_raporu.md dosyasına tablo olarak yazılır.

Sanal kart bu betik tarafından ayrı portlarda (5205/5206) açılır; arayüz ya da başka bir
sanal kart açıkken de çalışır.

Kullanım:
  python3 kod/dogrulama.py                 # 9 arıza senaryosu + 20 sağlam kart, 15 s kayıt (~9 dk)
  python3 kod/dogrulama.py --sure 30       # ATP'deki tam 30 s kayıt süresiyle (~17 dk)
  python3 kod/dogrulama.py --saglam 5      # hızlı deneme
"""

import argparse
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from istasyon.donanim import istasyon_olustur
from istasyon.motor import ATLANDI, GECTI, KALDI, YAZILIM_SURUMU, TestMotoru
from istasyon.testler import ATP_REVIZYON, TESTLER, sayi

KOD = Path(__file__).resolve().parent
KOK = KOD.parent
KOMUT_PORTU, TELE_PORTU = 5205, 5206

# (kod, sanal_dut argümanları, açıklama, beklenen, izinli)
#   beklenen: alternatif test kümeleri; en az birinin bütün testleri KALDI olmalı
#   izinli  : aynı arızanın yan etkisi olarak KALDI olabilecek diğer testler
SENARYOLAR = [
    ("1", ["--ariza", "1"], "Kısa devre (3V3–GND)", [{"SHT-02"}], set()),
    ("2", ["--ariza", "2"], "Düşük besleme (2,8 V)", [{"PWR-03"}], set()),
    ("3", ["--ariza", "3"], "Kopuk SDA hattı", [{"SNS-01"}], set()),
    ("4a", ["--ariza", "4", "--mod", "sabit"], "Arızalı sensör (sabit değer)", [{"SNS-07"}], {"SNS-02"}),
    ("4b", ["--ariza", "4", "--mod", "sacma"], "Arızalı sensör (saçma değer)",
     [{"SNS-03", "SNS-04", "SNS-08"}], {"SNS-02", "SNS-07"}),
    ("5", ["--ariza", "5"], "Sensör zaman aşımı", [{"SNS-09"}, {"SNS-01"}], set()),
    ("6", ["--ariza", "6"], "Bozuk paket (CRC hatası)", [{"COM-05"}], set()),
    ("7", ["--ariza", "7"], "Paket kaybı (%5)", [{"COM-06"}], {"COM-03"}),
    ("8", ["--ariza", "8"], "Sıra numarası atlaması", [{"COM-07"}], set()),
]

# Sağlam kartlarda dağılımı raporlanacak ölçümler
DAGILIM = ["PWR-01", "PWR-02", "PWR-03", "COM-01", "COM-03", "COM-08", "SNS-03", "SNS-04", "SNS-05", "FNC-03"]


def kart_ile_test(dut_args, seri, sure, tohum):
    """Ayrı portlarda bir sanal kart açar, testi çalıştırır, kartı kapatır."""
    kart = subprocess.Popen(
        [sys.executable, str(KOD / "sanal_dut.py"), "--sessiz", "--seri", seri, "--tohum", str(tohum),
         "--komut-port", str(KOMUT_PORTU), "--tele-port", str(TELE_PORTU), *dut_args],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ist = None
    try:
        time.sleep(0.8)
        ist = istasyon_olustur("sanal", "127.0.0.1", KOMUT_PORTU, TELE_PORTU)
        return TestMotoru(ist, "doğrulama", sure, beklenen_seri=seri).calistir()
    finally:
        if ist:
            ist.kapat()
        kart.terminate()
        kart.wait(timeout=3)


def degerlendir(rapor, beklenen, izinli):
    kalan = {s.id for s in rapor.sonuclar if s.sonuc == KALDI}
    yakalandi = any(alt <= kalan for alt in beklenen)
    beklenmeyen = kalan - set().union(*beklenen) - izinli
    return yakalandi and not beklenmeyen, kalan, beklenmeyen


def tablo_hucre(metin):
    return str(metin).replace("|", "\\|").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser(description="Test istasyonu doğrulaması")
    ap.add_argument("--sure", type=float, default=15.0, help="her testte telemetri kayıt süresi (s)")
    ap.add_argument("--saglam", type=int, default=20, help="test edilecek sağlam kart sayısı")
    ap.add_argument("--cikti", type=Path, default=KOK / "dokuman" / "dogrulama_raporu.md")
    args = ap.parse_args()
    baslangic = time.monotonic()

    # ---- 1) Arıza senaryoları ----------------------------------------------------
    print(f"1) Arıza senaryoları ({len(SENARYOLAR)} adet, {args.sure:.0f} s kayıt)")
    ariza_sonuclari = []
    for i, (kod, dut_args, ad, beklenen, izinli) in enumerate(SENARYOLAR, 1):
        rapor = kart_ile_test(dut_args, "IMU-2026-9%03d" % i, args.sure, tohum=100 + i)
        dogru, kalan, beklenmeyen = degerlendir(rapor, beklenen, izinli)
        ariza_sonuclari.append((kod, ad, beklenen, rapor, dogru, kalan, beklenmeyen))
        print(f"   [{'DOĞRU' if dogru else 'HATALI'}] {kod:<3} {ad:<30} kalan: {', '.join(sorted(kalan)) or '-'}")

    # ---- 2) Sağlam kartlar -----------------------------------------------------------
    print(f"2) Sağlam kartlar ({args.saglam} adet)")
    saglam = []
    for i in range(1, args.saglam + 1):
        seri = "IMU-2026-%04d" % i
        rapor = kart_ile_test([], seri, args.sure, tohum=1000 + i)
        saglam.append(rapor)
        kalan = [s.id for s in rapor.sonuclar if s.sonuc == KALDI]
        print(f"   {seri}: {rapor.genel_sonuc}" + (f"  (kalan: {', '.join(kalan)})" if kalan else ""))

    # ---- 3) Rapor ------------------------------------------------------------------
    ariza_dogru = sum(1 for r in ariza_sonuclari if r[4])
    yanlis_alarm = sum(1 for r in saglam if r.genel_sonuc != GECTI)
    sure_dk = (time.monotonic() - baslangic) / 60

    L = ["# Test İstasyonu Doğrulama Raporu", "",
         f"Oluşturulma: {datetime.now():%d.%m.%Y %H:%M}  ·  istasyon yazılımı {YAZILIM_SURUMU}  ·  "
         f"ATP Rev. {ATP_REVIZYON}  ·  telemetri kaydı {args.sure:.0f} s/test  ·  toplam süre {sure_dk:.1f} dk", "",
         "> Bu dosya `python3 kod/dogrulama.py` tarafından otomatik üretilmiştir.", "",
         "## Özet", "",
         "| Kontrol | Sonuç |", "|---|---|",
         f"| Arıza senaryosu doğru tespit edildi | **{ariza_dogru} / {len(ariza_sonuclari)}** |",
         f"| Sağlam kartta yanlış alarm (yanlışlıkla KALDI) | **{yanlis_alarm} / {len(saglam)}** |", "",
         "## 1. Arıza → kalan test → verilen neden", "",
         "Her arıza sanal karta ayrı ayrı enjekte edildi. *Beklenen*: arızayı yakalaması gereken test(ler). "
         "Bir senaryo, beklenen test KALDI olduğunda ve arızayla ilgisiz hiçbir test KALDI olmadığında DOĞRU sayılır.", "",
         "| # | Enjekte edilen arıza | Beklenen | Kalan test(ler) | Atlanan | Verilen neden (ilk kalan test) | Sonuç |",
         "|---|---|---|---|---|---|---|"]
    for kod, ad, beklenen, rapor, dogru, kalan, beklenmeyen in ariza_sonuclari:
        ilk = next((s for s in rapor.sonuclar if s.sonuc == KALDI), None)
        atlanan = sum(1 for s in rapor.sonuclar if s.sonuc == ATLANDI)
        bek = " veya ".join(", ".join(sorted(a)) for a in beklenen)
        neden = f"{ilk.id}: {ilk.neden}" if ilk else "—"
        sonuc = "✅ DOĞRU" if dogru else f"❌ HATALI{' (beklenmeyen: ' + ', '.join(sorted(beklenmeyen)) + ')' if beklenmeyen else ''}"
        L.append(f"| {kod} | {ad} | {bek} | {', '.join(sorted(kalan)) or '—'} | {atlanan} | "
                 f"{tablo_hucre(neden)} | {sonuc} |")

    L += ["", f"## 2. Sağlam kartlar ({len(saglam)} adet)", "",
          "Her kart farklı seri numarasıyla açıldı; sanal kart her seri numarasına kendine özgü küçük "
          "sensör sapmaları verir (gerçek üretimdeki kart-kart farkı gibi).", "",
          "| Seri no | Genel sonuç | GEÇTİ | KALDI | UYGULANMADI | Süre |", "|---|---|---|---|---|---|"]
    for r in saglam:
        say = r.sayim()
        L.append(f"| {r.seri_no} | {'✅' if r.genel_sonuc == GECTI else '❌'} {r.genel_sonuc} | {say[GECTI]} | "
                 f"{say[KALDI]} | {say['UYGULANMADI']} | {r.sure_s:.0f} s |")

    L += ["", "## 3. Sağlam kartlarda ölçüm dağılımı ve sınırlara uzaklık", "",
          "Sınıra en yakın değer bile sınırın içinde kalıyorsa, sağlam bir kartın gürültü yüzünden "
          "yanlışlıkla KALDI alma riski düşüktür.", "",
          "| Test | Ölçüm | En düşük | Ortalama | En yüksek | Kabul kriteri |", "|---|---|---|---|---|---|"]
    tanim = {t.id: t for t in TESTLER}
    for test_id in DAGILIM:
        degerler = []
        for r in saglam:
            s = next(x for x in r.sonuclar if x.id == test_id)
            v = s.olculen
            if isinstance(v, list):
                v = max(v, key=abs)              # çok eksenli ölçümde en kötü eksen
            if isinstance(v, (int, float)):
                degerler.append(v)
        if not degerler:
            continue
        t = tanim[test_id]
        L.append(f"| {test_id} | {t.ad} | {sayi(min(degerler), t.basamak)} | "
                 f"{sayi(statistics.fmean(degerler), t.basamak)} | {sayi(max(degerler), t.basamak)} | "
                 f"{tablo_hucre(t.kriter())} |")
    L.append("")

    args.cikti.parent.mkdir(parents=True, exist_ok=True)
    args.cikti.write_text("\n".join(L), encoding="utf-8")
    print(f"\nArıza tespiti: {ariza_dogru}/{len(ariza_sonuclari)}   Yanlış alarm: {yanlis_alarm}/{len(saglam)}")
    print(f"Rapor: {args.cikti.relative_to(KOK)}  ({sure_dk:.1f} dk)")
    return 0 if ariza_dogru == len(ariza_sonuclari) and yanlis_alarm == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
