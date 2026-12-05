from collections import deque
from dataclasses import dataclass
from cattrs.preconf.msgspec import make_converter
@dataclass
class Queue:
    pending: deque[int]
assert make_converter().dumps(Queue(deque([1, 2]))) == b'{"pending":[1,2]}'
