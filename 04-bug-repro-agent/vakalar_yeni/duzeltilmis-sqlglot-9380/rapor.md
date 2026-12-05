# ClickHouse: CREATE VIEW ... DEFINER = <user> SQL SECURITY ... fails to parse (TypeError for DEFINER = default)

**Before you file an issue**
- read dialect: `clickhouse`, write dialect: `clickhouse`
- reproduced on main (0c79658) and on 30.35.0

**Fully reproducible code snippet**

```python
import sqlglot

for sql in [
    "CREATE VIEW db.v (`a` Int32) DEFINER = default SQL SECURITY DEFINER AS SELECT a FROM db.t",
    "CREATE VIEW db.v DEFINER = default SQL SECURITY DEFINER AS SELECT a FROM db.t",
    "CREATE VIEW db.v DEFINER = alice SQL SECURITY DEFINER AS SELECT a FROM db.t",
    "CREATE VIEW db.v SQL SECURITY DEFINER AS SELECT a FROM db.t",
]:
    try:
        ast = sqlglot.parse_one(sql, read="clickhouse")
        print(type(ast).__name__, ast.sql(dialect="clickhouse"))
    except Exception as e:
        print(type(e).__name__, str(e).splitlines()[0])
```

Output:

```
TypeError Parser.<lambda>() got an unexpected keyword argument 'default'
ParseError Cannot parse property 'SQL SECURITY'. Line 1, Col: 55.
Command CREATE VIEW db.v DEFINER = alice SQL SECURITY DEFINER AS SELECT a FROM db.t
Create CREATE VIEW db.v SQL SECURITY DEFINER AS SELECT a FROM db.t
```

The third statement also logs "contains unsupported syntax. Falling back to parsing as a 'Command'".

Expected: all four parse into `exp.Create` with the definer and SQL security properties and round-trip unchanged.

ClickHouse writes this clause itself. `SHOW CREATE` and `system.tables.create_table_query` print `DEFINER = <user> SQL SECURITY DEFINER` for every view created with `SQL SECURITY DEFINER` and for every refreshable materialized view. The user is often literally `default`, the built-in ClickHouse user. So any tool that parses view definitions read back from ClickHouse fails on these views. We hit it in DataHub's ClickHouse ingestion, where such views get no column-level lineage.

What I think happens: `_parse_definer` expects the MySQL form `user@host`, and ClickHouse has no host part.
- `DEFINER = alice`: `_parse_definer` returns None and the statement falls back to `Command`.
- `DEFINER = default`: `default` is tokenized as `DEFAULT`, so `_parse_definer` returns None. `_parse_property` then reads `DEFAULT SQL SECURITY` as a defaulted property and calls the `SQL SECURITY` parser with `default=True`, which it does not accept. Without a column list the same path ends in "Cannot parse property".

**Official Documentation**

https://clickhouse.com/docs/sql-reference/statements/create/view#sql_security: `[DEFINER = { user | CURRENT_USER }] [SQL SECURITY { DEFINER | INVOKER | NONE }]`

**LLM disclosure**

This report was prepared with the help of an LLM (Claude). Added after filing, as `CONTRIBUTING.md` asks to disclose LLM use.

