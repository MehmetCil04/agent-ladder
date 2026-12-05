# QuotedString: octal, \x and \u escape translation broken by f-string braces in unquote_scan_re

pyparsing 3.3.3 and main (f803ae8).

The 3.2 notes say "``QuotedString`` now handles translation of escaped integer, hex, octal, and Unicode sequences to their corresponding characters" (docs/whats_new_in_3_2.rst:46). For octal, hex and `\u` escapes it does not:

```python
from pyparsing import QuotedString
q = QuotedString('"', esc_char='\\')
q.parse_string(r'"\101"')[0]    # '101',     expected 'A'
q.parse_string(r'"\x41"')[0]    # 'x41',     expected 'A'
q.parse_string(r'"A"')[0]  # 'u0041',   expected 'A'
q.parse_string(r'"\043"')[0]    # '\x0043',  expected '#'
```

Cause: `unquote_scan_re` is built from rf-strings (core.py, `QuotedString.__init__`), so `{3}`, `{2}` and `{4}` are f-string replacement fields rather than regex quantifiers. The compiled pattern contains `\\[0-7]3|\\0|\\x[0-9a-fA-F]2|\\u[0-9a-fA-F]4`, i.e. one digit followed by a literal `3`, `2` or `4`. `\x42` happens to give `'B'` only because its last character is `2`.

Fix: write the quantifiers as `{{3}}`, `{{2}}`, `{{4}}`, or build that alternation outside the f-string.

The existing test (tests/test_unit.py:6592) writes the escapes in a non-raw literal, so Python expands them before pyparsing sees them and the test passes either way. A regression test needs raw strings.

(Found with the help of an AI code-auditing agent; I reran the reproducer above on 3.3.3.)

