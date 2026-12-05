# Transpiling EXTRACT(dow/doy FROM x) to T-SQL generates invalid DATEPART(DOW/DOY, x)

**Fully reproducible code snippet**

```python
from sqlglot import transpile

print(transpile("SELECT EXTRACT(dow FROM x)", read="postgres", write="tsql")[0])
# SELECT DATEPART(DOW, x)

print(transpile("SELECT EXTRACT(doy FROM x)", read="postgres", write="tsql")[0])
# SELECT DATEPART(DOY, x)

print(transpile("SELECT DATE_PART('dow', x)", read="postgres", write="tsql")[0])
# SELECT DATEPART(DOW, x)
```

**Expected**

`DOW` and `DOY` are not valid T-SQL datepart names, so the generated SQL fails at runtime with *"'DOW' is not a recognized datepart option"*. Per the [T-SQL DATEPART docs](https://learn.microsoft.com/en-us/sql/t-sql/functions/datepart-transact-sql), day-of-week is `WEEKDAY`/`dw` and day-of-year is `DAYOFYEAR`/`dy`/`y`:

```sql
SELECT DATEPART(WEEKDAY, x)
SELECT DATEPART(DAYOFYEAR, x)
```

**Root cause**

The T-SQL parser normalizes datepart aliases via `Dialect.DATE_PART_MAPPING`, so the same repo already maps the aliases correctly on the read side:

```python
from sqlglot import parse_one
print(parse_one("SELECT DATEPART(DOW, x)", read="tsql").sql(dialect="tsql"))
# SELECT DATEPART(WEEKDAY, x)
```

However, `TSQLGenerator.extract_sql` renders `DATEPART(<part>)` without applying that mapping, so datepart aliases coming from other dialects (e.g. Postgres `EXTRACT(dow FROM x)`) leak into the generated T-SQL as invalid datepart names.

Observed on current main (commit `729afd9`).
