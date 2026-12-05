"""Küçük hesap makinesi. Aşama 1'de model toplamayı yanlış yapmıştı: aritmetik kodun işidir. eval() KULLANILMAZ."""

import ast
import operator

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


class CalcError(Exception):
    pass


def calculate(expression: str) -> tuple[float, list[float]]:
    """(sonuç, kullanılan sayılar). Sayıların kanıttan geldiğini evidence.py denetler."""
    if len(expression) > 200:
        raise CalcError("İfade çok uzun.")
    operands: list[float] = []

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            operands.append(float(node.value))
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        raise CalcError("Yalnız sayı, + - * / ve parantez. Ondalık ayırıcı nokta, binlik ayırıcı yok: 1234.5")

    try:
        return round(float(walk(ast.parse(expression, mode="eval"))), 6), operands
    except (SyntaxError, ZeroDivisionError, OverflowError, RecursionError, ValueError) as e:
        raise CalcError(f"Hesaplanamadı: {e}") from e
