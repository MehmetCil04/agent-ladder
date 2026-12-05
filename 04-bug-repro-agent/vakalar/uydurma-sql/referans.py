import sqlglot
assert "DISTINCT" in sqlglot.parse_one("SELECT COUNT(DISTINCT a) FROM t").sql()
