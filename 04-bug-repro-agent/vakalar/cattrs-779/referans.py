from typing import Literal, Union
from attrs import define
from cattrs import Converter
from cattrs.gen import make_dict_structure_fn, override
@define
class A:
    kind: Literal["a"]
    a_val: int
@define
class B:
    kind: Literal["b"]
    b_val: int
c = Converter()
for cl in (A, B):
    c.register_structure_hook(cl, make_dict_structure_fn(cl, c, kind=override(rename="type")))
assert c.structure({"type": "a", "a_val": 1}, Union[A, B]) == A("a", 1)
