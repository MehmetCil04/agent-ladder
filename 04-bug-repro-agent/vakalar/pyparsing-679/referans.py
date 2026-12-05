from pyparsing import QuotedString
assert QuotedString('"', esc_char="\\").parse_string(r'"\101"')[0] == "A"
