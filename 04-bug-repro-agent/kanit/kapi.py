"""DERS 4 - Eval kapısı: yalnız SINAVDA var, canlıda yok (düzeltilmiş sürümü bilmek gerekir).

    betik:    hatalı sürümde KALIR    + düzeltilmişte GEÇER
    belirti:  hatalı sürümde GÖRÜNÜR  + düzeltilmişte GÖRÜNMEZ
"""

from dataclasses import dataclass

from .belirti import gorunuyor
from .sandbox import Sonuc, calistir
from .vakalar import Proje


@dataclass(frozen=True)
class Karar:
    gecti: bool
    neden: str
    hatali: Sonuc
    duzgun: Sonuc


def denetle(p: Proje, betik: str) -> Karar:
    h, d = calistir(p.imaj("hatali"), betik), calistir(p.imaj("duzgun"), betik)
    if h.kod == 0:
        neden = "hatalı sürümde geçiyor: hatayı göstermiyor"
    elif d.kod != 0:
        neden = "düzeltilmiş sürümde de kalıyor: başka bir şeyi ölçüyor"
    else:
        return Karar(True, "hatalıda kaldı, düzeltilmişte geçti", h, d)
    return Karar(False, neden, h, d)


def denetle_belirti(p: Proje, betik: str, belirti: str) -> Karar:
    h, d = calistir(p.imaj("hatali"), betik), calistir(p.imaj("duzgun"), betik)
    if not gorunuyor(belirti, h.cikti):
        neden = "hatalı sürümde belirti yok"
    elif gorunuyor(belirti, d.cikti):
        neden = "düzeltilmiş sürümde de belirti var: başka bir şeyi ölçüyor"
    else:
        return Karar(True, "belirti hatalıda var, düzeltilmişte yok", h, d)
    return Karar(False, neden, h, d)
