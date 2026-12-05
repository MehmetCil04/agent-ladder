"""DERS 7b - Yan etki: geri alınamayan tek iş burada. İki kural:

    aynı şeyi iki kez yapmak zararsız olmalı (idempotent): ad içerikten türer, dosya varsa yeniden yazılmaz
    onaylanan ne ise yayınlanan odur                     : insanın gördüğü metnin özeti yayın anında yeniden hesaplanır
"""

import hashlib
import os
import re
from pathlib import Path

from .sources import fold


class PublishError(Exception):
    pass


def render(state: dict) -> str:
    """Yayınlanacak metin. Kaynak listesini model değil kod yazar."""
    draft, notes = state["taslak"], {n["id"]: n for n in state["notlar"]}
    urls: dict[str, int] = {}
    for p in draft["paragraflar"]:
        for n in p["notlar"]:
            if n in notes:
                urls.setdefault(notes[n]["kaynak"], len(urls) + 1)
    lines = [f"# {' '.join(draft['baslik'].split())}", ""]
    for p in draft["paragraflar"]:
        marks = sorted({urls[notes[n]["kaynak"]] for n in p["notlar"] if n in notes})
        lines += [" ".join(p["metin"].split()) + " " + "".join(f"[{m}]" for m in marks), ""]
    titles = {n["kaynak"]: n["baslik"] for n in notes.values()}
    lines += ["## Kaynaklar", ""] + [f"{i}. {titles[u]}: <{u}>" for u, i in urls.items()]
    if state.get("denetim_etiketi") == "kusurlu":
        lines += ["", "> Uyarı: bu metin otomatik denetimden geçmedi, insan onayıyla yayınlandı."]
    return "\n".join(lines).rstrip() + "\n"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def publish(text: str, approved: str, title: str, folder: Path) -> Path:
    if digest(text) != approved:
        raise PublishError("Yayınlanacak metin onaylanan metinle aynı değil; yayınlanmadı.")
    slug = re.sub(r"[^a-z0-9]+", "-", fold(title)).strip("-")[:50] or "metin"
    path = folder / f"{slug}-{approved}.md"
    folder.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)  # yarım dosya hiç görünmez
    return path
