"""DERS 3 - Modelin yazdığı SQL güvenilmeyen girdidir.

Dört duvar: salt okunur bağlantı, authorizer (SQLite her erişimde bize sorar), süre sınırı, boyut sınırı.
Metinde 'DROP' aramak duvar değildir; SQLite'ın kendi ayrıştırıcısına sormak duvardır.
"""

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

MAX_ROWS = 50
MAX_CELL = 200
TIMEOUT_SECONDS = 3.0
# tablo -> modele ASLA gitmeyecek sütunlar. "*" her tablo demek.
DEFAULT_BLOCKED: dict[str, set[str]] = {"*": {"eposta", "telefon", "email", "phone", "sifre", "password", "tc_no"}}

_ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


class QueryError(Exception):
    """Modele aynen gösterilecek, düzeltmesine yarayacak hata."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[list]
    truncated: bool
    tables: list[str] = field(default_factory=list)


class Database:
    def __init__(self, path: Path, blocked: dict[str, set[str]] | None = None):
        if not path.is_file():
            raise FileNotFoundError(path)
        self.path = path.resolve()
        self.blocked = DEFAULT_BLOCKED if blocked is None else blocked

    def _is_blocked(self, table: str, column: str) -> bool:
        names = self.blocked.get("*", set()) | self.blocked.get(table.lower(), set())
        return column.lower() in names

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)
        con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)  # randomblob(1e9) gibi bellek bombalarına karşı
        return con

    def schema(self) -> list[dict]:
        con = self._connect()
        try:
            names = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY rowid")]
            out = []
            for name in names:
                quoted = '"' + name.replace('"', '""') + '"'
                columns = []
                for _, col, kind, *_ in con.execute(f"PRAGMA table_info({quoted})"):
                    info = {"ad": col, "tip": kind}
                    if self._is_blocked(name, col):
                        info["erisim"] = "engelli"
                    else:
                        # Az sayıda değer alan metin sütununda değerleri göster: model 'teslim edildi' diye uydurmasın.
                        c = '"' + col.replace('"', '""') + '"'
                        if kind.upper() == "TEXT":
                            values = [r[0] for r in con.execute(f"SELECT DISTINCT {c} FROM {quoted} LIMIT 9")]
                            if len(values) <= 8 and all(isinstance(v, str) and len(v) <= 40 for v in values):
                                info["degerler"] = values
                    columns.append(info)
                fks = [f"{r[3]} -> {r[2]}.{r[4]}" for r in con.execute(f"PRAGMA foreign_key_list({quoted})")]
                count = con.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0]
                out.append({"tablo": name, "satir": count, "sutunlar": columns, "baglar": fks})
            return out
        finally:
            con.close()

    def query(self, sql: str) -> QueryResult:
        tables: set[str] = set()
        denied: list[str] = []

        def authorize(action, arg1, arg2, _db, _trigger):
            if action == sqlite3.SQLITE_READ:
                if arg2 and self._is_blocked(arg1, arg2):
                    denied.append(f"{arg1}.{arg2}")
                    return sqlite3.SQLITE_DENY
                if arg1 in real_tables:  # WITH x AS (SELECT 42) gibi sahte tablolar sayılmaz
                    tables.add(arg1)
                return sqlite3.SQLITE_OK
            if action in _ALLOWED_ACTIONS:
                return sqlite3.SQLITE_OK
            denied.append("salt okunur olmayan işlem")
            return sqlite3.SQLITE_DENY

        con = self._connect()
        real_tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%'")}
        con.set_authorizer(authorize)
        deadline = time.monotonic() + TIMEOUT_SECONDS
        con.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        try:
            cursor = con.execute(sql)
            if cursor.description is None:
                raise QueryError("Yalnız sonuç döndüren SELECT/WITH sorgusu çalışır.")
            columns = [d[0] for d in cursor.description]
            rows = cursor.fetchmany(MAX_ROWS + 1)
        except (sqlite3.Error, sqlite3.Warning, MemoryError, ValueError) as e:
            if denied:
                raise QueryError(f"Erişim engelli: {', '.join(sorted(set(denied)))}. "
                                 "SELECT * yerine izinli sütunları tek tek yaz; engelli veri başka yoldan da alınamaz.") from e
            if "interrupted" in str(e):
                raise QueryError(f"Sorgu {TIMEOUT_SECONDS:g} saniyeyi aştı. Birleştirme koşullarını kontrol et.") from e
            raise QueryError(f"SQL hatası: {e}") from e
        finally:
            con.close()
        if not tables:
            raise QueryError("Sorgu hiçbir veri tablosu okumuyor. Tablo ve sütunlar zaten katalogda; sabit sayı seçmek kanıt değildir, hesap için calculate var.")
        clean = [[_cell(v) for v in row] for row in rows[:MAX_ROWS]]
        return QueryResult(columns, clean, len(rows) > MAX_ROWS, sorted(tables))


def _cell(value):
    if isinstance(value, bytes):
        return f"<{len(value)} bayt>"
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, str) and len(value) > MAX_CELL:
        return value[:MAX_CELL] + "…"
    return value
