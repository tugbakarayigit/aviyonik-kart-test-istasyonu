"""IMU-01 test istasyonu operatör arayüzü (Tkinter).

Kullanım (önce başka bir terminalde: python3 kod/sanal_dut.py):
  python3 kod/arayuz.py
  python3 kod/arayuz.py --sure 10        # kısa telemetri kaydı (deneme için)
  python3 kod/arayuz.py --ortam hil --port /dev/ttyUSB0   # gerçek kart (HIL), ölçümler elle girilir

Ekran düzeni:
  üst   : seri no, operatör, "Testi Başlat", (sanal testte) arıza enjeksiyonu
  sol   : 29 testin listesi ve durum göstergeleri (yeşil / kırmızı / gri)
  sağ   : büyük GEÇTİ / KALDI göstergesi, "Raporu Aç", canlı telemetri grafiği
  alt   : ilerleme çubuğu ve anlık log
"""

import argparse
import collections
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import protokol as p
from istasyon import kayit
from istasyon.donanim import OlcumHatasi, istasyon_olustur
from istasyon.motor import ATLANDI, GECTI, KALDI, UYGULANMADI, TestMotoru, rapor_sozluk
from istasyon.testler import TESTLER

BEKLIYOR, CALISIYOR = "BEKLİYOR", "ÇALIŞIYOR"
SERI_DESENI = r"IMU-\d{4}-\d{4}"

# Durum -> (gösterge rengi, satır zemini)
DURUM_RENK = {
    BEKLIYOR: ("#c2c2c2", "#ffffff"),
    CALISIYOR: ("#257de0", "#e8f1fc"),
    GECTI: ("#0aac23", "#e6f4e8"),
    KALDI: ("#dc3c3d", "#fbe7e7"),
    ATLANDI: ("#8a8a8a", "#f1f1f1"),
    UYGULANMADI: ("#b5b5b5", "#f7f7f7"),
}
LACIVERT = "#1f3a5f"
GRAFIK_PENCERE_S = 10.0                   # canlı grafikte gösterilen süre


def daire(renk, boyut=14, dolu=True):
    """Treeview'de durum göstergesi olarak kullanılan küçük renkli daire."""
    img = tk.PhotoImage(width=boyut, height=boyut)
    r = boyut / 2 - 1
    satirlar = []
    for y in range(boyut):
        satir = []
        for x in range(boyut):
            d = ((x - boyut / 2 + 0.5) ** 2 + (y - boyut / 2 + 0.5) ** 2) ** 0.5
            icinde = d <= r if dolu else r - 1.6 <= d <= r
            satir.append(renk if icinde else "#ffffff")
        satirlar.append("{" + " ".join(satir) + "}")
    img.put(" ".join(satirlar))
    return img


class Arayuz:
    def __init__(self, kok: tk.Tk, ortam="sanal", ip="127.0.0.1", sure=30.0, port="/dev/ttyUSB0"):
        self.kok = kok
        self.sure = sure
        self.olaylar = queue.Queue()          # test iş parçacığından arayüze giden olaylar
        self.calisiyor = False
        self.pdf_yolu = None
        self.kayit_basladi = None              # 30 s'lik telemetri kaydının başladığı an
        self.tamamlanan = 0
        self.telemetri = collections.deque(maxlen=600)   # (varış, Telemetri) canlı grafik için

        self.ist = istasyon_olustur(ortam, ip, port=port, sor=self._sor)
        self.ist.dut.gozlemci_ekle(self._telemetri_geldi)

        kok.title("IMU-01 Test İstasyonu")
        kok.geometry("1400x860")
        kok.minsize(1150, 720)
        try:
            kok.attributes("-zoomed", True)          # Linux'ta tam ekran (ekranı kaplayan) açılır
        except tk.TclError:
            pass
        kok.protocol("WM_DELETE_WINDOW", self.kapat)
        self._stiller()
        self.ikon = {d: daire(r, dolu=(d != BEKLIYOR)) for d, (r, _) in DURUM_RENK.items()}

        self._ust_bolum()
        self._orta_bolum()
        self._alt_bolum()
        self._listeyi_sifirla()
        self.log("İstasyon hazır. Kartın seri numarasını ve operatör adını girip testi başlatın.")
        self.kok.after(100, self._olaylari_isle)
        self.kok.after(300, self._grafigi_guncelle)

    # ---------------------------------------------------------------- görünüm
    def _stiller(self):
        st = ttk.Style()
        st.theme_use("clam")
        st.configure(".", font=("DejaVu Sans", 10))
        st.configure("Treeview", rowheight=24, font=("DejaVu Sans", 10))
        st.configure("Treeview.Heading", font=("DejaVu Sans", 10, "bold"), background="#dfe5ec")
        st.configure("Baslat.TButton", font=("DejaVu Sans", 12, "bold"), padding=(18, 8),
                     foreground="white", background="#0a7d1c")
        st.map("Baslat.TButton", background=[("disabled", "#9bbfa1"), ("active", "#0c9422")])
        st.configure("Ust.TFrame", background=LACIVERT)
        st.configure("Ust.TLabel", background=LACIVERT, foreground="white")
        st.configure("Baslik.TLabel", background=LACIVERT, foreground="white", font=("DejaVu Sans", 16, "bold"))
        st.configure("TProgressbar", thickness=18, background="#257de0", troughcolor="#e4e8ee")

    def _ust_bolum(self):
        ust = ttk.Frame(self.kok, style="Ust.TFrame", padding=(14, 10))
        ust.pack(fill="x")
        ttk.Label(ust, text="IMU-01 Test İstasyonu", style="Baslik.TLabel").pack(side="left", padx=(0, 28))

        ttk.Label(ust, text="Seri no", style="Ust.TLabel").pack(side="left")
        self.seri = tk.StringVar(value="IMU-2026-0001")
        self.seri_giris = ttk.Entry(ust, textvariable=self.seri, width=16, font=("DejaVu Sans", 11))
        self.seri_giris.pack(side="left", padx=(6, 18))

        ttk.Label(ust, text="Operatör", style="Ust.TLabel").pack(side="left")
        self.operator = tk.StringVar()
        self.operator_giris = ttk.Entry(ust, textvariable=self.operator, width=20, font=("DejaVu Sans", 11))
        self.operator_giris.pack(side="left", padx=(6, 18))
        self.operator_giris.bind("<Return>", lambda e: self.baslat())

        ttk.Label(ust, text="Kayıt", style="Ust.TLabel").pack(side="left")
        self.sure_secenek = {"6 s (hızlı)": 6.0, "15 s": 15.0, "30 s (ATP)": 30.0}
        varsayilan = next((k for k, v in self.sure_secenek.items() if v == self.sure), None)
        if varsayilan is None:
            varsayilan = f"{self.sure:g} s"
            self.sure_secenek[varsayilan] = self.sure
        self.sure_kutu = ttk.Combobox(ust, values=list(self.sure_secenek), state="readonly", width=11)
        self.sure_kutu.set(varsayilan)
        self.sure_kutu.pack(side="left", padx=(6, 18))

        self.baslat_dugme = ttk.Button(ust, text="▶  Testi Başlat", style="Baslat.TButton", command=self.baslat)
        self.baslat_dugme.pack(side="left")

        if self.ist.sanal:
            from sanal_dut import ARIZALAR
            cerceve = ttk.Frame(ust, style="Ust.TFrame")
            cerceve.pack(side="right")
            ttk.Label(cerceve, text="Sanal kart arızası", style="Ust.TLabel").pack(side="left", padx=(0, 6))
            self.ariza_secenek = [f"{n} - {ad}" for n, (_, ad) in ARIZALAR.items()]
            self.ariza = ttk.Combobox(cerceve, values=self.ariza_secenek, state="readonly", width=36)
            self.ariza.current(0)
            self.ariza.pack(side="left", padx=(0, 6))
            self.ariza_dugme = ttk.Button(cerceve, text="Uygula", command=self.ariza_uygula)
            self.ariza_dugme.pack(side="left")

    def _orta_bolum(self):
        bolme = ttk.PanedWindow(self.kok, orient="horizontal")
        bolme.pack(fill="both", expand=True, padx=10, pady=(10, 4))

        # Sol: test listesi
        sol = ttk.Frame(bolme)
        sutunlar = ("id", "ad", "tp", "kriter", "olculen", "sonuc")
        self.liste = ttk.Treeview(sol, columns=sutunlar, show="tree headings", selectmode="browse")
        self.liste.column("#0", width=36, stretch=False, anchor="center")
        for sutun, baslik, gen, hiza in (("id", "No", 72, "w"), ("ad", "Test", 258, "w"), ("tp", "TP", 70, "w"),
                                         ("kriter", "Kabul kriteri", 126, "w"),
                                         ("olculen", "Ölçülen", 200, "e"), ("sonuc", "Sonuç", 122, "center")):
            self.liste.heading(sutun, text=baslik, anchor=hiza if hiza != "e" else "e")
            self.liste.column(sutun, width=gen, anchor=hiza, stretch=(sutun == "ad"))
        for durum, (_, zemin) in DURUM_RENK.items():
            self.liste.tag_configure(durum, background=zemin)
        self.liste.tag_configure("grup", background="#dfe5ec", font=("DejaVu Sans", 10, "bold"))
        kaydir = ttk.Scrollbar(sol, orient="vertical", command=self.liste.yview)
        self.liste.configure(yscrollcommand=kaydir.set)
        self.liste.pack(side="left", fill="both", expand=True)
        kaydir.pack(side="right", fill="y")
        self.liste.bind("<<TreeviewSelect>>", self._satir_secildi)
        bolme.add(sol, weight=3)

        # Sağ: sonuç göstergesi + canlı grafik
        sag = ttk.Frame(bolme, padding=(10, 0, 0, 0))
        self.sonuc = tk.Label(sag, text="HAZIR", font=("DejaVu Sans", 40, "bold"), fg="white",
                              bg="#8a8a8a", height=1, pady=14)
        self.sonuc.pack(fill="x")
        self.sonuc_alt = ttk.Label(sag, text="Test başlatılmadı", anchor="center", foreground="#555555")
        self.sonuc_alt.pack(fill="x", pady=(4, 6))
        dugmeler = ttk.Frame(sag)
        dugmeler.pack(fill="x")
        self.rapor_dugme = ttk.Button(dugmeler, text="Raporu Aç", command=self.raporu_ac, state="disabled")
        self.rapor_dugme.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.klasor_dugme = ttk.Button(dugmeler, text="Rapor klasörü", command=self.klasoru_ac)
        self.klasor_dugme.pack(side="left", expand=True, fill="x", padx=(4, 0))

        ttk.Label(sag, text="Canlı telemetri (son 10 s)", font=("DejaVu Sans", 10, "bold")).pack(anchor="w", pady=(14, 0))
        self.tele_durum = ttk.Label(sag, text="Telemetri bekleniyor...", foreground="#555555")
        self.tele_durum.pack(anchor="w")
        self._grafik_olustur(sag)
        bolme.add(sag, weight=2)

    def _grafik_olustur(self, ana):
        self.fig = Figure(figsize=(5.2, 4.4), dpi=96)
        self.fig.subplots_adjust(left=0.14, right=0.97, top=0.93, bottom=0.11, hspace=0.45)
        self.ax_ivme = self.fig.add_subplot(2, 1, 1)
        self.ax_gec = self.fig.add_subplot(2, 1, 2)
        renkler = {"ax": "#257de0", "ay": "#f47230", "az": "#00b894"}
        self.cizgiler = {e: self.ax_ivme.plot([], [], color=r, linewidth=1.6, label=e)[0] for e, r in renkler.items()}
        self.cizgi_gec, = self.ax_gec.plot([], [], color="#257de0", linewidth=1.4)
        for ax, baslik, birim in ((self.ax_ivme, "İvme", "g"), (self.ax_gec, "Paket gecikmesi (göreli)", "ms")):
            ax.set_title(baslik, loc="left", fontsize=9, fontweight="bold")
            ax.set_ylabel(birim, fontsize=8)
            ax.tick_params(labelsize=8, colors="#666666")
            ax.grid(color="#e7e7e7", linewidth=0.6)
            for kenar in ("top", "right"):
                ax.spines[kenar].set_visible(False)
            ax.set_xlim(-GRAFIK_PENCERE_S, 0)
        self.ax_ivme.set_ylim(-0.3, 1.3)
        self.ax_ivme.legend(loc="center right", fontsize=8, ncol=3, frameon=False)
        self.ax_gec.set_xlabel("saniye (şimdi = 0)", fontsize=8)
        self.canvas = FigureCanvasTkAgg(self.fig, master=ana)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def _alt_bolum(self):
        alt = ttk.Frame(self.kok, padding=(10, 4, 10, 10))
        alt.pack(fill="x")
        satir = ttk.Frame(alt)
        satir.pack(fill="x")
        self.ilerleme = ttk.Progressbar(satir, maximum=len(TESTLER), mode="determinate")
        self.ilerleme.pack(side="left", fill="x", expand=True)
        self.ilerleme_yazi = ttk.Label(satir, text="0 / %d" % len(TESTLER), width=46)
        self.ilerleme_yazi.pack(side="left", padx=(10, 0))
        self.log_kutu = ScrolledText(alt, height=9, font=("DejaVu Sans Mono", 9), state="disabled",
                                     background="#fbfbfb", relief="flat")
        self.log_kutu.pack(fill="x", pady=(8, 0))
        for etiket, renk in (("GEÇTİ", "#0a7d1c"), ("KALDI", "#c62f30"), ("ATLANDI", "#8a6d00"),
                             ("bilgi", "#257de0"), ("zaman", "#999999")):
            self.log_kutu.tag_configure(etiket, foreground=renk)

    # ---------------------------------------------------------------- yardımcılar
    def log(self, metin, etiket=None):
        self.log_kutu.configure(state="normal")
        self.log_kutu.insert("end", datetime.now().strftime("%H:%M:%S  "), "zaman")
        self.log_kutu.insert("end", metin + "\n", etiket)
        self.log_kutu.see("end")
        self.log_kutu.configure(state="disabled")

    def _listeyi_sifirla(self):
        self.liste.delete(*self.liste.get_children())
        self.satir = {}
        grup = None
        for t in TESTLER:
            if t.grup != grup:
                grup = t.grup
                self.liste.insert("", "end", text="", values=("", grup, "", "", "", ""), tags=("grup",))
            ad = t.ad + ("  (K)" if t.kritik else "")
            self.satir[t.id] = self.liste.insert("", "end", image=self.ikon[BEKLIYOR], tags=(BEKLIYOR,),
                                                 values=(t.id, ad, t.tp, t.kriter(), "", ""))

    def _satiri_guncelle(self, test_id, durum, olculen="", birim=""):
        iid = self.satir[test_id]
        degerler = list(self.liste.item(iid, "values"))
        degerler[4] = f"{olculen} {birim}".strip() if olculen not in ("", "—") else olculen
        degerler[5] = "" if durum in (BEKLIYOR, CALISIYOR) else durum
        if durum == CALISIYOR:
            degerler[5] = "ölçülüyor…"
        self.liste.item(iid, image=self.ikon[durum], tags=(durum,), values=degerler)
        self.liste.see(iid)

    def _satir_secildi(self, _):
        secili = self.liste.selection()
        if not secili or not hasattr(self, "son_rapor"):
            return
        test_id = self.liste.item(secili[0], "values")[0]
        for s in self.son_rapor.sonuclar:
            if s.id == test_id and (s.neden or s.detay):
                self.log(f"{s.id}: {s.neden or ''} {('(' + s.detay + ')') if s.detay else ''}".strip(), "bilgi")

    def _sonuc_goster(self, metin, renk, alt=""):
        self.sonuc.configure(text=metin, bg=renk)
        self.sonuc_alt.configure(text=alt)

    # ---------------------------------------------------------------- olaylar
    def baslat(self):
        if self.calisiyor:
            return
        seri = self.seri.get().strip().upper()
        operator = self.operator.get().strip()
        if not re.fullmatch(SERI_DESENI, seri):
            messagebox.showwarning("Seri numarası", "Seri numarası IMU-YYYY-NNNN formatında olmalı.\n"
                                                    "Örnek: IMU-2026-0001")
            self.seri_giris.focus_set()
            return
        if not operator:
            messagebox.showwarning("Operatör", "Operatör adını girin.")
            self.operator_giris.focus_set()
            return
        self.seri.set(seri)
        self.sure = self.sure_secenek[self.sure_kutu.get()]
        self.calisiyor = True
        self.pdf_yolu = None
        self.tamamlanan = 0
        self.kayit_basladi = None
        self._listeyi_sifirla()
        self.ilerleme["value"] = 0
        for w in (self.baslat_dugme, self.seri_giris, self.operator_giris, self.rapor_dugme, self.sure_kutu):
            w.configure(state="disabled")
        if self.ist.sanal:
            self.ariza.configure(state="disabled")
            self.ariza_dugme.configure(state="disabled")
        self._sonuc_goster("TEST SÜRÜYOR", "#257de0", f"{seri}  ·  {operator}")
        self.log(f"Test başladı: {seri}, operatör {operator}, telemetri kaydı {self.sure:g} s", "bilgi")

        def is_parcacigi():
            try:
                rapor = TestMotoru(self.ist, operator, self.sure, beklenen_seri=seri).calistir(
                    ilerleme=lambda i, n, s: self.olaylar.put(("bitti_test", i, s)),
                    bilgi=lambda m: self.olaylar.put(("bilgi", m)),
                    basladi=lambda i, n, t: self.olaylar.put(("basladi", i, t)))
                self.olaylar.put(("son", rapor))
            except Exception as e:                      # beklenmeyen hata arayüzü kilitlemesin
                self.olaylar.put(("hata", repr(e)))

        threading.Thread(target=is_parcacigi, daemon=True).start()

    def _olaylari_isle(self):
        try:
            while True:
                olay = self.olaylar.get_nowait()
                tur = olay[0]
                if tur == "basladi":
                    _, sira, t = olay
                    self._satiri_guncelle(t.id, CALISIYOR)
                    self.ilerleme_yazi.configure(text=f"{sira} / {len(TESTLER)}  ·  {t.id} {t.ad}")
                elif tur == "bitti_test":
                    _, sira, s = olay
                    self.tamamlanan = sira
                    if s.id == "COM-03":                 # telemetri kaydı bu testte biter
                        self.kayit_basladi = None
                    self._satiri_guncelle(s.id, s.sonuc, s.olculen_metin, s.birim)
                    if s.sonuc in (GECTI, KALDI):
                        self.log(f"{s.id:<8} {s.ad:<34} {s.olculen_metin:>22} {s.birim:<5} {s.sonuc}", s.sonuc)
                    if s.sonuc == KALDI:
                        self.log(f"         olası neden: {s.neden}", KALDI)
                elif tur == "bilgi":
                    self.kayit_basladi = time.monotonic()
                    self.log(olay[1], "bilgi")
                elif tur == "son":
                    self._test_bitti(olay[1])
                elif tur == "hata":
                    self.log(f"Beklenmeyen hata: {olay[1]}", KALDI)
                    self._kilitleri_ac()
                    self._sonuc_goster("HATA", "#dc3c3d", "Log'a bakın")
        except queue.Empty:
            pass
        # İlerleme çubuğu: 30 s'lik telemetri kaydı sırasında da ilerlesin
        deger = self.tamamlanan
        if self.calisiyor and self.kayit_basladi is not None:
            gecen = time.monotonic() - self.kayit_basladi
            deger += min(1.0, gecen / self.sure)
            self.ilerleme_yazi.configure(
                text=f"{self.tamamlanan + 1} / {len(TESTLER)}  ·  telemetri kaydı {min(gecen, self.sure):.0f} / {self.sure:.0f} s")
        if self.calisiyor:
            self.ilerleme["value"] = deger
        self.kok.after(100, self._olaylari_isle)

    def _test_bitti(self, rapor):
        self.son_rapor = rapor
        self.ilerleme["value"] = len(TESTLER)
        sayim = rapor.sayim()
        ozet = "   ".join(f"{k}: {v}" for k, v in sayim.items())
        self.ilerleme_yazi.configure(text=ozet)
        self.log(f"Test bitti: {rapor.genel_sonuc}  ({ozet})", rapor.genel_sonuc)
        if rapor.durdurma_nedeni:
            self.log(f"Test durduruldu: {rapor.durdurma_nedeni}; sonraki testler ATLANDI.", ATLANDI)

        self._sonuc_goster(rapor.genel_sonuc, DURUM_RENK[rapor.genel_sonuc][0], "Rapor hazırlanıyor…")
        self.kok.update_idletasks()
        try:
            from istasyon.pdf_rapor import pdf_olustur
            veri = rapor_sozluk(rapor)
            json_yolu = kayit.json_kaydet(veri)
            self.pdf_yolu = pdf_olustur(veri, kayit.RAPOR_KLASORU / f"{kayit.dosya_adi(veri)}.pdf")
            kayit.csv_ekle(kayit.ozet_satiri(veri, json_yolu, self.pdf_yolu))
            self.log(f"Kayıt: {json_yolu.relative_to(kayit.KOK)}   Rapor: {self.pdf_yolu.relative_to(kayit.KOK)}",
                     "bilgi")
            alt = f"{rapor.seri_no}  ·  {sayim[GECTI]} GEÇTİ, {sayim[KALDI]} KALDI, {sayim[ATLANDI]} ATLANDI"
        except Exception as e:
            self.log(f"Rapor oluşturulamadı: {e!r}", KALDI)
            alt = "Rapor oluşturulamadı"
        self._sonuc_goster(rapor.genel_sonuc, DURUM_RENK[rapor.genel_sonuc][0], alt)
        self._kilitleri_ac()

    def _kilitleri_ac(self):
        self.calisiyor = False
        self.kayit_basladi = None
        for w in (self.baslat_dugme, self.seri_giris, self.operator_giris):
            w.configure(state="normal")
        self.sure_kutu.configure(state="readonly")
        if self.pdf_yolu:
            self.rapor_dugme.configure(state="normal")
        if self.ist.sanal:
            self.ariza.configure(state="readonly")
            self.ariza_dugme.configure(state="normal")

    def _sor(self, mesaj):
        """HIL: ölçüm/işlem isteğini operatöre gösterir. Test iş parçacığından çağrılır, ana döngüde açılır."""
        if threading.current_thread() is threading.main_thread():
            return self._pencere_ac(mesaj)
        sonuc, hazir = {}, threading.Event()

        def ac():
            sonuc["deger"] = self._pencere_ac(mesaj)
            hazir.set()
        self.kok.after(0, ac)
        hazir.wait()
        return sonuc["deger"]

    def _pencere_ac(self, mesaj):
        self.log(f"Operatör: {mesaj}", "bilgi")
        if "girin" in mesaj:
            return simpledialog.askstring("Elle ölçüm", mesaj, parent=self.kok)
        messagebox.showinfo("Operatör işlemi", mesaj, parent=self.kok)
        return ""

    def ariza_uygula(self):
        n = self.ariza.current()
        y = self.ist.dut.komut(f"SIM_ARIZA {n}")
        if y and y.get("durum") == "OK":
            self.log(f"Sanal karta arıza uygulandı: {self.ariza_secenek[n]}", "bilgi")
        else:
            self.log("Sanal kart yanıt vermedi. sanal_dut.py çalışıyor mu?", KALDI)

    def _ac(self, yol: Path):
        if sys.platform.startswith("linux"):
            subprocess.Popen(["xdg-open", str(yol)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            webbrowser.open(yol.resolve().as_uri())

    def raporu_ac(self):
        if self.pdf_yolu:
            self._ac(self.pdf_yolu)

    def klasoru_ac(self):
        kayit.RAPOR_KLASORU.mkdir(exist_ok=True)
        self._ac(kayit.RAPOR_KLASORU)

    # ---------------------------------------------------------------- canlı telemetri
    def _telemetri_geldi(self, varis, veri):
        """Arka plandaki dinleyici iş parçacığından çağrılır; sadece kuyruğa ekler."""
        try:
            self.telemetri.append((varis, p.coz(veri)))
        except p.PaketHatasi:
            pass

    def _grafigi_guncelle(self):
        simdi = time.monotonic()
        veri = [(v, t) for v, t in list(self.telemetri) if simdi - v <= GRAFIK_PENCERE_S]
        # Kart yeniden başladıysa (zaman damgası geriye gitti) sadece son açılıştan sonrası çizilir
        for i in range(len(veri) - 1, 0, -1):
            if veri[i][1].zaman_ms < veri[i - 1][1].zaman_ms:
                veri = veri[i:]
                break
        if veri:
            x = [v - simdi for v, _ in veri]
            for eksen, cizgi in self.cizgiler.items():
                cizgi.set_data(x, [getattr(t, eksen) for _, t in veri])
            ham = [(v - t.zaman_ms / 1000) * 1000 for v, t in veri]
            taban = min(ham)
            self.cizgi_gec.set_data(x, [h - taban for h in ham])
            self.ax_gec.set_ylim(0, max(2.0, max(h - taban for h in ham) * 1.2))
            son = veri[-1][1]
            hiz = sum(1 for v, _ in veri if simdi - v <= 1.0)
            v3 = f"{son.v3v3:.2f}".replace(".", ",")
            if simdi - veri[-1][0] > 1.0:
                self.tele_durum.configure(text=f"Telemetri kesildi (son paket {simdi - veri[-1][0]:.0f} s önce)",
                                          foreground="#c62f30")
            else:
                self.tele_durum.configure(text=f"{hiz} Hz  ·  sıra no {son.sira_no}  ·  3V3 = {v3} V  ·  "
                                               f"{son.akim:.0f} mA", foreground="#0a7d1c")
        else:
            for cizgi in list(self.cizgiler.values()) + [self.cizgi_gec]:
                cizgi.set_data([], [])
            self.tele_durum.configure(text="Telemetri yok (kart kapalı ya da yanıt vermiyor)", foreground="#c62f30")
        self.canvas.draw_idle()
        self.kok.after(300, self._grafigi_guncelle)

    def kapat(self):
        if self.calisiyor and not messagebox.askyesno("Çıkış", "Test sürüyor. Yine de çıkılsın mı?"):
            return
        self.ist.kapat()
        self.kok.destroy()


def main():
    ap = argparse.ArgumentParser(description="IMU-01 test istasyonu arayüzü")
    ap.add_argument("--ortam", choices=["sanal", "hil", "fiziksel"], default="sanal")
    ap.add_argument("--ip", default="127.0.0.1")
    ap.add_argument("--port", default="/dev/ttyUSB0", help="HIL: kartın seri portu")
    ap.add_argument("--sure", type=float, default=30.0, help="telemetri kayıt süresi (s)")
    args = ap.parse_args()

    kok = tk.Tk(className="imu01-istasyon")      # masaüstü simgesiyle eşleşen pencere sınıfı
    ikon = Path(__file__).resolve().parents[1] / "gorseller" / "ikon.png"
    if ikon.exists():
        kok.iconphoto(True, tk.PhotoImage(file=str(ikon)))
    try:
        Arayuz(kok, args.ortam, args.ip, args.sure, args.port)
    except OlcumHatasi as e:
        kok.withdraw()
        messagebox.showerror("İstasyon açılamadı", str(e))
        return 2
    kok.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
