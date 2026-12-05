"""DERS 2 - Hibrit arama: anahtar kelime (BM25) + anlam (vektör), RRF ile birleşir.

Vektör eş anlamlıyı bulur ama "V60" gibi tam ifadede zayıftır; BM25 tam tersi.
Puanları farklı ölçekte olduğu için toplanamaz. RRF puana değil SIRAYA bakar: toplam 1 / (60 + sıra).

Ayrı vektör veritabanı yok: birkaç bin parçaya kadar numpy ile hepsine bakmak milisaniyeler sürer.
"""

import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np

from .chunks import Chunk, fold

Mode = Literal["hybrid", "keyword", "vector"]
RRF_K = 60
# Eski politika, yenisiyle neredeyse aynı metindir; arama ikisini ayıramaz, metadata ayırır. Silmiyoruz: sorulabilir.
OUTDATED_FACTOR = 0.9
DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
STOPWORDS = {"ve", "ile", "icin", "bir", "bu", "su", "mi", "mu", "da", "de", "ne", "kac", "nasil", "nedir",
             "hangi", "kadar", "olan", "gibi", "var", "en", "ya", "veya", "ben", "bana", "benim"}


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> np.ndarray: ...


class LocalEmbedder:
    """fastembed (ONNX). Model ilk kullanımda iner, sonra internet ve kota istemez."""

    def __init__(self, model: str = DEFAULT_MODEL):
        from fastembed import TextEmbedding  # yavaş import; gerekmeyince yüklenmesin
        self._model = TextEmbedding(model)

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        vectors = np.array(list(self._model.embed(list(texts))), dtype=np.float32)
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float                 # sıralama puanı (RRF, BM25 ya da kosinüs)
    similarity: float | None     # kosinüs; "gerçekten ilgili mi?" sorusunun tek mutlak ipucu


def fts_query(text: str) -> str:
    """'iadelerin süresi' -> '"iadel"* OR "sures"*'. Öntakı eşleşmesi, Türkçe ekler için kaba bir kök bulucu."""
    words = [w for w in re.findall(r"[a-z0-9]+", fold(text)) if w not in STOPWORDS and len(w) > 1]
    return " OR ".join(f'"{w[:5]}"*' if len(w) > 4 else f'"{w}"*' for w in dict.fromkeys(words))


class Index:
    def __init__(self, chunks: list[Chunk], embedder: Embedder | None):
        self.chunks, self.embedder = chunks, embedder
        self.vectors = embedder.embed([c.searchable for c in chunks]) if embedder and chunks else None
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute("CREATE VIRTUAL TABLE fts USING fts5(title, body)")
        self._db.executemany("INSERT INTO fts(rowid, title, body) VALUES (?,?,?)",
                             [(i, fold(c.title), fold(c.text)) for i, c in enumerate(chunks)])

    def _keyword(self, query: str) -> list[tuple[int, float]]:
        q = fts_query(query)
        if not q:
            return []
        # bm25 küçükse iyidir (negatif). Başlık eşleşmesi 2 kat ağır.
        rows = self._db.execute("SELECT rowid, -bm25(fts, 2.0, 1.0) FROM fts WHERE fts MATCH ? ORDER BY 2 DESC", (q,))
        return [(r[0], r[1]) for r in rows]

    def _vector(self, query: str) -> list[tuple[int, float]]:
        if self.embedder is None or self.vectors is None:
            return []
        sims = self.vectors @ self.embedder.embed([query])[0]
        return [(int(i), float(sims[i])) for i in np.argsort(-sims)]

    def search(self, query: str, limit: int = 4, mode: Mode = "hybrid") -> list[Hit]:
        keyword = self._keyword(query) if mode != "vector" else []
        vector = self._vector(query) if mode != "keyword" else []
        sims = dict(vector)
        if mode == "hybrid":
            scores: dict[int, float] = {}
            for ranking in (keyword, vector):
                for rank, (i, _) in enumerate(ranking[:20], 1):
                    scores[i] = scores.get(i, 0.0) + 1 / (RRF_K + rank)
            for i in scores:
                if self.chunks[i].status not in ("yürürlükte", "bilinmiyor"):
                    scores[i] *= OUTDATED_FACTOR
            ranked = sorted(scores.items(), key=lambda x: -x[1])
        else:
            ranked = keyword or vector
        return [Hit(self.chunks[i], s, sims.get(i)) for i, s in ranked[:limit]]
