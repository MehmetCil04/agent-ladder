import sqlglot
sqlglot.parse_one("CREATE VIEW db.v (`a` Int32) DEFINER = default SQL SECURITY DEFINER AS SELECT a FROM db.t", read="clickhouse")
