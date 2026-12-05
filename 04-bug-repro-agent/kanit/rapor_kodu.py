"""LLM'siz rakip: rapordaki python bloklarını birleştirip olduğu gibi çalıştır."""

import re


def rapordaki_kod(rapor: str) -> str:
    bloklar = re.findall(r"```(?:python|py)\n(.*?)```", rapor, re.S)
    satirlar = []
    for b in bloklar:
        if ">>>" in b:  # etkileşimli oturum: yalnız komut satırları
            b = "\n".join(s[4:] for s in b.splitlines() if s.startswith((">>> ", "... ")))
        satirlar.append(b)
    return "\n".join(satirlar)
