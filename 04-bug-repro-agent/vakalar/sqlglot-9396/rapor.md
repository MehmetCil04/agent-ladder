# Postgres: `$1,$2` (parameters with no whitespace between them) is tokenized as a dollar-quoted string

sqlglot 30.35.0 (also 30.21.0).

```python
import sqlglot
sqlglot.parse_one("SELECT a FROM t WHERE a IN ($1, $2)", read="postgres")  # parses
sqlglot.parse_one("SELECT a FROM t WHERE a IN ($1,$2)", read="postgres")   # TokenError
```

The same happens for `f($1)+$2`, `$1||$2`, `ARRAY[$1,$2]`, `(($1,$2),($3,$4))`, `$1::int,$2` and `(pg_catalog.current_schemas($1))[$2]`.

This form is common: `pg_stat_statements` replaces each constant with `$n` in place and keeps the client's spacing, so `IN (1,2)` is recorded as `IN ($1,$2)`. Drivers that bind `?,?` send `$1,$2` the same way.

**Cause.** In `Tokenizer._scan_string`, for a heredoc start with `HEREDOC_TAG_IS_IDENTIFIER`, the tag is everything up to the next `$`. The tokenizer falls back to `HEREDOC_STRING_ALTERNATIVE` only when the tag is all digits, contains whitespace, or reaches the end of the input. In `$1,$2` the tag is `1,`, so it looks for a closing `$1,$` that never comes.

PostgreSQL's rule (docs, "Dollar-Quoted String Constants"): the tag "follows the same rules as an unquoted identifier, except that it cannot contain a dollar sign". An identifier cannot start with a digit, so `$` followed by a digit is always a positional parameter.

A related case, probably the same scan: a parameter followed later by an empty string literal fails to tokenize too.

```python
sqlglot.tokenize("SELECT $1, ''", read="postgres")    # TokenError
sqlglot.tokenize("SELECT $1, 'x'", read="postgres")   # fine
sqlglot.tokenize("SELECT '', $1", read="postgres")    # fine
```

**Expected:** `$1,$2` tokenizes as two parameters, as `$1, $2` does; `$1, ''` tokenizes as a parameter and an empty string.

**Suggested fix:** treat `$tag$` as a dollar quote only when the tag is empty or is a valid unquoted identifier without `$`; otherwise fall back to the parameter token.
