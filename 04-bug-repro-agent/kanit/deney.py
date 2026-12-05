"""DERS 3 - Kontrol deneyi: düzeltilmiş sürüm yokken neye güveniriz?

    beklenti(kontrol girdisi)  GEÇMELİ   -> beklentinin kendisi doğru kurulmuş
    beklenti(deney girdisi)    KALMALI   -> hata yalnız raporun girdisinde var

Pilotta ajan, yedek dosyanın adını yanlış tahmin edip "doğrulandı" demişti. Kontrol girdisi
bunu yakalar: yanlış ad sağlıklı girdide de bulunamaz.

İki deneyde de `beklenti` aynı fonksiyondur ve kütüphaneye gerçekten dokunmalıdır (/kod altındaki
bir fonksiyon çağrılmalı). SINIR: girdiye göre dallanan hileli bir beklenti bu kapıyı geçer;
ayrıca sayaç betikle aynı süreçte çalışır, kötü niyetli betik onu kandırabilir.
"""

import re
import secrets
from dataclasses import dataclass

from .sandbox import Sonuc, calistir

KOSUM = """
import sys as _s
_n = [0]
def _p(_f, _e, _a):
    if _e == "call" and _f.f_code.co_filename.startswith("/kod/"):
        _n[0] += 1
_g = ({girdi})
_s.setprofile(_p)
try:
    beklenti(_g)
finally:
    _s.setprofile(None)
    print("\\n{nonce} " + str(_n[0]))
"""


@dataclass(frozen=True)
class Deney:
    kurulum: str
    beklenti: str
    deney: str
    kontrol: str

    def betik(self, girdi: str, nonce: str = "IZ") -> str:
        return f"{self.kurulum}\n{self.beklenti}\n" + KOSUM.format(girdi=girdi, nonce=nonce)


@dataclass(frozen=True)
class DeneySonucu:
    kontrol: Sonuc
    deney: Sonuc
    kontrol_dokundu: bool
    deney_dokundu: bool
    ret: str                      # boş = kanıt geçerli

    @property
    def gecerli(self) -> bool:
        return not self.ret


def _kos(imaj: str, betik: str, nonce: str) -> tuple[Sonuc, bool]:
    s = calistir(imaj, betik)
    izler = re.findall(rf"^{nonce} (\d+)$", s.cikti, re.M)
    temiz = re.sub(rf"\n?^{nonce} \d+$\n?", "\n", s.cikti, flags=re.M)
    return Sonuc(s.kod, temiz, s.kesildi), bool(izler) and int(izler[-1]) > 0


def yurut(imaj: str, d: Deney) -> DeneySonucu:
    nonce = "IZ" + secrets.token_hex(8)
    k, kd = _kos(imaj, d.betik(d.kontrol, nonce), nonce)
    e, ed = _kos(imaj, d.betik(d.deney, nonce), nonce)
    if "".join(d.deney.split()) == "".join(d.kontrol.split()):
        ret = "deney ve kontrol girdisi aynı"
    elif k.kod != 0:
        ret = "KONTROL kaldı: sağlıklı girdide de kalıyor. Beklentin yanlış, kontrol girdin hatayı tetikliyor ya da anlatılan şey yok"
    elif not kd:
        ret = "kontrol sırasında `beklenti` kütüphaneyi hiç çağırmadı; çağrıyı beklenti içine koy"
    elif e.kod == 0:
        ret = "DENEY geçti: raporun girdisinde hata görünmüyor"
    elif e.kod is not None and not ed:
        ret = "deney sırasında `beklenti` kütüphaneyi hiç çağırmadı"
    else:
        ret = ""
    return DeneySonucu(k, e, kd, ed, ret)
