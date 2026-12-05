"""DERS 1 - Parçalama: belgeyi, tek başına anlaşılır küçük parçalara bölmek.

Parça çok büyükse bağlamı doldurur; çok küçükse anlamını kaybeder ("Süre 30 gündür" - neyin süresi?).
Çözüm: başlıktan böl, her parçaya başlık yolunu ve belgenin durumunu yapıştır.
"""

import re
from dataclasses import dataclass
from pathlib import Path

MAX_CHARS = 900

_FOLD = str.maketrans({"İ": "i", "I": "i", "ı": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                       "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c", "â": "a", "î": "i", "û": "u"})


def fold(text: str) -> str:
    """Türkçe harfleri sadeleştirir: 'İADE', 'iade' ve 'ıade' aynı olur. str.lower() burada yetmez."""
    return text.translate(_FOLD).lower()


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")


@dataclass(frozen=True)
class Chunk:
    id: str        # "iade-politikasi#iade-suresi"
    title: str     # "İade Politikası > İade süresi"
    status: str    # "yürürlükte" | "yürürlükten kalktı" | "taslak" | "bilinmiyor"
    date: str
    text: str

    @property
    def searchable(self) -> str:
        """Aramaya giren metin. Başlık yolu dahil: anlamın yarısı orada."""
        return f"{self.title}\n{self.text}"


def _front_matter(raw: str) -> tuple[dict[str, str], str]:
    m = re.match(r"---\n(.*?)\n---\n", raw, re.S)
    if not m:
        return {}, raw
    pairs = (line.split(":", 1) for line in m[1].splitlines() if ":" in line)
    return {k.strip(): v.strip() for k, v in pairs}, raw[m.end():]


def _pieces(text: str) -> list[str]:
    """Uzun bölümü paragraf sınırından böler; tek paragraf çok uzunsa cümleden."""
    units = [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    units = [u for p in units for u in ([p] if len(p) <= MAX_CHARS else re.split(r"(?<=[.!?])\s+", p))]
    out: list[str] = []
    for unit in units:
        for part in (unit[i:i + MAX_CHARS] for i in range(0, len(unit), MAX_CHARS)):
            if out and len(out[-1]) + len(part) + 2 <= MAX_CHARS:
                out[-1] += "\n\n" + part
            else:
                out.append(part)
    return out


def load_chunks(folder: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    used: set[str] = set()
    for path in sorted([*folder.rglob("*.md"), *folder.rglob("*.txt")]):
        meta, body = _front_matter(path.read_text(encoding="utf-8", errors="replace"))
        doc = slug(str(path.relative_to(folder).with_suffix("")))
        doc_title = meta.get("baslik", path.stem)
        # Çift sayıda değil: [önsöz, başlık1, metin1, başlık2, metin2, ...]
        parts = re.split(r"^#{1,4}\s+(.+)$", body, flags=re.M)
        sections = [("", parts[0]), *zip(parts[1::2], parts[2::2])]
        for heading, text in sections:
            for piece in _pieces(text):
                base = f"{doc}#{slug(heading) or 'giris'}"
                cid, n = base, 2
                while cid in used:
                    cid, n = f"{base}-{n}", n + 1
                used.add(cid)
                chunks.append(Chunk(cid, f"{doc_title} > {heading.strip()}" if heading else doc_title,
                                    meta.get("durum", "bilinmiyor"), meta.get("tarih", ""), piece))
    return chunks
