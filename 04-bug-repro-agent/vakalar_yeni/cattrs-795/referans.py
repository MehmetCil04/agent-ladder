from __future__ import annotations
from datetime import datetime, timezone
from attrs import define
from cattrs.preconf.msgspec import make_converter
c = make_converter()
c.register_unstructure_hook(datetime, lambda d: int(d.timestamp()))
@define
class Event:
    at: datetime
    children: list[Event]
ts = datetime(2026, 1, 1, tzinfo=timezone.utc)
r = c.unstructure(Event(ts, [Event(ts, [])]))
assert r == {"at": 1767225600, "children": [{"at": 1767225600, "children": []}]}, r
