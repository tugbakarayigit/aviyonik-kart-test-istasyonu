"""Donanım soyutlama katmanı (HAL).

Test motoru ölçü aletleriyle ve kartla YALNIZCA buradaki arayüzler üzerinden konuşur.
Sanal testten gerçek karta geçerken test motoru ve test tanımları değişmez;
sadece bu dosyadaki sınıflar değiştirilir (ya da yenileri eklenir).

    Arayüz         Sanal uygulama              Gerçek donanım uygulaması
    ------------   -------------------------   ----------------------------------------
    Multimetre     SanalMultimetre             ScpiMultimetre (taslak, SCPI + röle kartı)
    GucKaynagi     SanalGucKaynagi             ScpiGucKaynagi (taslak)
    DUTBaglantisi  UdpDUTBaglantisi            UdpDUTBaglantisi (ESP32 Wi-Fi) ya da
                                               SeriDUTBaglantisi (taslak, J1 üzerinden UART)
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
    """Taslak: J1 üzerinden UART (USB-UART dönüştürücü, pyserial).

    Telemetri aynı 62 baytlık paketlerle gelir; akışta 0xA55A başlığı aranarak paketler ayrılır.
    Komutlar satır sonu ('\\n') ile biten ASCII metin, yanıtlar tek satır JSON olur.
    """

    def __init__(self, port="/dev/ttyUSB0", baud=115200):
        raise NotImplementedError("Fiziksel test aşamasında uygulanacak")

    def komut(self, metin, zaman_asimi=1.0):
        raise NotImplementedError

    def telemetri_temizle(self):
        raise NotImplementedError

    def telemetri_bekle(self, zaman_asimi):
        raise NotImplementedError


# ============================================================================
# Fabrika: ortam adına göre doğru sınıfları bir araya getirir
# ============================================================================
def istasyon_olustur(ortam="sanal", ip="127.0.0.1", komut_port=5005, tele_port=5006) -> Istasyon:
    if ortam == "sanal":
        dut = UdpDUTBaglantisi(ip, komut_port, tele_port)
        return Istasyon(dut, SanalMultimetre(dut), SanalGucKaynagi(dut), "sanal")
    if ortam == "fiziksel":
        # Gerçek kart üretildiğinde yalnızca bu satırlar doldurulacak:
        dut = UdpDUTBaglantisi(ip, komut_port, tele_port)   # ya da SeriDUTBaglantisi(...)
        return Istasyon(dut, ScpiMultimetre(), ScpiGucKaynagi(), "fiziksel")
    raise ValueError(f"Bilinmeyen ortam: {ortam}")
