import sqlglot
e = sqlglot.parse_one("SELECT a FROM t WHERE a IN ($1,$2)", read="postgres")
assert len(list(e.find_all(sqlglot.exp.Parameter))) == 2
