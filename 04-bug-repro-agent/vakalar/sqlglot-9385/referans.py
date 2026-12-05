import sqlglot
s = sqlglot.transpile("SELECT EXTRACT(YEAR FROM CAST(d AS DATE)) FROM t", read="postgres", write="sqlite")[0]
assert "EXTRACT" not in s, s
