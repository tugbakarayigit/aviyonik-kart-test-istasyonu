"""Donanım soyutlama katmanı (HAL).

Test motoru ölçü aletleriyle ve kartla YALNIZCA buradaki arayüzler üzerinden konuşur.
Sanal testten gerçek karta geçerken test motoru ve test tanımları değişmez;
sadece bu dosyadaki sınıflar değiştirilir (ya da yenileri eklenir).

    Arayüz         Sanal uygulama              Gerçek donanım uygulaması
    ------------   -------------------------   ----------------------------------------
    Multimetre     SanalMultimetre             ScpiMultimetre (taslak, SCPI + röle kartı)
    GucKaynagi     SanalGucKaynagi             ScpiGucKaynagi (taslak)
    DUTBaglantisi  UdpDUTBaglantisi            UdpDUTBaglantisi (ESP32 Wi-Fi) ya da
                                               SeriDUTBaglantisi (USB seri, pyserial)

HIL (donanım döngüde) ortamı: gerçek ESP32 + MPU kartı USB seri üzerinden bağlanır.
Prototipte röle kartı ve SCPI cihazları olmadığı için ölçümler operatöre sorulur (ElleMultimetre);
kartın kendi ADC'si ise ölçü aleti yerine KULLANILMAZ (kart kendini ölçerse arızasını gizleyebilir).
"""

import json
import queue
import socket
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass


# ============================================================================
# Arayüzler
# ============================================================================
class DUTBaglantisi(ABC):
    """Kartın yazılımıyla haberleşme: komut gönderme ve telemetri alma."""

    @abstractmethod
    def komut(self, metin: str, zaman_asimi: float = 1.0) -> dict | None:
        """Komutu gönderir; yanıtı sözlük olarak döndürür, yanıt yoksa None."""

    @abstractmethod
    def telemetri_temizle(self) -> None:
        """Bekleyen eski telemetri paketlerini atar."""

    @abstractmethod
    def telemetri_bekle(self, zaman_asimi: float) -> tuple[float, bytes] | None:
        """Bir paket gelene kadar bekler: (varış_zamanı, ham_baytlar) ya da None."""

    def telemetri_topla(self, sure: float) -> list[tuple[float, bytes]]:
        """Belirtilen süre boyunca gelen bütün paketleri varış zamanlarıyla toplar."""
        bitis = time.monotonic() + sure
        paketler = []
        while (kalan := bitis - time.monotonic()) > 0:
            p = self.telemetri_bekle(min(kalan, 0.2))
            if p is not None:
                paketler.append(p)
        return paketler

    def gozlemci_ekle(self, fonksiyon) -> None:
        """Her telemetri paketi geldiğinde fonksiyon(varış_zamanı, baytlar) çağrılır (ör. canlı grafik)."""
        if not hasattr(self, "_gozlemciler"):
            self._gozlemciler = []
        self._gozlemciler.append(fonksiyon)

    def kapat(self) -> None:
        pass


class Multimetre(ABC):
    """Test noktalarında gerilim ve direnç ölçümü (TP seçimi fikstürdeki röleyle)."""

    @abstractmethod
    def gerilim_olc(self, tp: str) -> float:
        """TP ile TP3 (GND) arasındaki DC gerilim (V)."""

    @abstractmethod
    def direnc_olc(self, tp: str) -> float:
        """Güç kapalıyken TP ile GND arasındaki direnç (Ω)."""


class GucKaynagi(ABC):
    """Karta besleme veren, akım sınırlı laboratuvar güç kaynağı."""

    @abstractmethod
    def ac(self, gerilim: float = 5.0, akim_siniri_ma: float = 300.0) -> None: ...

    @abstractmethod
    def kapat(self) -> None: ...

    @abstractmethod
    def akim_olc(self) -> float:
        """Kartın çektiği akım (mA)."""


@dataclass
class Istasyon:
    """Test motoruna verilen donanım paketi."""
    dut: DUTBaglantisi
    multimetre: Multimetre
    guc: GucKaynagi
    ortam: str            # "sanal" ya da "fiziksel"

    @property
    def sanal(self) -> bool:
        return self.ortam == "sanal"

    def kapat(self):
        self.dut.kapat()


class OlcumHatasi(Exception):
    """Ölçü aleti veya kart beklenen yanıtı vermediğinde fırlatılır."""


class OlcumYapilmadi(Exception):
    """Operatör ölçümü yapmadı (ör. ölçü aleti yok). Test KALDI değil UYGULANMADI sayılır."""


# ============================================================================
# UDP bağlantısı: hem sanal kart hem de aynı protokolü konuşan gerçek ESP32 için
# ============================================================================
class UdpDUTBaglantisi(DUTBaglantisi):
    """Telemetri soketi arka planda sürekli dinlenir: paketler kuyruğa alınır ve gözlemcilere iletilir.
    Böylece test motoru beklemediği anlarda da (ör. arayüzdeki canlı grafik için) veri akar."""

    KUYRUK_SINIRI = 2000                     # ~200 s'lik telemetri; dolarsa en eski paket atılır

    def __init__(self, ip="127.0.0.1", komut_port=5005, tele_port=5006):
        self.adres = (ip, komut_port)
        self.komut_soket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.tele_soket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.tele_soket.bind(("0.0.0.0", tele_port))
        except OSError as e:
            raise OlcumHatasi(
                f"Telemetri portu {tele_port} kullanımda. izle.py ya da başka bir istasyon açıksa kapatın.") from e
        self.tele_soket.settimeout(0.2)
        self._kuyruk = queue.Queue(maxsize=self.KUYRUK_SINIRI)
        self._gozlemciler = []
        self._calisiyor = True
        self._kilit = threading.Lock()       # komutlar aynı anda tek iş parçacığından gitsin
        self._dinleyici = threading.Thread(target=self._dinle, daemon=True)
        self._dinleyici.start()

    def _dinle(self):
        while self._calisiyor:
            try:
                veri, _ = self.tele_soket.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                break
            paket = (time.monotonic(), veri)
            try:
                self._kuyruk.put_nowait(paket)
            except queue.Full:
                try:
                    self._kuyruk.get_nowait()
                except queue.Empty:
                    pass
                self._kuyruk.put_nowait(paket)
            for g in list(self._gozlemciler):
                try:
                    g(*paket)
                except Exception:            # gözlemci hatası telemetriyi durdurmasın
                    pass

    def komut(self, metin, zaman_asimi=1.0):
        with self._kilit:
            self.komut_soket.settimeout(zaman_asimi)
            self.komut_soket.sendto(metin.encode("ascii"), self.adres)
            try:
                veri, _ = self.komut_soket.recvfrom(4096)
            except socket.timeout:
                return None
        return json.loads(veri.decode("utf-8"))

    def telemetri_temizle(self):
        try:
            while True:
                self._kuyruk.get_nowait()
        except queue.Empty:
            pass

    def telemetri_bekle(self, zaman_asimi):
        try:
            return self._kuyruk.get(timeout=max(0.0, zaman_asimi))
        except queue.Empty:
            return None

    def kapat(self):
        self._calisiyor = False
        self._dinleyici.join(timeout=1.0)
        self.komut_soket.close()
        self.tele_soket.close()


# ============================================================================
# Sanal ölçü aletleri: ölçümleri simülatörün OLC_* komutlarıyla alır
# ============================================================================
def _olcum_komutu(dut: DUTBaglantisi, metin: str, anahtar: str) -> float:
    yanit = dut.komut(metin)
    if yanit is None:
        raise OlcumHatasi(f"'{metin}' için ölçü aleti yanıt vermedi")
    if yanit.get("durum") != "OK":
        raise OlcumHatasi(f"'{metin}' hatası: {yanit.get('hata')}")
    return float(yanit[anahtar])


class SanalMultimetre(Multimetre):
    def __init__(self, dut: DUTBaglantisi):
        self.dut = dut

    def gerilim_olc(self, tp):
        return _olcum_komutu(self.dut, f"OLC_GERILIM {tp}", "gerilim_v")

    def direnc_olc(self, tp):
        return _olcum_komutu(self.dut, f"OLC_DIRENC {tp}", "direnc_ohm")


class SanalGucKaynagi(GucKaynagi):
    """Gücü açmak, sanal kartı yeniden başlatmak (RESET) olarak taklit edilir."""

    def __init__(self, dut: DUTBaglantisi):
        self.dut = dut
        self.acik = True

    def ac(self, gerilim=5.0, akim_siniri_ma=300.0):
        # Kart o an açılıyorsa komutu kabul etmez; birkaç kez denenir.
        # Kart hiç yanıt vermiyorsa (ör. kısa devre) bu normaldir: güç yine "açılmış" sayılır.
        for _ in range(4):
            if self.dut.komut("RESET", zaman_asimi=0.5) is not None:
                break
        self.acik = True

    def kapat(self):
        self.acik = False

    def akim_olc(self):
        return _olcum_komutu(self.dut, "OLC_AKIM", "akim_ma")


# ============================================================================
# Gerçek donanım için taslaklar (kart üretildiğinde doldurulacak)
# ============================================================================
class ScpiMultimetre(Multimetre):
    """Taslak: SCPI destekli masaüstü multimetre (ör. pyvisa ile USB/LAN).

    TP seçimi fikstürdeki bir röle kartıyla yapılır:
        self.role.sec(tp); deger = float(self.cihaz.query("MEAS:VOLT:DC?"))
    """

    def gerilim_olc(self, tp):
        raise NotImplementedError("Fiziksel test aşamasında uygulanacak")

    def direnc_olc(self, tp):
        raise NotImplementedError("Fiziksel test aşamasında uygulanacak")


class ScpiGucKaynagi(GucKaynagi):
    """Taslak: SCPI destekli güç kaynağı. ör. 'VOLT 5.0', 'CURR 0.3', 'OUTP ON', 'MEAS:CURR?'."""

    def ac(self, gerilim=5.0, akim_siniri_ma=300.0):
        raise NotImplementedError("Fiziksel test aşamasında uygulanacak")

    def kapat(self):
        raise NotImplementedError("Fiziksel test aşamasında uygulanacak")

    def akim_olc(self):
        raise NotImplementedError("Fiziksel test aşamasında uygulanacak")


class SeriDUTBaglantisi(DUTBaglantisi):
    """Gerçek kart: USB seri (ESP32 DevKit üzerindeki USB-UART çipi, ör. /dev/ttyUSB0).

    Hatta ikili telemetri paketleri ve JSON yanıt satırları karışık gelir; SeriAkisCozucu ayırır.
    Kablo çıkarılıp takılırsa (direnç ölçümü için güç kesilirken) bağlantı kendiliğinden yeniden kurulur.
    """

    KUYRUK_SINIRI = 2000

    def __init__(self, port="/dev/ttyUSB0", baud=115200):
        try:
            import serial                                   # pyserial
        except ImportError as e:
            raise OlcumHatasi("pyserial kurulu değil: pip install pyserial") from e
        from .seri_akis import SeriAkisCozucu
        self._serial = serial
        self.port, self.baud = port, baud
        self._cozucu = SeriAkisCozucu()
        self._kuyruk = queue.Queue(maxsize=self.KUYRUK_SINIRI)
        self._yanitlar = queue.Queue()
        self._gozlemciler = []
        self._kilit = threading.Lock()
        self._calisiyor = True
        self._duraklat = False                              # True: operatör USB'yi çıkardı, yeniden açma
        self.son_olay = None                                # ör. {"olay": "ACILIS", ...}
        self.bagli = threading.Event()
        self._s = None
        self._ac()                                          # ilk açılış başarısızsa hemen haber ver
        self._ilk_veri = threading.Event()
        self._okuyucu = threading.Thread(target=self._oku, daemon=True)
        self._okuyucu.start()
        # Port açılırken ESP32 çoğu zaman yeniden başlar (USB-UART çipinin DTR/RTS hattı).
        # Kart açılıp ilk veriyi gönderene kadar bekle; yoksa ilk komut kaybolur.
        self._ilk_veri.wait(3.0)

    def _port_bul(self):
        """USB çıkarılıp takılınca Linux aynı kartı /dev/ttyUSB1 gibi yeni bir adla tanıyabilir."""
        import glob
        import os
        if os.path.exists(self.port) or not self.port.startswith("/dev/ttyUSB"):
            return self.port
        adaylar = sorted(glob.glob("/dev/ttyUSB*"))
        return adaylar[0] if adaylar else self.port

    def _ac(self):
        s = self._serial.Serial()
        s.port, s.baudrate, s.timeout = self._port_bul(), self.baud, 0.05
        s.dtr = False                                       # DTR/RTS kartı resetlemesin / boot moduna sokmasın
        s.rts = False
        try:
            s.open()
        except (self._serial.SerialException, OSError) as e:
            raise OlcumHatasi(f"{s.port} açılamadı: {e}. Kart takılı mı? Seri monitör açık mı?") from e
        self._s = s
        self.acik_port = s.port
        self._cozucu = type(self._cozucu)()
        self.bagli.set()

    def _oku(self):
        while self._calisiyor:
            if self._s is None:                             # kablo çıkmış: yeniden bağlanmayı dene
                if self._duraklat:
                    time.sleep(0.1)
                    continue
                try:
                    self._ac()
                except OlcumHatasi:
                    time.sleep(0.5)
                continue
            try:
                # Bekleyen bayt kadar oku: read(512) zaman aşımını (50 ms) bekleyip her yanıta yapay gecikme ekliyordu
                veri = self._s.read(max(1, self._s.in_waiting))
            except (self._serial.SerialException, OSError, TypeError):
                self.bagli.clear()
                try:
                    self._s.close()
                except Exception:
                    pass
                self._s = None
                continue
            if not veri:
                continue
            varis = time.monotonic()
            for tur, nesne in self._cozucu.besle(veri):
                self._ilk_veri.set()
                if tur == "paket":
                    self._paket_ekle((varis, nesne))
                elif "komut" in nesne:
                    self._yanitlar.put(nesne)
                else:
                    self.son_olay = nesne

    def _paket_ekle(self, paket):
        try:
            self._kuyruk.put_nowait(paket)
        except queue.Full:
            try:
                self._kuyruk.get_nowait()
            except queue.Empty:
                pass
            self._kuyruk.put_nowait(paket)
        for g in list(self._gozlemciler):
            try:
                g(*paket)
            except Exception:
                pass

    def komut(self, metin, zaman_asimi=1.0):
        ad = metin.strip().upper().split()[0] if metin.strip() else ""
        with self._kilit:
            while not self._yanitlar.empty():               # eski, geç kalmış yanıtları at
                self._yanitlar.get_nowait()
            if self._s is None:
                return None
            try:
                self._s.write((metin.strip() + "\n").encode("ascii"))
            except (self._serial.SerialException, OSError):
                return None
            son = time.monotonic() + zaman_asimi
            while (kalan := son - time.monotonic()) > 0:
                try:
                    y = self._yanitlar.get(timeout=kalan)
                except queue.Empty:
                    return None
                if y.get("komut") == ad:
                    return y
        return None

    def telemetri_temizle(self):
        try:
            while True:
                self._kuyruk.get_nowait()
        except queue.Empty:
            pass

    def telemetri_bekle(self, zaman_asimi):
        try:
            return self._kuyruk.get(timeout=max(0.0, zaman_asimi))
        except queue.Empty:
            return None

    def baglanti_bekle(self, zaman_asimi: float) -> bool:
        return self.bagli.wait(zaman_asimi)

    def baglantiyi_kes(self):
        """Operatör USB'yi çıkarmadan önce portu kapat: eski bağlantı açık kalırsa
        Linux yeniden takılan kartı başka bir adla (/dev/ttyUSB1) tanır."""
        self._duraklat = True
        with self._kilit:
            self.bagli.clear()
            s, self._s = self._s, None
            if s is not None:
                try:
                    s.close()
                except Exception:
                    pass

    def yeniden_baglan(self, zaman_asimi: float) -> bool:
        """USB takıldıktan sonra portu (gerekirse yeni adıyla) yeniden açar."""
        self._duraklat = False
        return self.bagli.wait(zaman_asimi)

    def kapat(self):
        self._calisiyor = False
        self._okuyucu.join(timeout=1.0)
        if self._s is not None:
            self._s.close()


# ============================================================================
# HIL ölçü aletleri: operatör multimetreyle ölçer, değeri istasyona girer
# ============================================================================
# Breadboard prototipinde test noktalarının yeri (ATP Rev C, Ek: prototip TP haritası)
TP_YERLERI = {
    "TP1": "+5V: ESP32 üstündeki VIN lehim noktası",
    "TP2": "+3V3: sensör VCC sütunu (h1 deliği)",
    "TP3": "GND: mavi (−) hat",
    "TP4": "SDA: sensör SDA sütunu (h4 deliği)",
    "TP5": "SCL: sensör SCL sütunu (h3 deliği)",
    "TP6": "LED anodu: LED'in uzun bacağının sütunu (j16 deliği)",
    "TP7": "UART TX: ESP32 TX0 sütunu (h48 deliği)",
    "TP8": "UART RX: ESP32 RX0 sütunu (h49 deliği)",
}


def _sayi_oku(metin):
    if metin is None or not str(metin).strip():
        return None
    return float(str(metin).strip().replace(",", "."))


class ElleMultimetre(Multimetre):
    """Ölçümü operatöre sorar. sor(mesaj) -> girilen metin (boş/None: ölçülmedi)."""

    def __init__(self, sor):
        self.sor = sor

    def _iste(self, mesaj):
        while True:
            yanit = self.sor(mesaj)
            try:
                deger = _sayi_oku(yanit)
            except ValueError:
                mesaj = "Sayı girilmeli (ör. 3,29). " + mesaj.split(". ", 1)[-1]
                continue
            if deger is None:
                raise OlcumYapilmadi("operatör ölçüm girmedi")
            return deger

    def gerilim_olc(self, tp):
        return self._iste(f"Multimetre DC V: kırmızı uç {TP_YERLERI.get(tp, tp)}, siyah uç GND. "
                          f"{tp} gerilimini volt olarak girin (ölçmeyecekseniz boş bırakın):")

    def direnc_olc(self, tp):
        return self._iste(f"USB kablosu ÇIKARILMIŞ olmalı. Multimetre Ω: {TP_YERLERI.get(tp, tp)} ile GND arası. "
                          f"{tp} direncini ohm olarak girin (MΩ ise ör. 1500000; boş = ölçülmedi):")


class HilGucKaynagi(GucKaynagi):
    """Prototipte besleme USB'den gelir. 'Güç kapat' = operatör USB'yi çıkarır, 'aç' = takar ve kart yeniden başlar."""

    def __init__(self, dut: SeriDUTBaglantisi, sor):
        self.dut, self.sor = dut, sor
        self.acik = True

    def ac(self, gerilim=5.0, akim_siniri_ma=300.0):
        if not self.acik or not self.dut.bagli.is_set():
            self.sor("USB kablosunu karta takın, sonra Tamam'a basın.")
            if not self.dut.yeniden_baglan(10.0):
                raise OlcumHatasi("USB takıldıktan sonra 10 s içinde seri port görünmedi")
            time.sleep(0.2)
        # Kartı yeniden başlatarak "güç verme" anını tekrarlanabilir yap (açılış süresi COM-01'de ölçülür)
        for deneme in range(2):
            for _ in range(3):
                if self.dut.komut("RESET", zaman_asimi=1.0) is not None:
                    break
            if self.dut.telemetri_bekle(3.0) is not None:
                break
            # Kart çalışmıyor: USB takılırken DTR/RTS hattı ESP32'yi indirme (boot) moduna sokmuş olabilir
            if deneme == 0:
                self.sor("Kart telemetri göndermiyor. ESP32 üzerindeki EN (RST) düğmesine bir kez basın, "
                         "sonra Tamam'a basın.")
        self.acik = True

    def kapat(self):
        if self.acik:
            self.dut.baglantiyi_kes()
            self.sor("Güç kesilecek: USB kablosunu karttan ÇIKARIN, sonra Tamam'a basın.")
        self.acik = False

    def akim_olc(self):
        yanit = self.sor("USB akım ölçerdeki değeri mA olarak girin (ölçer yoksa boş bırakın):")
        deger = _sayi_oku(yanit)
        if deger is None:
            raise OlcumYapilmadi("akım ölçer yok")
        return deger


# ============================================================================
# Fabrika: ortam adına göre doğru sınıfları bir araya getirir
# ============================================================================
def _konsol_sor(mesaj):
    return input(f"\n  >> {mesaj}\n     ")


def istasyon_olustur(ortam="sanal", ip="127.0.0.1", komut_port=5005, tele_port=5006,
                     port="/dev/ttyUSB0", sor=None) -> Istasyon:
    if ortam == "sanal":
        dut = UdpDUTBaglantisi(ip, komut_port, tele_port)
        return Istasyon(dut, SanalMultimetre(dut), SanalGucKaynagi(dut), "sanal")
    if ortam == "fiziksel":
        # Gerçek kart üretildiğinde yalnızca bu satırlar doldurulacak:
        dut = UdpDUTBaglantisi(ip, komut_port, tele_port)   # ya da SeriDUTBaglantisi(...)
        return Istasyon(dut, ScpiMultimetre(), ScpiGucKaynagi(), "fiziksel")
    if ortam == "hil":
        sor = sor or _konsol_sor
        dut = SeriDUTBaglantisi(port)
        return Istasyon(dut, ElleMultimetre(sor), HilGucKaynagi(dut, sor), "hil")
    raise ValueError(f"Bilinmeyen ortam: {ortam}")
