"""Rapor grafikleri (matplotlib). Her fonksiyon test kaydını (JSON sözlüğü) alır, PNG baytları döndürür."""

import io

import matplotlib

matplotlib.use("Agg")                      # ekran açmadan dosyaya çizim
import matplotlib.pyplot as plt  # noqa: E402

# Renkler: tek renkli seriler için mavi, durumlar için sabit durum renkleri
MAVI = "#257de0"
IYI, UYARI, KRITIK = "#0aac23", "#f18a59", "#dc3c3d"
YAZI, YAZI2, IZGARA, EKSEN = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5,
    "axes.edgecolor": EKSEN, "axes.labelcolor": YAZI2, "axes.titlecolor": YAZI,
    "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": IZGARA, "grid.linewidth": 0.6,
    "xtick.color": YAZI2, "ytick.color": YAZI2, "legend.frameon": False,
    "axes.formatter.use_locale": False,
})


def _png(fig) -> bytes:
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    return tampon.getvalue()


def _virgul(ax, eksen="both", basamak=2):
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: f"{v:.{basamak}f}".replace(".", ","))
    if eksen in ("x", "both"):
        ax.xaxis.set_major_formatter(f)
    if eksen in ("y", "both"):
        ax.yaxis.set_major_formatter(f)


def _veri_yok(baslik, mesaj="Telemetri kaydı yok (test bu bölüme ulaşmadan durdu)") -> bytes:
    fig, ax = plt.subplots(figsize=(7.2, 1.3))
    ax.set_title(baslik)
    ax.axis("off")
    ax.text(0.5, 0.4, mesaj, ha="center", va="center", color=YAZI2, transform=ax.transAxes)
    return _png(fig)


def _paketler(kayit):
    t = kayit.get("telemetri")
    if not t or len(t.get("paket", [])) < 2:
        return None
    return t


# ----------------------------------------------------------------------------
def gerilim_dagilimi(kayit) -> bytes:
    """5V ve 3V3 besleme gerilimlerinin dağılımı (histogram) ve ATP sınırları."""
    baslik = "Besleme gerilimi dağılımı"
    t = _paketler(kayit)
    if t is None:
        return _veri_yok(baslik)
    v5 = [p[3] for p in t["paket"] if p[3] is not None]
    v3 = [p[4] for p in t["paket"] if p[4] is not None]

    fig, eksenler = plt.subplots(1, 2, figsize=(7.2, 2.3))
    for ax, veri, ad, alt, ust in ((eksenler[0], v5, "+5V (TP1)", 4.75, 5.25),
                                   (eksenler[1], v3, "+3V3 (TP2)", 3.20, 3.40)):
        if not veri:                       # HIL prototipi: bu gerilim telemetride yok (multimetreyle ölçülür)
            ax.text(0.5, 0.5, f"{ad}\ntelemetride ölçülmüyor", ha="center", va="center",
                    transform=ax.transAxes, fontsize=8.5, color=YAZI)
            ax.set_xticks([]); ax.set_yticks([])
            continue
        ort = sum(veri) / len(veri)
        ax.axvspan(alt, ust, color=IYI, alpha=0.07, linewidth=0)          # kabul bölgesi
        ax.hist(veri, bins=20, color=MAVI, edgecolor=MAVI, linewidth=0.4)
        for sinir in (alt, ust):
            ax.axvline(sinir, color=KRITIK, linestyle="--", linewidth=1.2)
        pay = (ust - alt) * 0.15
        ax.set_xlim(min(alt, min(veri)) - pay, max(ust, max(veri)) + pay)
        ax.set_title(f"{ad}   ort. {ort:.3f} V".replace(".", ","), fontsize=8.5)
        ax.set_xlabel("Gerilim (V)")
        ax.grid(axis="x", visible=False)
        _virgul(ax, "x")
        ax.text(alt, ax.get_ylim()[1] * 0.98, " alt sınır", color=KRITIK, fontsize=7, va="top")
        ax.text(ust, ax.get_ylim()[1] * 0.98, "üst sınır ", color=KRITIK, fontsize=7, va="top", ha="right")
    eksenler[0].set_ylabel("Paket sayısı")
    fig.suptitle(baslik, x=0.01, ha="left", fontsize=9.5, fontweight="bold", color=YAZI)
    fig.tight_layout()
    return _png(fig)


def gecikme_grafigi(kayit) -> bytes:
    """Her paketin göreli gecikmesi: varış zamanı − kartın gönderim zamanı (en hızlı paket = 0)."""
    baslik = "Paket gecikmesi (zaman içinde)"
    t = _paketler(kayit)
    if t is None:
        return _veri_yok(baslik)
    p0 = t["paket"][0]
    ham = [((p[0] - p0[0]) - (p[2] - p0[2]) / 1000) * 1000 for p in t["paket"]]
    en_kucuk = min(ham)
    gecikme = [g - en_kucuk for g in ham]
    zaman = [p[0] for p in t["paket"]]
    ort = sum(gecikme) / len(gecikme)

    fig, ax = plt.subplots(figsize=(7.2, 2.1))
    ax.plot(zaman, gecikme, color=MAVI, linewidth=1.4)
    ax.axhline(ort, color=YAZI2, linestyle="--", linewidth=0.9)
    ax.text(zaman[-1], ort, f" ort. {ort:.1f} ms".replace(".", ","), color=YAZI2, fontsize=7.5, va="bottom", ha="right",
            bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.set_title(f"{baslik}   en yüksek {max(gecikme):.1f} ms".replace(".", ","))
    ax.set_xlabel("Kayıt süresi (s)")
    ax.set_ylabel("Göreli gecikme (ms)")
    ax.set_ylim(bottom=0)
    ax.set_xlim(0, t["sure_s"])
    fig.tight_layout()
    return _png(fig)


def kayip_grafigi(kayit) -> bytes:
    """Her saniyede beklenen 10 paketin kaçı geldi, kaçı bozuk, kaçı kayıp."""
    baslik = "Paket kaybı (saniye başına)"
    t = _paketler(kayit)
    if t is None:
        return _veri_yok(baslik)
    periyot = t.get("periyot_ms", 100)
    hiz = round(1000 / periyot)
    p0 = t["paket"][0]
    # Kartın zaman damgasından her paketin "yuvasını" bul; bozuk paketleri varış zamanıyla yerleştir.
    yuva = [round((p[2] - p0[2]) / periyot) for p in t["paket"]]
    referans = p0[0]
    bozuk_yuva = [round((v - referans) * 1000 / periyot) for v in t["bozuk"]]
    son_yuva = max(yuva + bozuk_yuva)
    pencere_sayisi = son_yuva // hiz + 1

    gecerli = [0] * pencere_sayisi
    bozuk = [0] * pencere_sayisi
    for y in yuva:
        gecerli[y // hiz] += 1
    for y in bozuk_yuva:
        if 0 <= y <= son_yuva:
            bozuk[y // hiz] += 1
    # son pencere eksik olabilir: sadece kayıt süresince beklenen kadar paket say
    beklenen = [hiz] * pencere_sayisi
    beklenen[-1] = son_yuva % hiz + 1
    kayip = [max(0, b - g - z) for b, g, z in zip(beklenen, gecerli, bozuk)]

    x = list(range(pencere_sayisi))
    fig, ax = plt.subplots(figsize=(7.2, 2.2))
    ax.bar(x, gecerli, color=IYI, width=0.85, edgecolor="white", linewidth=0.6, label="geçerli")
    ax.bar(x, bozuk, bottom=gecerli, color=UYARI, width=0.85, edgecolor="white", linewidth=0.6, label="bozuk (CRC)")
    ax.bar(x, kayip, bottom=[g + z for g, z in zip(gecerli, bozuk)], color=KRITIK, width=0.85,
           edgecolor="white", linewidth=0.6, label="kayıp")
    toplam_kayip, toplam_bozuk = sum(kayip), sum(bozuk)
    toplam = sum(beklenen)
    ax.set_title(f"{baslik}   kayıp {toplam_kayip} (%{100 * toplam_kayip / toplam:.1f}), "
                 f"bozuk {toplam_bozuk} (%{100 * toplam_bozuk / toplam:.1f})".replace(".", ","))
    ax.set_xlabel("Kayıt süresi (s)")
    ax.set_ylabel("Paket / s")
    ax.set_ylim(0, hiz * 1.25)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper right", ncol=3, fontsize=7.5)
    fig.tight_layout()
    return _png(fig)


GRAFIKLER = [gerilim_dagilimi, gecikme_grafigi, kayip_grafigi]
