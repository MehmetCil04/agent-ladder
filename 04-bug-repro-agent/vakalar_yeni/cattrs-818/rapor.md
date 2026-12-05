# msgspec converter cannot serialize typed deques

The msgspec converter passes `deque[int]` straight to msgspec when its element hook is a passthrough. Msgspec cannot encode deques, so serializing an otherwise supported collection raises `TypeError`. This also affects deque fields inside attrs classes and dataclasses.

```python
from collections import deque
from dataclasses import dataclass
from cattrs.preconf.msgspec import make_converter

@dataclass
class Queue:
    pending: deque[int]

converter = make_converter()
converter.dumps(Queue(deque([1, 2])))
# TypeError: Encoding objects of type collections.deque is unsupported
```

Expected: `b'{"pending":[1,2]}'`, which can be loaded back into the same class. A `list[int]` field already works.

Reproduced on Linux, Python 3.12.16, msgspec 0.21.1, cattrs main `d043dbdf0de697ca129e0fde9112113446f4fa47`.

