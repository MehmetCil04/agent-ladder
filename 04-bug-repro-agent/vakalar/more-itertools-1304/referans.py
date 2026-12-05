from more_itertools import ichunked
assert [list(c) for c in ichunked(["a", "b"], 0)] == []
