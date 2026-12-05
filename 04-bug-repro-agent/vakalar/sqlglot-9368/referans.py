from sqlglot import transpile
s = transpile("SELECT EXTRACT(dow FROM x)", read="postgres", write="tsql")[0]
assert "DOW" not in s.replace("DAYOFWEEK", ""), s
