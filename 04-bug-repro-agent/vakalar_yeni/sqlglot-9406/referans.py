import sqlglot
s = sqlglot.parse_one("SELECT like(s, 'a%')", read="postgres").sql("postgres")
assert s == "SELECT s LIKE 'a%'", s
