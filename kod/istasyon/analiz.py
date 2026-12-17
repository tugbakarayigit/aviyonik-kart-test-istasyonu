"""Toplanan telemetrinin analizi: haberleşme kalitesi ve sensör istatistikleri."""

import math
import statistics
from dataclasses import dataclass, field

import protokol as p

PERIYOT_MS = 100   # 10 Hz


@dataclass
class TelemetriAnalizi:
    sure_s: float
    toplam: int = 0                    # gelen bütün paketler (bozuklar dahil)
    boy_hatali: int = 0
    crc_hatali: int = 0                # boyu doğru ama CRC/başlık hatalı
    gecerli: list = field(default_factory=list)       # [(varış, Telemetri)]
    kayip: int = 0                     # zaman damgasına göre gelmeyen paket sayısı
    beklenen: int = 0
    sira_tutarsizlik: int = 0          # kayıpla açıklanamayan sıra no sıçramaları
    aralik_std_ms: float = math.nan    # paketler arası sürenin sapması (jitter)
    baslangic: float = 0.0             # kaydın başladığı an (monotonic)
    bozuk_varis: list = field(default_factory=list)   # boyu/CRC'si bozuk paketlerin varış zamanları

    # ---- Haberleşme ölçütleri ----
    @property
    def hiz_hz(self):
        return self.toplam / self.sure_s if self.sure_s else 0.0

    @property
    def crc_yuzde(self):
        return 100 * self.crc_hatali / self.toplam if self.toplam else math.nan

    @property
    def kayip_yuzde(self):
        return 100 * self.kayip / self.beklenen if self.beklenen else math.nan

    # ---- Sensör ölçütleri ----
    def _sensor(self):
        return [t for _, t in self.gecerli
                if t.durum & p.DURUM_SENSOR_OK and not math.isnan(t.ax)]

    @property
    def sensor_ornek(self):
        return len(self._sensor())

    @property
    def sensor_hata_yuzde(self):
        if not self.gecerli:
            return math.nan
        hatali = sum(1 for _, t in self.gecerli
                     if t.durum & (p.DURUM_I2C_HATA | p.DURUM_SENSOR_ZAMAN_ASIMI))
        return 100 * hatali / len(self.gecerli)

    def ortalama(self, alan):
        d = [getattr(t, alan) for t in self._sensor()]
        return statistics.fmean(d) if d else math.nan

    def std(self, alan):
        d = [getattr(t, alan) for t in self._sensor()]
        return statistics.pstdev(d) if len(d) > 1 else math.nan

    @property
    def en_uzun_ayni(self):
        """Art arda birebir aynı gelen sensör örneklerinin en uzun dizisi."""
        en, simdiki, onceki = 0, 0, None
        for t in self._sensor():
            ornek = (t.ax, t.ay, t.az, t.gx, t.gy, t.gz)
            simdiki = simdiki + 1 if ornek == onceki else 1
            en = max(en, simdiki)
            onceki = ornek
        return en


def analiz_et(paketler: list[tuple[float, bytes]], sure_s: float, baslangic: float | None = None) -> TelemetriAnalizi:
    a = TelemetriAnalizi(sure_s=sure_s, toplam=len(paketler))
    a.baslangic = baslangic if baslangic is not None else (paketler[0][0] if paketler else 0.0)
    for varis, veri in paketler:
        if len(veri) != p.PAKET_BOYU:
            a.boy_hatali += 1
            a.bozuk_varis.append(varis)
            continue
        try:
            a.gecerli.append((varis, p.coz(veri)))
        except p.PaketHatasi:
            a.crc_hatali += 1
            a.bozuk_varis.append(varis)

    if len(a.gecerli) >= 2:
        ilk, son = a.gecerli[0][1], a.gecerli[-1][1]
        # Kartın kendi zaman damgasına göre bu aralıkta kaç paket gönderilmiş olmalıydı?
        a.beklenen = round((son.zaman_ms - ilk.zaman_ms) / PERIYOT_MS) + 1
        ilk_varis, son_varis = a.gecerli[0][0], a.gecerli[-1][0]
        aradaki = sum(1 for v, _ in paketler if ilk_varis <= v <= son_varis)
        a.kayip = max(0, a.beklenen - aradaki)

        # Sıra no ile zaman damgası birlikte ilerlemeli. Paket kaybolursa ikisi de atlar;
        # sadece sıra no atlıyorsa bu kartın yazılımındaki bir sayaç hatasıdır.
        for (_, t1), (_, t2) in zip(a.gecerli, a.gecerli[1:]):
            dsira = (t2.sira_no - t1.sira_no) & 0xFFFF
            dzaman = round((t2.zaman_ms - t1.zaman_ms) / PERIYOT_MS)
            if dsira != dzaman:
                a.sira_tutarsizlik += 1

        araliklar = [(v2 - v1) * 1000 for (v1, _), (v2, _) in zip(a.gecerli, a.gecerli[1:])]
        a.aralik_std_ms = statistics.pstdev(araliklar)
    return a


def telemetri_ozeti(a: TelemetriAnalizi) -> dict:
    """Rapor grafikleri için telemetri kaydının JSON'a yazılacak hâli.

    paket: [varış_s, sira_no, zaman_ms, v5, v3v3]  (varış, kaydın başından itibaren saniye)
    bozuk: [varış_s, ...]                          (boyu ya da CRC'si bozuk paketler)
    """
    def yuvarla(x, n):
        return None if math.isnan(x) else round(x, n)
    return {
        "sure_s": round(a.sure_s, 3),
        "periyot_ms": PERIYOT_MS,
        "paket": [[round(v - a.baslangic, 4), t.sira_no, t.zaman_ms, yuvarla(t.v5, 4), yuvarla(t.v3v3, 4)]
                  for v, t in a.gecerli],
        "bozuk": [round(v - a.baslangic, 4) for v in a.bozuk_varis],
    }
