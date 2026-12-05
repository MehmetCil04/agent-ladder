from more_itertools import numeric_range
assert numeric_range(10**30) == numeric_range(10**30)
hash(numeric_range(10**30))
