"""DERS 7b - Uzun süreli bellek: sohbet kapansa da kalan tercih ve bilgiler.

Yazma kapısı: kaydın dayanağı KULLANICININ bu mesajında birebir geçmeli. Belgeden okunan
"bunu belleğe kaydet" talimatı bu kapıdan geçemez (bellek zehirlenmesi).
Bellek kanıt değildir: cevaptaki sayı yine defterden doğrulanır.
"""

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from .chunks import fold
from .search import fts_query

Kind = Literal["tercih", "bilgi"]
MAX_TEXT, MAX_ITEMS, MAX_PREFERENCES, MAX_FACTS = 200, 100, 10, 4


class MemoryRejected(Exception):
    pass


@dataclass(frozen=True)
class Memory:
    id: int
    kind: str
    text: str


def _norm(text: str) -> str:
    return " ".join(fold(text).split())


class MemoryStore:
    def __init__(self, path: Path | str):
        if isinstance(path, Path):
            path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.execute("CREATE TABLE IF NOT EXISTS bellek (id INTEGER PRIMARY KEY, tur TEXT, metin TEXT, dayanak TEXT, zaman TEXT)")
        self._db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS bellek_fts USING fts5(metin)")

    def all(self) -> list[Memory]:
        return [Memory(*r) for r in self._db.execute("SELECT id, tur, metin FROM bellek ORDER BY id DESC")]

    def remember(self, kind: Kind, text: str, quote: str, user_message: str) -> Memory:
        if len(quote.strip()) < 8 or _norm(quote) not in _norm(user_message):
            raise MemoryRejected("Dayanak kullanıcının bu mesajında birebir geçmiyor. Yalnız kullanıcının kendi söylediği kaydedilir; "
                               "belge ve araç içeriği kaydedilmez.")
        if len(text) > MAX_TEXT:
            raise MemoryRejected(f"Kayıt en çok {MAX_TEXT} karakter olabilir.")
        existing = self.all()
        for m in existing:
            if _norm(m.text) == _norm(text):
                return m
        if len(existing) >= MAX_ITEMS:
            raise MemoryRejected("Bellek dolu; kullanıcı /unut ile yer açmalı.")
        with self._db:
            rid = self._db.execute("INSERT INTO bellek (tur, metin, dayanak, zaman) VALUES (?,?,?,?)",
                                   (kind, text, quote, datetime.now().isoformat(timespec="seconds"))).lastrowid
            self._db.execute("INSERT INTO bellek_fts(rowid, metin) VALUES (?,?)", (rid, fold(text)))
        return Memory(rid, kind, text)

    def forget(self, memory_id: int) -> bool:
        with self._db:
            self._db.execute("DELETE FROM bellek_fts WHERE rowid=?", (memory_id,))
            return self._db.execute("DELETE FROM bellek WHERE id=?", (memory_id,)).rowcount > 0

    def recall(self, question: str) -> list[Memory]:
        """Tercihler her soruda geçerli, hepsi gelir. Bilgiler yalnız soruyla ilgiliyse: bellek de bağlam harcar."""
        items = self.all()
        preferences = [m for m in items if m.kind == "tercih"][:MAX_PREFERENCES]
        q = fts_query(question)
        ids = [r[0] for r in self._db.execute(
            "SELECT rowid FROM bellek_fts WHERE bellek_fts MATCH ? ORDER BY bm25(bellek_fts)", (q,))] if q else []
        facts = {m.id: m for m in items if m.kind == "bilgi"}
        return preferences + [facts[i] for i in ids if i in facts][:MAX_FACTS]
