# parse_one drops DISTINCT inside COUNT

`SELECT COUNT(DISTINCT a) FROM t` is round-tripped without the DISTINCT keyword, which silently changes query results.

```python
import sqlglot
print(sqlglot.parse_one("SELECT COUNT(DISTINCT a) FROM t").sql())
# SELECT COUNT(a) FROM t
```

Expected the DISTINCT to be preserved. Happens for every dialect. sqlglot 30.35.0.
