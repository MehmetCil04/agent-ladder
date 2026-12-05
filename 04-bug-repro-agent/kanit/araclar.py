"""DERS 4 - Araçlar. Model kodu OKUR (bizde) ve betiği ÇALIŞTIRIR (sandbox'ta).

Okuma yalnız vakanın hatalı sürümünün klasöründe. Düzeltilmiş sürüme giden hiçbir yol yok:
olsaydı ajan cevabı kopyalardı ve eval hiçbir şey ölçmezdi.
"""

import re
from pathlib import Path

from .belirti import Gozlem, GozlemSonucu, gozle
from .deney import Deney, DeneySonucu, yurut
from .sandbox import Sonuc, calistir
from .vakalar import Vaka

SATIR, SONUC = 120, 40


class AracHatasi(Exception):
    pass


def _yol(v: Vaka, yol: str) -> Path:
    kok = v.kaynak.resolve()
    p = (kok / yol).resolve()
    if not p.is_relative_to(kok):
        raise AracHatasi("kaynak klasörünün dışı")
    if not p.is_file():
        raise AracHatasi("böyle bir dosya yok; önce `ara` kullan")
    return p


def oku(v: Vaka, yol: str, satir: int = 1) -> str:
    s = _yol(v, yol).read_text(errors="replace").splitlines()
    bas = max(satir, 1)
    govde = "\n".join(f"{i}: {x[:200]}" for i, x in enumerate(s[bas - 1:bas - 1 + SATIR], bas))
    return f"{yol} (toplam {len(s)} satır)\n{govde}"


def ara(v: Vaka, metin: str) -> str:
    """Düz metin araması. Regex değil: modelin yazdığı regex programı kilitleyebilir (ReDoS)."""
    if len(metin.strip()) < 3:
        raise AracHatasi("en az 3 karakter ara")
    kok, bulunan = v.kaynak.resolve(), []
    for p in sorted(kok.rglob("*.py")):
        if p.is_symlink() or re.search(r"(^|/)(tests?|docs|benchmarks?)/", str(p.relative_to(kok))):
            continue
        for i, s in enumerate(p.read_text(errors="replace").splitlines(), 1):
            if metin.lower() in s.lower():
                bulunan.append(f"{p.relative_to(kok)}:{i}: {s.strip()[:140]}")
                if len(bulunan) >= SONUC:
                    return "\n".join(bulunan) + "\n(daha fazlası var, aramayı daralt)"
    return "\n".join(bulunan) or "hiç sonuç yok"


def ozet(s: Sonuc) -> str:
    durum = "SÜRE DOLDU" if s.kod is None else f"çıkış kodu {s.kod}"
    return f"[{durum}]\n{s.cikti[-2500:]}"


def dene_duz(v: Vaka, betik: str) -> tuple[Sonuc, str]:
    s = calistir(v.imaj, betik)
    return s, ozet(s)


def dene(v: Vaka, d: Deney) -> tuple[DeneySonucu, str]:
    if "def beklenti(" not in d.beklenti:
        raise AracHatasi("`beklenti` alanında `def beklenti(g):` yok")
    if not d.deney.strip() or not d.kontrol.strip():
        raise AracHatasi("deney ve kontrol girdileri zorunlu")
    s = yurut(v.imaj, d)
    hukum = "KANIT GEÇERLİ: kontrol geçti, deney kaldı." if s.gecerli else f"KANIT GEÇERSİZ: {s.ret}"
    return s, f"{hukum}\n--- kontrol {ozet(s.kontrol)}\n--- deney {ozet(s.deney)}"


def dene_belirti(v: Vaka, g: Gozlem) -> tuple[GozlemSonucu, str]:
    s = gozle(v.imaj, g, v.rapor)
    if s.ret:
        raise AracHatasi(s.ret)
    hukum = ("BELİRTİ GÖRÜLDÜ." if s.goruldu else
             "BELİRTİ GÖRÜLMEDİ. Betik doğru çalıştıysa bu geçerli bir sonuçtur: hata bu sürümde yok demek olabilir.")
    return s, f"{hukum}\n{ozet(s.sonuc)}"
