"""ATP Rev C test tanımları: her test için ölçüm fonksiyonu, kabul sınırları ve olası arıza nedeni.

Bu dosya ATP belgesinin koddaki karşılığıdır. Sınırlar burada tek bir yerde tutulur;
ATP değişirse yalnızca bu tablo güncellenir.
"""

import math
import re
import statistics
import time
from dataclasses import dataclass
from typing import Callable

import protokol as p

ATP_REVIZYON = "C"
# Rev C (HIL prototipi): SNS-01 MPU-6500 ailesini (0x70) de kabul eder; SNS-02 sınırı sensör tipine göre
# (MPU-6050 ±14 %, MPU-6500 veri sayfası ±50 %). Elle yapılmayan ölçümler UYGULANMADI sayılır.
GECERLI_KIMLIKLER = {"0x68": "MPU-6050", "0x70": "MPU-6500"}
SELFTEST_SINIRI = {"MPU-6050": 14.0, "MPU-6500": 50.0}


@dataclass
class Olcum:
    deger: object                  # sayı, sayı listesi ya da metin
    gecti: bool | None = None      # None ise alt/üst sınıra göre karar verilir
    detay: str = ""


@dataclass
class TestTanimi:
    __test__ = False                 # pytest bunu test sınıfı sanmasın
    id: str
    ad: str
    grup: str
    tp: str
    alt: float | None
    ust: float | None
    birim: str
    kritik: bool
    ortam: str                                 # "S/F" (her iki ortam) ya da "F" (sadece fiziksel)
    olc: Callable | None
    neden: Callable | None = None              # KALDI durumunda olası neden
    kriter_metni: str | None = None            # sınırların okunabilir hâli (özel durumlar için)
    basamak: int = 2

    def kriter(self) -> str:
        if self.kriter_metni:
            return self.kriter_metni
        b = f" {self.birim}" if self.birim else ""
        if self.alt is not None and self.ust is not None:
            if self.alt == -self.ust:
                return f"± {sayi(self.ust, self.basamak)}{b}"
            return f"{sayi(self.alt, self.basamak)} – {sayi(self.ust, self.basamak)}{b}"
        if self.alt is not None:
            return f"≥ {sayi(self.alt, self.basamak)}{b}"
        if self.ust is not None:
            return f"≤ {sayi(self.ust, self.basamak)}{b}"
        return "—"


def sayi(x, basamak=2) -> str:
    """Sayıyı Türkçe ondalık virgülle yazar."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    if isinstance(x, (list, tuple)):
        return " / ".join(sayi(v, basamak) for v in x)
    if isinstance(x, str):
        return x
    return f"{x:.{basamak}f}".replace(".", ",")


def gecerli_mi(x) -> bool:
    return x is not None and not (isinstance(x, float) and math.isnan(x))


# ============================================================================
# Ölçüm fonksiyonları (b: test bağlamı, bkz. motor.Baglam)
# ============================================================================
def direnc(tp):
    def olc(b):
        b.ist.guc.kapat()                       # direnç ölçümü güç kapalıyken yapılır
        return Olcum(b.ist.multimetre.direnc_olc(tp))
    return olc


def gerilim(*tpler):
    def olc(b):
        d = [b.ist.multimetre.gerilim_olc(tp) for tp in tpler]
        return Olcum(d[0] if len(d) == 1 else d)
    return olc


def akim(b):
    b.ist.guc.ac(5.0, 300.0)
    b.ist.dut.telemetri_temizle()
    b.guc_acilis = time.monotonic()
    time.sleep(0.3)                             # açılış akım sıçramasının geçmesini bekle
    return Olcum(b.ist.guc.akim_olc())


def baglanti(b):
    # Paketler varış zamanlarıyla kuyrukta bekler; süre güç verildiği andan ilk geçerli pakete kadar ölçülür.
    # Arada operatör elle ölçüm yaptıysa (HIL) 5 s dolmuş olabilir: kuyruğa yine de en az 0,5 s bakılır.
    acilis = b.guc_acilis or time.monotonic()
    son = max(acilis + 5.0, time.monotonic() + 0.5)
    while time.monotonic() < son:
        paket = b.ist.dut.telemetri_bekle(son - time.monotonic())
        if paket is None:
            break
        try:
            p.coz(paket[1])
        except p.PaketHatasi:
            continue
        gecen = paket[0] - acilis
        if gecen > 5.0:
            break
        return Olcum(gecen)
    detay = "güç verildikten sonra 5 s içinde geçerli paket gelmedi"
    cozucu = getattr(b.ist.dut, "_cozucu", None)
    if cozucu is not None:                       # HIL: hatta bayt geldi mi? (ROM mesajı = kart boot modunda)
        detay += f"; seri hatta {cozucu.atlanan} tanınmayan bayt"
    return Olcum(None, detay=detay)


def kimlik(b):
    y = b.ist.dut.komut("KIMLIK")
    if y is None:
        return Olcum("yanıt yok", gecti=False)
    kart_seri = y.get("seri_no", "")
    b.firmware = y.get("firmware")
    format_dogru = bool(re.fullmatch(r"IMU-\d{4}-\d{4}", kart_seri))
    if b.beklenen_seri and kart_seri != b.beklenen_seri:
        return Olcum(kart_seri, gecti=False, detay=f"etiketteki seri no: {b.beklenen_seri}")
    b.seri_no = kart_seri if format_dogru else b.seri_no
    return Olcum(kart_seri, gecti=format_dogru, detay=f"firmware {y.get('firmware')}")


def analiz(alan, **kw):
    """30 s'lik telemetri kaydından bir değer okur (kayıt ilk kullanımda bir kez yapılır)."""
    def olc(b):
        a = b.analiz()
        return Olcum(alan(a), **kw) if callable(alan) else Olcum(getattr(a, alan))
    return olc


def paket_boyu(b):
    a = b.analiz()
    return Olcum(a.boy_hatali, detay=f"{a.toplam} paketin {a.toplam - a.boy_hatali}'i {p.PAKET_BOYU} bayt")


def gecikme(b):
    sureler = []
    for _ in range(20):
        t0 = time.perf_counter()
        if b.ist.dut.komut("PING", zaman_asimi=0.5) is None:
            return Olcum(None, detay="PING yanıtsız")
        sureler.append((time.perf_counter() - t0) * 1000)
    return Olcum(statistics.fmean(sureler),
                 detay=f"20 PING, en yüksek {max(sureler):.1f} ms, paket aralığı sapması "
                       f"{b.analiz().aralik_std_ms:.1f} ms")


def whoami(b):
    for deneme in range(1, 4):                  # I2C okumaları 3 kez denenir
        y = b.ist.dut.komut("WHOAMI")
        if y and y.get("durum") == "OK":
            d = y["deger"]
            b.sensor = GECERLI_KIMLIKLER.get(d)
            return Olcum(d, gecti=d in GECERLI_KIMLIKLER,
                         detay=f"{deneme}. denemede okundu" + (f", {b.sensor}" if b.sensor else ""))
        b.son_whoami_hata = (y or {}).get("hata", "YANIT_YOK")
    return Olcum(b.son_whoami_hata, gecti=False, detay="3 denemede de okunamadı")


def selftest(b):
    y = b.ist.dut.komut("SELFTEST")
    if not y or y.get("durum") != "OK":
        return Olcum(None, detay=(y or {}).get("hata", "yanıt yok"))
    s = y["sapma_yuzde"]
    en = max(s, key=lambda k: abs(s[k]))
    sensor = y.get("sensor") or getattr(b, "sensor", None) or "MPU-6050"
    sinir = SELFTEST_SINIRI.get(sensor, 14.0)
    return Olcum(abs(s[en]), gecti=abs(s[en]) <= sinir,
                 detay=f"en büyük sapma {en} ekseninde ({s[en]:+.1f} %), {sensor} sınırı %{sinir:.0f}")


def ivme_z(b):
    a = b.analiz()
    return Olcum(a.ortalama("az"),
                 detay=f"ax={a.ortalama('ax'):+.3f} g, ay={a.ortalama('ay'):+.3f} g, "
                       f"{a.sensor_ornek} örnek")


def led(komut, tp="TP6"):
    def olc(b):
        y = b.ist.dut.komut(komut)
        if not y or y.get("durum") != "OK":
            return Olcum(None, detay=f"{komut} yanıtsız")
        time.sleep(0.1)
        return Olcum(b.ist.multimetre.gerilim_olc(tp))
    return olc


def yeniden_baslatma(b):
    b.ist.dut.telemetri_temizle()
    t0 = time.monotonic()
    if b.ist.dut.komut("RESET") is None:
        return Olcum(None, detay="RESET yanıtsız")
    son = t0 + 6.0
    while (kalan := son - time.monotonic()) > 0:
        paket = b.ist.dut.telemetri_bekle(kalan)
        if paket is None:
            break
        try:
            t = p.coz(paket[1])
        except p.PaketHatasi:
            continue
        if t.sira_no < 50:                      # yeniden başlayan kartın sayacı sıfırdan başlar
            return Olcum(paket[0] - t0)
    return Olcum(None, detay="yeniden başlatmadan sonra telemetri gelmedi")


# ============================================================================
# Olası arıza nedenleri (yalnızca KALDI durumunda gösterilir)
# ============================================================================
def n_sht(hat, bilesenler):
    return lambda o: (f"{hat}–GND arası {sayi(o.deger)} Ω: {hat} hattında kısa devre var. "
                      f"{bilesenler} ve lehim köprülerini kontrol et. Karta enerji verilmedi.")


def n_akim(o):
    if not gecerli_mi(o.deger):
        return "Akım ölçülemedi: güç kaynağı bağlantısını kontrol et."
    if o.deger > 120:
        return f"Akım {sayi(o.deger, 1)} mA (yüksek): kısa devre, ters takılmış tantal kondansatör ya da arızalı ESP32."
    return f"Akım {sayi(o.deger, 1)} mA (düşük): ESP32 çalışmıyor ya da J1 besleme bağlantısı kopuk."


def n_5v(o):
    return (f"Giriş {sayi(o.deger)} V: güç kaynağı ayarı, J1 bağlantısı ya da kablo kaybı. "
            "Gerilim çok düşükse kaynak akım sınırında olabilir (kısa devre).")


def n_3v3(o):
    if gecerli_mi(o.deger) and o.deger < 3.20:
        return (f"3V3 = {sayi(o.deger)} V (düşük): AMS1117 (U3) arızalı ya da aşırı yüklenmiş, "
                "C1 eksik olabilir. Bu gerilimde sensör ve ESP32 güvenilir çalışmaz.")
    return f"3V3 = {sayi(o.deger)} V (yüksek): yanlış regülatör takılmış olabilir (ör. 5 V çıkışlı)."


def n_baglanti(o):
    return ("Kart güç aldıktan sonra telemetri göndermiyor: firmware yüklenmemiş, EN hattı (R3/C6) "
            "hatalı ya da ağ/IP ayarı yanlış.")


def n_hiz(o):
    return (f"Paket hızı {sayi(o.deger)} Hz (beklenen 10 Hz): kartın gönderim döngüsü aksıyor "
            "ya da paketler yolda kayboluyor.")


def n_boy(o):
    return (f"{o.deger} paketin boyu {p.PAKET_BOYU} bayt değil: protokol sürümü uyuşmuyor "
            "ya da paketler kesiliyor.")


def n_crc(o):
    return (f"CRC hatası %{sayi(o.deger, 1)}: haberleşme hattında gürültü ya da bozuk bağlantı olabilir; "
            "kabloyu, konnektörü ve GND bağlantısını kontrol et.")


def n_kayip(o):
    return (f"Paket kaybı %{sayi(o.deger, 1)}: ağ tıkanıklığı, zayıf kablosuz bağlantı ya da "
            "alıcı tarafta tampon taşması olabilir.")


def n_sira(o):
    return (f"{o.deger} sıra numarası tutarsızlığı: paketler kaybolmadan sıra numarası atlıyor. "
            "Bu, kart yazılımındaki sayaç hatasıdır (donanım değil).")


def n_gecikme(o):
    return (f"Komut gecikmesi {sayi(o.deger, 1)} ms: ağ yoğun ya da kart yazılımı komutları "
            "geç işliyor (ana döngü tıkanıyor olabilir).")


def n_seviye(hat):
    return lambda o: (f"{hat} boşta seviyesi {sayi(o.deger)} V: pull-up direnci eksik, hat kısa devre "
                      "ya da ESP32 pini yanlış ayarlanmış.")


def n_seri(o):
    if o.detay.startswith("etiketteki"):
        return (f"Kartın yazılımındaki seri no '{o.deger}', {o.detay} ile eşleşmiyor: yanlış kart takılmış "
                "ya da kart yanlış numarayla programlanmış.")
    return f"Seri numarası '{o.deger}' IMU-YYYY-NNNN formatında değil: kart programlanırken numara yazılmamış."


def n_whoami(o):
    if o.deger == "I2C_NACK":
        return ("Sensör I2C üzerinden yanıt vermiyor (NACK): SDA/SCL hattında kopukluk, "
                "R1/R4 pull-up eksik ya da U2 (QFN) lehimi hatalı.")
    if o.deger == "ZAMAN_ASIMI":
        return ("Sensör 3 denemede de zamanında yanıt vermedi: SDA/SCL hattında kopukluk ya da gevşek temas "
                "(ESP32 kopuk hattı çoğu zaman NACK yerine zaman aşımı olarak bildirir), U2 beslemesi, "
                "C4/C5 ya da sensör arızası.")
    if o.deger == "YANIT_YOK":
        return "Kart WHOAMI komutuna yanıt vermedi: firmware takılmış olabilir."
    return (f"Sensör kimliği {o.deger} (beklenen 0x68 ya da 0x70): yanlış sensör takılmış ya da AD0 bacağı "
            "yanlış bağlı (AD0=1 ise adres 0x69 olur).")


def n_selftest(o):
    if not gecerli_mi(o.deger):
        return f"Self-test yapılamadı ({o.detay}): sensöre erişilemiyor."
    return (f"Self-test sapması %{sayi(o.deger, 1)} ({o.detay.split(', ')[-1]}): sensörün mekanik yapısı hasarlı. "
            "U2 değiştirilmeli.")


def n_veri_yok(asil):
    def f(o):
        if not gecerli_mi(o.deger) or (isinstance(o.deger, list) and not all(map(gecerli_mi, o.deger))):
            return "Geçerli sensör verisi yok: sensör hiç okunamadı."
        return asil(o)
    return f


n_ivme = n_veri_yok(lambda o: (f"Z ekseni {sayi(o.deger, 3)} g (beklenen 1 g): kart yatay değil "
                               "ya da ivmeölçer arızalı/kalibrasyonsuz."))
n_gyro0 = n_veri_yok(lambda o: f"Jiroskop sıfır noktası {sayi(o.deger)} °/s: kart hareket ediyor ya da jiroskop arızalı.")
n_ivme_gurultu = n_veri_yok(lambda o: f"İvme gürültüsü {sayi(o.deger, 4)} g: titreşimli ortam, besleme gürültüsü ya da C4/C5 hatalı.")
n_gyro_gurultu = n_veri_yok(lambda o: f"Jiroskop gürültüsü {sayi(o.deger)} °/s: titreşim, besleme gürültüsü ya da sensör arızası.")
n_donmus = n_veri_yok(lambda o: (f"{o.deger} örnek art arda birebir aynı: sensör kilitlenmiş ya da "
                                 "firmware eski veriyi tekrar gönderiyor."))
n_sicaklik = n_veri_yok(lambda o: f"Sensör sıcaklığı {sayi(o.deger, 1)} °C: ortam koşulu dışında ya da sıcaklık sensörü arızalı.")


def n_sensor_hata(o):
    return (f"Sensör okumalarının %{sayi(o.deger, 1)}'i hatalı/zaman aşımına uğradı: I2C hattı gürültülü "
            "ya da uzun, pull-up değerleri uygun değil veya U2 arızalı.")


def n_led_acik(o):
    return f"LED açıkken TP6 = {sayi(o.deger)} V: D1 ters takılmış, R2 yanlış değerde ya da LED pini arızalı."


def n_led_kapali(o):
    return f"LED kapalıyken TP6 = {sayi(o.deger)} V: LED kapatılamıyor; LED pini ya da firmware hatalı."


def n_reset(o):
    return "Kart yeniden başlatıldıktan sonra zamanında telemetri göndermedi: açılış süreci takılıyor."


# ============================================================================
# ATP Rev C test listesi (uygulama sırası)
# ============================================================================
G1, G2, G3, G4, G5 = "Ön kontroller", "Güç", "Haberleşme", "Sensör", "Fonksiyon"

TESTLER = [
    TestTanimi("VIS-01", "Görsel kontrol", G1, "—", None, None, "", True, "F", None,
               kriter_metni="Kusur yok"),
    TestTanimi("SHT-01", "+5V–GND kısa devre", G1, "TP1", 100, None, "Ω", True, "S/F",
               direnc("TP1"), n_sht("+5V", "C2, U3 girişi"), kriter_metni="≥ 100 Ω"),
    TestTanimi("SHT-02", "+3V3–GND kısa devre", G1, "TP2", 100, None, "Ω", True, "S/F",
               direnc("TP2"), n_sht("+3V3", "C1, C3, C4, U3 çıkışı, U1/U2"), kriter_metni="≥ 100 Ω"),

    TestTanimi("PWR-01", "Boşta besleme akımı", G2, "J1", 20, 120, "mA", True, "S/F", akim, n_akim, basamak=0),
    TestTanimi("PWR-02", "Giriş gerilimi", G2, "TP1", 4.75, 5.25, "V", True, "S/F", gerilim("TP1"), n_5v),
    TestTanimi("PWR-03", "Regülatör çıkışı", G2, "TP2", 3.20, 3.40, "V", True, "S/F", gerilim("TP2"), n_3v3),
    TestTanimi("PWR-04", "+3V3 dalgalanması", G2, "TP2", None, 50, "mVpp", False, "F", None, basamak=0),

    TestTanimi("COM-01", "Bağlantı kurulumu", G3, "J1", None, 2.0, "s", True, "S/F", baglanti, n_baglanti, basamak=1),
    TestTanimi("COM-02", "Seri numarası", G3, "—", None, None, "", False, "S/F", kimlik, n_seri,
               kriter_metni="IMU-YYYY-NNNN"),
    TestTanimi("COM-03", "Paket hızı", G3, "—", 9.5, 10.5, "Hz", False, "S/F", analiz("hiz_hz"), n_hiz),
    TestTanimi("COM-04", "Paket boyutu", G3, "—", None, 0, "paket", False, "S/F", paket_boyu, n_boy,
               kriter_metni=f"hepsi {p.PAKET_BOYU} bayt", basamak=0),
    TestTanimi("COM-05", "CRC hata oranı", G3, "—", None, 1.0, "%", False, "S/F", analiz("crc_yuzde"), n_crc, basamak=1),
    TestTanimi("COM-06", "Paket kaybı", G3, "—", None, 1.0, "%", False, "S/F", analiz("kayip_yuzde"), n_kayip, basamak=1),
    TestTanimi("COM-07", "Sıra numarası bütünlüğü", G3, "—", None, 0, "", False, "S/F",
               analiz("sira_tutarsizlik"), n_sira, kriter_metni="0 tutarsızlık", basamak=0),
    TestTanimi("COM-08", "Komut gecikmesi", G3, "—", None, 50, "ms", False, "S/F", gecikme, n_gecikme, basamak=1),
    TestTanimi("UART-01", "UART boşta seviyesi", G3, "TP7, TP8", 3.00, 3.40, "V", False, "S/F",
               gerilim("TP7", "TP8"), n_seviye("UART")),

    TestTanimi("SNS-01", "Sensör algılama (I2C)", G4, "—", None, None, "", True, "S/F", whoami, n_whoami,
               kriter_metni="0x68 / 0x70"),
    TestTanimi("SNS-02", "Sensör self-test", G4, "—", None, 14, "%", False, "S/F", selftest, n_selftest,
               kriter_metni="|sapma| ≤ 14 % (6500: 50 %)", basamak=1),
    TestTanimi("SNS-03", "İvme doğruluğu (yatayda Z = 1 g)", G4, "—", 0.95, 1.05, "g", False, "S/F", ivme_z, n_ivme, basamak=3),
    TestTanimi("SNS-04", "Jiroskop sıfır noktası (x/y/z)", G4, "—", -20, 20, "°/s", False, "S/F",
               analiz(lambda a: [a.ortalama(e) for e in ("gx", "gy", "gz")]), n_gyro0),
    TestTanimi("SNS-05", "İvme gürültüsü (x/y/z)", G4, "—", None, 0.01, "g", False, "S/F",
               analiz(lambda a: [a.std(e) for e in ("ax", "ay", "az")]), n_ivme_gurultu, basamak=4),
    TestTanimi("SNS-06", "Jiroskop gürültüsü (x/y/z)", G4, "—", None, 0.20, "°/s", False, "S/F",
               analiz(lambda a: [a.std(e) for e in ("gx", "gy", "gz")]), n_gyro_gurultu),
    TestTanimi("SNS-07", "Donmuş veri", G4, "—", None, 9, "örnek", False, "S/F",
               analiz("en_uzun_ayni"), n_donmus, kriter_metni="< 10 aynı örnek", basamak=0),
    TestTanimi("SNS-08", "Sıcaklık sensörü", G4, "—", 15, 45, "°C", False, "S/F",
               analiz(lambda a: a.ortalama("sicaklik")), n_sicaklik, basamak=1),
    TestTanimi("SNS-09", "Sensör okuma sürekliliği", G4, "—", None, 1.0, "%", False, "S/F",
               analiz("sensor_hata_yuzde"), n_sensor_hata, basamak=1),
    TestTanimi("I2C-01", "I2C boşta seviyesi", G4, "TP4, TP5", 3.00, 3.40, "V", False, "S/F",
               gerilim("TP4", "TP5"), n_seviye("I2C")),

    TestTanimi("FNC-01", "LED açık", G5, "TP6", 1.9, 2.3, "V", False, "S/F", led("LED_ON"), n_led_acik),
    TestTanimi("FNC-02", "LED kapalı", G5, "TP6", None, 0.2, "V", False, "S/F", led("LED_OFF"), n_led_kapali),
    TestTanimi("FNC-03", "Yeniden başlatma", G5, "—", None, 3.0, "s", False, "S/F", yeniden_baslatma, n_reset, basamak=1),
]
