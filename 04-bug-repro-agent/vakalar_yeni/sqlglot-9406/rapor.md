# postgres: like(s, p) is parsed with its arguments swapped

PostgreSQL has a builtin function like(string, pattern), the one behind ~~. The postgres dialect parses the function form with SQLite's argument order, like(pattern, string), so the generated SQL tests the opposite match.


```python
import sqlglot

print(sqlglot.parse_one("SELECT like(s, 'a%')", read="postgres").sql("postgres"))
# SELECT 'a%' LIKE s
```

**Expected: SELECT s LIKE 'a%'.**

This is #6172 again, for Postgres: that issue was fixed by mapping LIKE to build_like(exp.Like) in Spark, and Postgres still inherits the base [build_like](https://github.com/tobymao/sqlglot/blob/c891883e936dbeae7fb8af84ec96d43ac4dcbda0/sqlglot/parser.py#L64-L66), which uses SQLite's order.
