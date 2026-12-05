"""DERS 1 - LangGraph'ın içi: graf + kayıt noktası + kesinti, kütüphanesiz. Kota harcamaz.

    uv run python -m orkestra.ham_graf

Üç fikir:
  graf    : düğüm = durumu okuyup GÜNCELLEME döndüren fonksiyon; kenar = sıradaki düğümün adı
  kayıt   : her düğümden sonra (durum, sıradaki düğüm) diske yazılır
  kesinti : düğüm ortasında beklemek yok. İstisna fırlar, süreç ölebilir. Devamda düğüm BAŞTAN çalışır,
            bu kez kesinti() istisna yerine insanın cevabını döndürür.
"""

import json
import tempfile
from pathlib import Path

SON = "SON"


class Kesinti(Exception):
    pass


class MiniGraf:
    def __init__(self, dugumler: dict, kenarlar: dict, dosya: Path):
        self.dugumler, self.kenarlar, self.dosya = dugumler, kenarlar, dosya
        self._cevap = None

    def kesinti(self, soru):
        if self._cevap is None:
            raise Kesinti(soru)
        cevap, self._cevap = self._cevap, None
        return cevap

    def _kaydet(self, durum, sirada):
        self.dosya.write_text(json.dumps({"durum": durum, "sirada": sirada}, ensure_ascii=False))

    def calistir(self, durum=None, *, bas=None, cevap=None):
        if durum is None:  # devam: bellekte hiçbir şey yok, her şey diskten gelir
            kayit = json.loads(self.dosya.read_text())
            durum, bas = kayit["durum"], kayit["sirada"]
        self._cevap, sirada = cevap, bas
        self._kaydet(durum, sirada)
        while sirada != SON:
            try:
                guncelleme = self.dugumler[sirada](durum, self)
            except Kesinti as k:
                print(f"   ⏸  '{sirada}' durdu, soru: {k}")
                return None
            durum = {**durum, **guncelleme}
            kenar = self.kenarlar[sirada]
            sirada = kenar(durum) if callable(kenar) else kenar
            self._kaydet(durum, sirada)  # kayıt noktası: bundan önceki düğümler bir daha çalışmaz
        return durum


sayac = {"yaz": 0, "yan_etki": 0}


def yaz(durum, graf):
    sayac["yaz"] += 1
    return {"taslak": f"{durum['konu']} hakkında taslak"}


def onay(durum, graf):
    sayac["yan_etki"] += 1  # kesintiden ÖNCEKİ yan etki: iki kez olacak
    return {"karar": graf.kesinti(f"'{durum['taslak']}' yayınlansın mı?")}


def yayinla(durum, graf):
    return {"sonuc": "yayınlandı"}


def kur(dosya: Path) -> MiniGraf:
    return MiniGraf({"yaz": yaz, "onay": onay, "yayinla": yayinla},
                    {"yaz": "onay", "onay": lambda d: "yayinla" if d["karar"] == "evet" else SON, "yayinla": SON}, dosya)


def main() -> None:
    dosya = Path(tempfile.mkdtemp()) / "kayit.json"
    print("1. süreç: başlat")
    kur(dosya).calistir({"konu": "Checkpoint"}, bas="yaz")
    print(f"   diskte kalan: {dosya.read_text()}")
    print("2. süreç: bambaşka bir nesne, yalnız diskteki kayıt var")
    print(f"   sonuç: {kur(dosya).calistir(cevap='evet')}")
    print(f"\n   'yaz' kaç kez çalıştı?             {sayac['yaz']}   (kayıt noktası onu korudu)")
    print(f"   kesintiden önceki yan etki kaç kez? {sayac['yan_etki']}   (düğüm baştan çalıştı!)")


if __name__ == "__main__":
    main()
