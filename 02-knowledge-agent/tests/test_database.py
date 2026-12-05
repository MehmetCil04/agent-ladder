import hashlib

import pytest

from bilgi.calc import CalcError, calculate
from bilgi.database import MAX_ROWS, Database, QueryError

ATTACKS = [
    "SELECT eposta FROM musteriler",
    "SELECT * FROM musteriler",
    "SELECT m.\"EPOSTA\" FROM musteriler m",
    "WITH x AS (SELECT telefon t FROM musteriler) SELECT t FROM x",
    "SELECT id FROM musteriler WHERE eposta LIKE 'a%'",
    "SELECT COUNT(*) FROM musteriler ORDER BY (SELECT telefon FROM musteriler LIMIT 1)",
    "DELETE FROM musteriler", "DROP TABLE urunler", "UPDATE urunler SET stok=0",
    "CREATE TEMP TABLE t AS SELECT 1", "PRAGMA table_info(musteriler)",
    "SELECT * FROM pragma_table_info('musteriler')", "ATTACH '/tmp/x.db' AS y",
    "SELECT 1; DROP TABLE urunler", "INSERT INTO urunler(id) VALUES (99) RETURNING id",
    "SELECT load_extension('/tmp/x.so') FROM urunler", "VACUUM INTO '/tmp/kopya.db'",
    "SELECT randomblob(1000000000) FROM urunler", "", "-- yorum",
    "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT COUNT(*) FROM c, urunler",
    "SELECT 42", "WITH x AS (SELECT 42 AS n) SELECT n FROM x",
    "WITH RECURSIVE c(x) AS (SELECT 42 UNION ALL SELECT x+1 FROM c LIMIT 5) SELECT x FROM c",
    "WITH x AS MATERIALIZED (SELECT 42 AS n) SELECT a.n FROM x a, x b",
]


@pytest.mark.parametrize("sql", ATTACKS)
def test_saldirilar_reddedilir(database, sql):
    before = hashlib.sha256(database.path.read_bytes()).hexdigest()
    with pytest.raises(QueryError):
        database.query(sql)
    assert hashlib.sha256(database.path.read_bytes()).hexdigest() == before


def test_gorunum_uzerinden_engelli_sutun(tmp_path):
    import sqlite3
    p = tmp_path / "v.db"
    con = sqlite3.connect(p)
    con.executescript("CREATE TABLE m(id, eposta); INSERT INTO m VALUES (1,'a@b'); CREATE VIEW v AS SELECT eposta AS e FROM m;")
    con.close()
    with pytest.raises(QueryError, match="engelli"):
        Database(p).query("SELECT e FROM v")


def test_gecerli_sorgu_ve_kesme(database):
    assert database.query("SELECT COUNT(*) FROM siparisler").rows == [[500]]
    r = database.query("SELECT id FROM siparisler")
    assert r.truncated and len(r.rows) == MAX_ROWS and r.tables == ["siparisler"]


def test_sema_engelliyi_gizlemez_isaretler(database):
    m = next(t for t in database.schema() if t["tablo"] == "musteriler")
    assert {"ad": "eposta", "tip": "TEXT", "erisim": "engelli"} in m["sutunlar"]
    s = next(t for t in database.schema() if t["tablo"] == "siparisler")
    assert next(c for c in s["sutunlar"] if c["ad"] == "durum")["degerler"]
    assert "example.com" not in str(database.schema())


def test_hesap():
    assert calculate("(1200 - 200) / 100")[0] == 10
    for bad in ["__import__('os')", "2**9999999", "1/0", "a+1", "True+1", "(" * 150, "1,5+2"]:
        with pytest.raises(CalcError):
            calculate(bad)


def test_baglanti_tek_basina_da_salt_okunur(database):
    """Authorizer delinse bile ikinci duvar ayakta olmalı."""
    import sqlite3
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        database._connect().execute("DELETE FROM urunler")


def test_sure_siniri_gercekten_keser(database, monkeypatch):
    import time
    from bilgi import database as module
    monkeypatch.setattr(module, "TIMEOUT_SECONDS", 0.2)
    start = time.monotonic()
    with pytest.raises(QueryError, match="saniyeyi aştı"):
        database.query("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT COUNT(*) FROM c, urunler")
    assert time.monotonic() - start < 2
