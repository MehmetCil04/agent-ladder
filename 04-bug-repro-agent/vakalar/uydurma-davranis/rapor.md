# iterutils.chunked silently drops the last incomplete chunk

`chunked` loses data when the input length is not a multiple of `size`.

```python
>>> from boltons.iterutils import chunked
>>> chunked(range(10), 3)
[[0, 1, 2], [3, 4, 5], [6, 7, 8]]
```

Expected `[[0, 1, 2], [3, 4, 5], [6, 7, 8], [9]]`. The final partial slice is discarded by the length check in `chunked_iter`. This is silent data loss and we hit it in production.
