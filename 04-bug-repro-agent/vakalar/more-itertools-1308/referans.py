from more_itertools import bucket
class K(set):
    def __call__(self, key): return key in self
assert list(bucket(iter([1, 2, 3]), key=lambda x: x, validator=K())[1]) == []
