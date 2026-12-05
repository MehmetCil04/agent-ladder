import sqlglot
sqlglot.parse_one("SELECT x FROM t ARRAY JOIN f(s).a AS x", read="clickhouse")
