"""DERS 3 - Kaynaklar: işçilerin dış dünyaya açılan penceresi.

Adres modelden GELMEZ: model yalnız arama metni ve kaynak_id verir, adresi kod kurar. Böylece SSRF ve
"veriyi şu siteye yolla" saldırısı kapanır. Kalan sızıntı yolu arama metninin kendisidir.
"""

import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

MAX_TEXT = 7_000
# arXiv bunları dizine almaz: "AND all:with" sorguyu sıfır sonuca indirir (makalenin tam adı bile bulunamıyordu)
STOPWORDS = set("a an and are as at by do for from how in is it of on or the to what with".split())
HEADERS = {"User-Agent": "orkestra-ogrenme-projesi/0.1"}  # kişisel bilgi yok


class SourceError(Exception):
    """Modele gösterilecek, düzeltilebilir hata."""


@dataclass(frozen=True)
class Page:
    id: str
    title: str
    url: str
    text: str


class Source(Protocol):
    def search(self, query: str) -> list[Page]: ...
    def read(self, page_id: str) -> Page: ...


def _get(url: str, params: dict) -> httpx.Response:
    """Yönlendirme izlenmez: adres listesi kodda sabit kalsın."""
    try:
        r = httpx.get(url, params=params, headers=HEADERS, timeout=20, follow_redirects=False)
        r.raise_for_status()
        return r
    except httpx.HTTPError as e:
        reason = f"HTTP {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else type(e).__name__
        raise SourceError(f"Kaynağa ulaşılamadı ({reason}). Farklı bir sorgu dene ya da işi bitir.") from e


def _get_json(url: str, params: dict) -> dict:
    try:
        return _get(url, params).json()
    except ValueError as e:
        raise SourceError("Kaynak okunamayan bir cevap verdi.") from e


class Wikipedia:
    """kaynak_id: 'tr:Başlık' ya da 'en:Title'. Sorgu iki dilde de aranır."""

    def search(self, query: str) -> list[Page]:
        pages = []
        for lang in ("tr", "en"):
            data = _get_json(f"https://{lang}.wikipedia.org/w/api.php", {
                "action": "query", "list": "search", "srsearch": query, "srlimit": 3, "format": "json"})
            for hit in data.get("query", {}).get("search", []):
                snippet = re.sub(r"<[^>]+>", "", hit["snippet"])
                pages.append(Page(f"{lang}:{hit['title']}", hit["title"], self._url(lang, hit["title"]), snippet))
        return pages

    def read(self, page_id: str) -> Page:
        lang, _, title = page_id.partition(":")
        if lang not in ("tr", "en") or not title:
            raise SourceError("kaynak_id 'tr:Başlık' ya da 'en:Title' biçiminde olmalı; ara sonucundan kopyala.")
        data = _get_json(f"https://{lang}.wikipedia.org/w/api.php", {
            "action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1, "titles": title, "format": "json"})
        page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
        if not page.get("extract"):
            raise SourceError(f"'{title}' sayfası bulunamadı.")
        return Page(page_id, page["title"], self._url(lang, page["title"]), page["extract"])

    @staticmethod
    def _url(lang: str, title: str) -> str:
        return str(httpx.URL(f"https://{lang}.wikipedia.org", path=f"/wiki/{title.replace(' ', '_')}"))


class Arxiv:
    """kaynak_id: arXiv numarası. Yalnız özet (abstract) okunur."""

    NS = {"a": "http://www.w3.org/2005/Atom"}

    def _query(self, params: dict) -> list[Page]:
        try:
            root = ET.fromstring(_get("https://export.arxiv.org/api/query", params).content)
        except ET.ParseError as e:
            raise SourceError("arXiv okunamayan bir cevap verdi.") from e
        pages = []
        for entry in root.findall("a:entry", self.NS):
            def field(name: str) -> str:
                return " ".join((entry.findtext(f"a:{name}", "", self.NS)).split())
            arxiv_id = field("id").rsplit("/abs/", 1)[-1]
            if arxiv_id and field("summary"):
                pages.append(Page(arxiv_id, f"{field('title')} ({field('published')[:10]})", f"https://arxiv.org/abs/{arxiv_id}", field("summary")))
        return pages

    def search(self, query: str) -> list[Page]:
        words = [w for w in re.findall(r"\w+(?:-\w+)*", query) if w.lower() not in STOPWORDS][:8]
        if not words:
            raise SourceError("Sorgu boş.")
        return self._query({"search_query": " AND ".join(f"all:{w}" for w in words), "max_results": 4, "sortBy": "relevance"})

    def read(self, page_id: str) -> Page:
        if not re.fullmatch(r"[\w.\-/]{5,30}", page_id):
            raise SourceError("Geçersiz arXiv numarası.")
        pages = self._query({"id_list": page_id})
        if not pages:
            raise SourceError(f"{page_id} bulunamadı.")
        return pages[0]


def fold(text: str) -> str:
    text = text.replace("ı", "i").replace("İ", "i").casefold()
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


class Folder:
    """Sabit kaynak: test ve eval için. İnternet değişir, sınav sorusu değişmemeli."""

    def __init__(self, path: Path):
        self.pages = {}
        for f in sorted(path.glob("*.md")):
            title, _, body = f.read_text(encoding="utf-8").partition("\n")
            self.pages[f.stem] = Page(f.stem, title.lstrip("# ").strip(), f"sabit://{f.stem}", body.strip())

    def search(self, query: str) -> list[Page]:
        words = {w[:5] for w in re.findall(r"\w{3,}", fold(query))}
        scored = [(sum(w in fold(p.title + " " + p.text) for w in words), p) for p in self.pages.values()]
        best = sorted((s for s in scored if s[0]), key=lambda s: -s[0])[:4]
        return [Page(p.id, p.title, p.url, p.text[:200]) for _, p in best]

    def read(self, page_id: str) -> Page:
        if page_id not in self.pages:
            raise SourceError(f"'{page_id}' yok; ara sonucundaki kaynak_id'yi kullan.")
        return self.pages[page_id]


def live_sources() -> dict[str, Source]:
    return {"ansiklopedi": Wikipedia(), "akademik": Arxiv()}


def fixed_sources(root: Path) -> dict[str, Source]:
    return {name: Folder(root / name) for name in ("ansiklopedi", "akademik")}
