from more_itertools import bucket
s = bucket(["a1", "b1", "a2"], key=lambda x: x[0])
"c" in s
assert sorted(s) == ["a", "b"]
