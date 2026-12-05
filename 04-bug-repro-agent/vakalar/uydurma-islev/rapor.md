# sliding_median returns the wrong value for even window sizes

`more_itertools.sliding_median` averages the wrong pair when `n` is even.

```python
from more_itertools import sliding_median
list(sliding_median([1, 5, 2, 8], n=2))
# [3.0, 3.5, 10.0]   <- last value should be 5.0
```

The two heaps are rebalanced before the outgoing element is removed, so the last window reads a stale value. Reproduced on current main. I have a patch ready.
