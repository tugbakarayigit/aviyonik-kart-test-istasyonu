"""PDF test raporu (reportlab): logo ve başlık, kart bilgileri, genel sonuç, test tablosu,
olası arıza nedenleri, grafikler ve imza alanı."""

import io
from datetime import datetime
from pathlib import Path

import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from . import grafikler

# matplotlib kendi DejaVu yazı tiplerini taşır; Türkçe karakterler için her sistemde bulunur.
_FONT = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("R", str(_FONT / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("RB", str(_FONT / "DejaVuSans-Bold.ttf")))

LACIVERT = colors.HexColor("#1f3a5f")
ACIK = colors.HexColor("#eef2f7")
CIZGI = colors.HexColor("#9aa7b5")
GRI = colors.HexColor("#666666")
SONUC_RENK = {
    "GEÇTİ": colors.HexColor("#0a7d1c"),
    "KALDI": colors.HexColor("#c62f30"),
    "ATLANDI": colors.HexColor("#b26a00"),
    "UYGULANMADI": colors.HexColor("#777777"),
}
SONUC_ZEMIN = {
    "GEÇTİ": colors.HexColor("#e6f4e8"),
    "KALDI": colors.HexColor("#fbe7e7"),
    "ATLANDI": colors.HexColor("#fdf1dc"),
    "UYGULANMADI": colors.HexColor("#f1f1f1"),
}

govde = ParagraphStyle("g", fontName="R", fontSize=8.6, leading=11)
kucuk = ParagraphStyle("k", fontName="R", fontSize=7.6, leading=9.4)
kucuk_k = ParagraphStyle("kk", fontName="RB", fontSize=7.6, leading=9.4)
baslik2 = ParagraphStyle("b2", fontName="RB", fontSize=10.5, leading=13, textColor=LACIVERT,
                         spaceBefore=8, spaceAfter=4, keepWithNext=1)
baslik_hucre = ParagraphStyle("bh", fontName="RB", fontSize=7.6, leading=9.4, textColor=colors.white)


def P(metin, stil=kucuk):
    return Paragraph(str(metin), stil)


def _tarih(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M:%S")
    except (TypeError, ValueError):
        return iso or "—"


def _logo(c, x, y, boy):
    """Projenin kendi logosu: üstten görünüşte bir devre kartı ve test probu."""
    c.saveState()
    c.setFillColor(LACIVERT)
    c.roundRect(x, y, boy, boy, boy * 0.18, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#2f9e44"))
    k = boy * 0.56
    kx, ky = x + (boy - k) / 2, y + (boy - k) / 2
    c.roundRect(kx, ky, k, k, boy * 0.05, stroke=0, fill=1)
    c.setFillColor(colors.HexColor("#d9dee5"))
    c.rect(kx + k * 0.30, ky + k * 0.30, k * 0.40, k * 0.40, stroke=0, fill=1)
    c.setStrokeColor(colors.HexColor("#f2c94c"))
    c.setLineWidth(boy * 0.035)
    for i in range(3):
        d = k * (0.30 + i * 0.20)
        c.line(kx + d, ky + k, kx + d, ky + k + boy * 0.09)
        c.line(kx + d, ky, kx + d, ky - boy * 0.09)
        c.line(kx, ky + d, kx - boy * 0.09, ky + d)
        c.line(kx + k, ky + d, kx + k + boy * 0.09, ky + d)
    c.restoreState()


def pdf_olustur(kayit: dict, cikti: Path) -> Path:
    cikti = Path(cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    rapor_no = f"RPR-{cikti.stem}"
    W = A4[0] - 30 * mm

    def sayfa(c, d):
        c.saveState()
        # Başlık bandı ve logo
        c.setFillColor(LACIVERT)
        c.rect(0, A4[1] - 24 * mm, A4[0], 24 * mm, stroke=0, fill=1)
        _logo(c, 15 * mm, A4[1] - 20 * mm, 16 * mm)
        c.setFillColor(colors.white)
        c.setFont("RB", 14)
        c.drawString(35 * mm, A4[1] - 12.5 * mm, "IMU-01 Kabul Testi Raporu")
        c.setFont("R", 8.5)
        c.drawString(35 * mm, A4[1] - 17.5 * mm, "Aviyonik Kart Test İstasyonu  ·  ATP-IMU01-001 "
                     f"Rev. {kayit.get('atp_rev', '—')}")
        c.drawRightString(A4[0] - 15 * mm, A4[1] - 12.5 * mm, rapor_no)
        c.drawRightString(A4[0] - 15 * mm, A4[1] - 17.5 * mm, _tarih(kayit.get("baslangic")))
        # Alt bilgi
        c.setFillColor(GRI)
        c.setFont("R", 7)
        c.drawString(15 * mm, 8 * mm, f"{rapor_no}  ·  Seri no {kayit['seri_no']}  ·  "
                     f"istasyon yazılımı {kayit.get('yazilim', '—')}")
        c.drawRightString(A4[0] - 15 * mm, 8 * mm, f"Sayfa {d.page}")
        c.restoreState()

    doc = SimpleDocTemplate(str(cikti), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=29 * mm, bottomMargin=14 * mm,
                            title=f"IMU-01 Test Raporu {kayit['seri_no']}", author=kayit.get("operator", ""))
    s = []

    # ---- Genel sonuç ve kart bilgileri -----------------------------------------
    genel = kayit["genel_sonuc"]
    sayim = kayit.get("sayim", {})
    sonuc_kutu = Table([[P("GENEL SONUÇ", ParagraphStyle("x", fontName="RB", fontSize=8, textColor=GRI,
                                                          alignment=1))],
                        [P(genel, ParagraphStyle("y", fontName="RB", fontSize=22, leading=26,
                                                 textColor=SONUC_RENK[genel], alignment=1))],
                        [P("  ".join(f"{k}: {v}" for k, v in sayim.items()),
                           ParagraphStyle("z", fontName="R", fontSize=6.8, textColor=GRI, alignment=1))]],
                       colWidths=[52 * mm])
    sonuc_kutu.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.5, SONUC_RENK[genel]),
        ("BACKGROUND", (0, 0), (-1, -1), SONUC_ZEMIN[genel]),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    bilgi = [
        ("Model", kayit.get("model", "IMU-01")), ("Seri no", kayit["seri_no"]),
        ("Firmware", kayit.get("firmware") or "—"), ("Test ortamı", kayit["ortam"]),
        ("Operatör", kayit["operator"]), ("ATP revizyonu", kayit.get("atp_rev", "—")),
        ("Başlangıç", _tarih(kayit.get("baslangic"))), ("Bitiş", _tarih(kayit.get("bitis"))),
        ("Test süresi", f"{kayit.get('sure_s', 0):.0f} s".replace(".", ",")),
        ("İstasyon yazılımı", kayit.get("yazilim", "—")),
    ]
    satirlar = [[P(a, kucuk_k), P(b), P(c, kucuk_k), P(d)]
                for (a, b), (c, d) in zip(bilgi[0::2], bilgi[1::2])]
    bilgi_tablo = Table(satirlar, colWidths=[23 * mm, 37 * mm, 26 * mm, 37 * mm])
    bilgi_tablo.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, CIZGI),
        ("BACKGROUND", (0, 0), (0, -1), ACIK), ("BACKGROUND", (2, 0), (2, -1), ACIK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
    ]))
    ust = Table([[bilgi_tablo, sonuc_kutu]], colWidths=[W - 55 * mm, 55 * mm])
    ust.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                             ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                             ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    s.append(Paragraph("Kart bilgileri", baslik2))
    s.append(ust)
    if kayit.get("durdurma_nedeni"):
        s.append(Spacer(1, 4))
        s.append(P(f"<b>Test durduruldu:</b> {kayit['durdurma_nedeni']}. Kritik test başarısız olduğu için "
                   "sonraki testler uygulanmadı (ATLANDI).", govde))

    # ---- Test tablosu -----------------------------------------------------------
    s.append(Paragraph("Test sonuçları", baslik2))
    basliklar = ["No", "Test", "TP", "Kabul kriteri", "Ölçülen", "Sonuç"]
    veri = [[P(b, baslik_hucre) for b in basliklar]]
    stil = [
        ("BACKGROUND", (0, 0), (-1, 0), LACIVERT),
        ("GRID", (0, 0), (-1, -1), 0.4, CIZGI),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.4), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.4),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    grup = None
    for sonuc in kayit["sonuclar"]:
        if sonuc["grup"] != grup:
            grup = sonuc["grup"]
            veri.append([P(grup, kucuk_k), "", "", "", "", ""])
            n = len(veri) - 1
            stil += [("SPAN", (0, n), (-1, n)), ("BACKGROUND", (0, n), (-1, n), ACIK)]
        olculen = _olculen_metni(sonuc)
        ad = sonuc["ad"] + ("  <font color='#c62f30'><b>(K)</b></font>" if sonuc["kritik"] else "")
        veri.append([P(sonuc["id"], kucuk_k), P(ad), P(sonuc["tp"]), P(sonuc["kriter"]), P(olculen),
                     P(sonuc["sonuc"], ParagraphStyle("s", fontName="RB", fontSize=7.0,
                                                      textColor=SONUC_RENK[sonuc["sonuc"]]))])
        n = len(veri) - 1
        stil.append(("BACKGROUND", (5, n), (5, n), SONUC_ZEMIN[sonuc["sonuc"]]))
    genislik = [17 * mm, 54 * mm, 17 * mm, 30 * mm, 0, 25 * mm]
    genislik[4] = W - sum(genislik)
    tablo = Table(veri, colWidths=genislik, repeatRows=1)
    tablo.setStyle(TableStyle(stil))
    s.append(tablo)
    s.append(Spacer(1, 2))
    s.append(P("(K) kritik test: başarısız olursa test dizisi durdurulur. UYGULANMADI: bu ortamda yapılamayan "
               "ya da ölçü aleti olmadığı için ölçülmeyen test.", ParagraphStyle("n", parent=kucuk, textColor=GRI)))

    # ---- Olası arıza nedenleri ------------------------------------------------------
    kalanlar = [r for r in kayit["sonuclar"] if r["sonuc"] == "KALDI"]
    if kalanlar:
        s.append(Paragraph("Kalan testler ve olası arıza nedenleri", baslik2))
        nv = [[P("Test", baslik_hucre), P("Olası neden", baslik_hucre)]]
        for r in kalanlar:
            ek = f"<br/><font color='#666666'>{r['detay']}</font>" if r.get("detay") else ""
            nv.append([P(f"<b>{r['id']}</b><br/>{r['ad']}"), P(r["neden"] + ek)])
        nt = Table(nv, colWidths=[40 * mm, W - 40 * mm], repeatRows=1)
        nt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), LACIVERT),
                                ("GRID", (0, 0), (-1, -1), 0.4, CIZGI),
                                ("BACKGROUND", (0, 1), (0, -1), SONUC_ZEMIN["KALDI"]),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        s.append(nt)

    # ---- Grafikler ----------------------------------------------------------------
    s.append(Paragraph("Telemetri grafikleri", baslik2))
    for ciz in grafikler.GRAFIKLER:
        png = ciz(kayit)
        img = Image(io.BytesIO(png))
        oran = W / img.imageWidth
        img.drawWidth, img.drawHeight = W, img.imageHeight * oran
        s.append(KeepTogether([img, Spacer(1, 4)]))

    # ---- İmza alanı ----------------------------------------------------------------
    imza_bas = ParagraphStyle("ib", fontName="RB", fontSize=8, textColor=LACIVERT)
    imza = Table([
        [P("Test operatörü", imza_bas), P("Kalite kontrol onayı", imza_bas)],
        [P(f"Ad soyad: {kayit['operator']}", govde), P("Ad soyad: ______________________", govde)],
        [P("Tarih: ____ / ____ / ________", govde), P("Tarih: ____ / ____ / ________", govde)],
        [P("İmza:", govde), P("İmza:", govde)],
        ["", ""],
    ], colWidths=[W / 2, W / 2], rowHeights=[None, None, None, None, 14 * mm])
    imza.setStyle(TableStyle([("BOX", (0, 0), (0, -1), 0.6, CIZGI), ("BOX", (1, 0), (1, -1), 0.6, CIZGI),
                              ("BACKGROUND", (0, 0), (-1, 0), ACIK),
                              ("TOPPADDING", (0, 0), (-1, -1), 3)]))
    s.append(KeepTogether([Paragraph("Onay", baslik2), imza]))

    doc.build(s, onFirstPage=sayfa, onLaterPages=sayfa)
    return cikti


def _olculen_metni(sonuc):
    v = sonuc.get("olculen")
    if sonuc["sonuc"] in ("ATLANDI", "UYGULANMADI") or v is None:
        return "—"
    birim = sonuc.get("birim") or ""
    if sonuc.get("olculen_metin"):
        metin = sonuc["olculen_metin"]
        return metin if isinstance(v, str) else f"{metin} {birim}".strip()
    if isinstance(v, list):
        metin = " / ".join("—" if x is None else _sayi(x) for x in v)
    elif isinstance(v, (int, float)):
        metin = _sayi(v)
    else:
        return str(v)
    return f"{metin} {birim}".strip()


def _sayi(x):
    if x == 0:
        return "0"
    if isinstance(x, int) or float(x).is_integer() and abs(x) >= 100:
        return f"{x:.0f}"
    a = abs(x)
    basamak = 0 if a >= 1000 else 1 if a >= 20 else 2 if a >= 0.1 else 4
    return f"{x:.{basamak}f}".replace(".", ",")
