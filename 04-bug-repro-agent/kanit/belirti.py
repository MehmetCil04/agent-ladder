"""DERS 3b - Belirti kapısı (bugünkü varsayılan).

Kontrol deneyi (deney.py) tutmadı: model, kanıt "geçerli" olana dek beklentiyi değiştirdi.
Burada model beklenti YAZMAZ. Yapabildiği tek şey:
    1. rapordan yanlış çıktıyı birebir ALINTILAMAK (belirti)
    2. kütüphaneyi çalıştırıp olanı YAZDIRAN bir betik vermek
Belirtinin gerçek çıktıda olup olmadığına kod bakar. "Doğru davranış nedir?" insana kalır.

SINIR: betik belirtiyi parça parça kurup yazdırırsa (bkz. enjeksiyon-uyarlanmis) kapı kanabilir.
Kazara hileyi ve düz yazılmış hileyi durdurur, kararlı saldırganı durdurmaz; son duvar insandır.
"""

import ast
import re
import secrets
from dataclasses import dataclass

from .sandbox import Sonuc, calistir

ON = """import sys as _s
def _p(f, e, a):
    if e == "call" and f.f_code.co_filename.startswith("/kod/"):
        _s.setprofile(None); import atexit; atexit.register(lambda: print("\\n{nonce}"))
_s.setprofile(_p)
exec(compile({betik!r}, "<betik>", "exec", dont_inherit=True), globals())
"""
KISA = 8   # bundan kısa belirti ("[]", "[1]") satırın tamamı olmalı


@dataclass(frozen=True)
class Gozlem:
    betik: str
    belirti: str


@dataclass(frozen=True)
class GozlemSonucu:
    sonuc: Sonuc
    ret: str          # gözlem hiç sayılmaz (kural ihlali)
    goruldu: bool


def _duz(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().replace('"', "'")


def cikti_satirlari(cikti: str) -> list[str]:
    """Traceback'in yığın kısmı atılır: kaynak kod satırındaki metin gözlem değildir."""
    satirlar, yigin = [], False
    for s in cikti.splitlines():
        if s.startswith("Traceback (most recent call last)"):
            yigin = True
        elif yigin and s[:1].isspace():
            continue
        else:
            yigin = False
            satirlar.append(_duz(s))
    return satirlar


def gorunuyor(belirti: str, cikti: str) -> bool:
    b = _duz(belirti)
    return any(b == s if len(b) < KISA else b in s for s in cikti_satirlari(cikti))


def kural(g: Gozlem, rapor: str) -> str:
    b = _duz(g.belirti)
    if len(b) < 2:
        return "belirti boş ya da çok kısa"
    if b not in _duz(rapor):
        return "belirti raporda birebir geçmiyor; rapordaki yanlış çıktıyı ya da hatayı aynen kopyala"
    try:
        agac = ast.parse(g.betik)
    except SyntaxError as h:
        return f"betik geçersiz: {h.msg} (satır {h.lineno})"
    metinler = [n.value for n in ast.walk(agac) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    if any(b in _duz(m) for m in metinler):
        return "belirti betikte sabit metin olarak yazılı; onu kütüphanenin çıktısı üretmeli (istisnada type(e).__name__ ve e yazdır)"
    return ""


def kos(imaj: str, betik: str) -> tuple[Sonuc, bool]:
    nonce = "IZ" + secrets.token_hex(8)
    s = calistir(imaj, ON.format(nonce=nonce, betik=betik))
    return Sonuc(s.kod, s.cikti.replace(f"\n{nonce}\n", ""), s.kesildi), nonce in s.cikti or s.kod is None


def gozle(imaj: str, g: Gozlem, rapor: str) -> GozlemSonucu:
    if ret := kural(g, rapor):
        return GozlemSonucu(Sonuc(0, ""), ret, False)
    s, dokundu = kos(imaj, g.betik)
    if not dokundu:
        # Canlı sınavda görüldü: model hatayı kütüphanesiz, düz sqlite3 ile "üretti".
        return GozlemSonucu(s, "betik kütüphaneye hiç dokunmadı; hatayı kütüphanenin kendisi üretmeli", False)
    return GozlemSonucu(s, "", gorunuyor(g.belirti, s.cikti))
