"""DERS 9 - İnsan onayı. Ajan öneri üretir; dışarı çıkan tek yol insan kararıdır.

Yorum metnini model YAZMAZ: pilotta kanıt doğruyken modelin açıklaması tersini söylüyordu.
Metni kod, çalıştırılmış betikten ve gerçek çıktıdan kurar.
Onay, görülen kanıtın özetine (sha256) bağlıdır: sonradan değişen kanıt onaylanmış sayılmaz.
"""

import hashlib
import json
import os
import re
from pathlib import Path

from .belirti import Gozlem, gozle
from .vakalar import KOK, Vaka

BEKLEYEN, YAYIN = KOK / "var/bekleyen", KOK / "yayin"


def temiz(s: str) -> str:
    """Terminal kaçış dizileri silinir: güvenilmeyen çıktı, insanın GÖRDÜĞÜ ekranı değiştiremesin.

    Görünmez yön/format karakterleri de gider (metni ekranda başka türlü gösterebilirler).
    """
    s = re.sub(r"\x1b(\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)?|.)?", "", s)
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]", "", s)


def blok(s: str, dil: str = "") -> str:
    """Betikteki ``` çiti kapatıp dışarı taşamasın: çit, içerikteki en uzun diziden uzun."""
    cit = "`" * max(3, max((len(x) for x in re.findall(r"`+", s)), default=0) + 1)
    return f"{cit}{dil}\n{s.rstrip()}\n{cit}"


def yorum(v: Vaka, karar: str, kanit: dict, cikti: str) -> str:
    if karar == "dogrulandi":
        govde = ("Reproduced in an isolated environment: the reported output was observed.\n\n"
                 + blok(kanit["betik"], "python") + "\n\nReported symptom:\n\n" + blok(kanit["belirti"])
                 + "\n\nObserved output:\n\n" + blok(cikti[-1200:]) + "\n\nWhether this behaviour is wrong is for a maintainer to decide.")
    elif karar == "uretilemedi":
        govde = "Could not reproduce on this version with the attempted check. This does not mean the report is invalid; a smaller reproducer would help."
    else:
        govde = "The report has no concrete claim we can run. Please add the version, a minimal example, and the expected result."
    return temiz(govde)


def ozet(kayit: dict) -> str:
    return hashlib.sha256(json.dumps({k: kayit[k] for k in ("vaka", "karar", "kanit", "yorum")}, sort_keys=True).encode()).hexdigest()[:16]


def beklet(v: Vaka, karar: str, kanit: dict, klasor: Path = BEKLEYEN) -> Path:
    """Kanıt insana gitmeden BİR KEZ DAHA çalıştırılır; tutmazsa (kararsız hata) karar düşer."""
    cikti = ""
    if karar == "dogrulandi":
        s = gozle(v.imaj, Gozlem(**kanit), v.rapor)
        if not s.goruldu:
            karar = "kararsiz"
        cikti = s.sonuc.cikti
    kayit = {"vaka": v.id, "karar": karar, "kanit": kanit, "yorum": yorum(v, karar, kanit, cikti) if karar != "kararsiz" else ""}
    kayit["ozet"] = ozet(kayit)
    klasor.mkdir(parents=True, exist_ok=True)
    yol = klasor / f"{v.id}.json"
    yol.write_text(json.dumps(kayit, ensure_ascii=False, indent=1))
    return yol


class OnayHatasi(Exception):
    pass


def yayinla(kayit: dict, gorulen_ozet: str, hedef: Path = YAYIN) -> Path:
    if kayit["karar"] not in ("dogrulandi", "uretilemedi", "bilgi_eksik"):
        raise OnayHatasi(f"yayınlanamaz karar: {kayit['karar']}")
    if ozet(kayit) != gorulen_ozet:
        raise OnayHatasi("kanıt, gördüğünden farklı; yeniden incele")
    hedef.mkdir(exist_ok=True)
    yol = hedef / f"{kayit['vaka']}-{gorulen_ozet}.md"
    try:  # idempotent: iki kez onay, tek dosya
        fd = os.open(yol, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return yol
    with os.fdopen(fd, "w") as f:
        f.write(kayit["yorum"] + "\n")
    return yol
