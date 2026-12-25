"""USB seri hattından gelen karışık akışı ayırır: ikili telemetri paketleri + JSON metin satırları.

Gerçek kart aynı hatta iki tür veri gönderir:
  * 62 baytlık telemetri paketi: 0x5A 0xA5 baytlarıyla başlar (0xA55A, little-endian)
  * Komut yanıtı / olay: '{' ile başlayıp '\\n' ile biten tek satır JSON
Bunların dışındaki her şey (ESP32'nin açılışta bastığı ROM mesajları, kopuk bayt) atlanır.
Bu sınıf donanıma bağlı değildir: baytları besle(), çıkanları al. Bu yüzden birim testi kolaydır.
"""

import json

import protokol as p

_BASLIK_BAYT = p.BASLIK.to_bytes(2, "little")      # b"\x5a\xa5"
_JSON_SINIRI = 512                                  # bundan uzun "satır" JSON değildir, atlanır


class SeriAkisCozucu:
    def __init__(self):
        self.tampon = bytearray()
        self.atlanan = 0          # tanınmayan bayt sayısı (tanı için)
        self.crc_hatali = 0       # başlığı bulunup CRC'si tutmayan paket sayısı

    def besle(self, veri: bytes):
        """Yeni baytları ekler; ('paket', ham_62_bayt) ya da ('json', sozluk) öğeleri üretir.

        CRC'si tutmayan paket de 'paket' olarak verilir; karar istasyonun analizindedir (COM-05).
        """
        self.tampon += veri
        while self.tampon:
            b0 = self.tampon[0]
            if b0 == _BASLIK_BAYT[0]:
                if len(self.tampon) < 2:
                    return
                if self.tampon[1] == _BASLIK_BAYT[1]:
                    if len(self.tampon) < p.PAKET_BOYU:
                        return
                    aday = bytes(self.tampon[:p.PAKET_BOYU])
                    try:
                        p.coz(aday)
                    except p.PaketHatasi:
                        # Gerçek bozuk paket mi, yoksa veri içinde rastgele 5A A5 mi? Sonraki paket
                        # başlığı tam 62 bayt sonra geliyorsa bu bir paketti (bozuk). Değilse bir bayt kaydır.
                        if len(self.tampon) < p.PAKET_BOYU + 2:
                            return
                        if self.tampon[p.PAKET_BOYU:p.PAKET_BOYU + 2] == _BASLIK_BAYT:
                            self.crc_hatali += 1
                            del self.tampon[:p.PAKET_BOYU]
                            yield ("paket", aday)
                        else:
                            self._atla(1)
                        continue
                    del self.tampon[:p.PAKET_BOYU]
                    yield ("paket", aday)
                    continue
                self._atla(1)
            elif b0 == ord("{"):
                son = self.tampon.find(b"\n")
                if son < 0:
                    if len(self.tampon) > _JSON_SINIRI:
                        self._atla(1)
                        continue
                    return
                satir = bytes(self.tampon[:son])
                try:
                    nesne = json.loads(satir.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self._atla(1)
                    continue
                del self.tampon[:son + 1]
                yield ("json", nesne)
            else:
                self._atla(1)

    def _atla(self, n):
        del self.tampon[:n]
        self.atlanan += n
