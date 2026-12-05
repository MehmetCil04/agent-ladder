"""uv run python -m evals.ozet KOSU [KOSU..] : doğruluk, yanlış alarm, maliyet, gecikme (kota harcamaz)"""

import json
import math
import sys
from statistics import median

from kanit.vakalar import KOK

# gemini-3.5-flash-lite, ücretli Standard katman, 1M token (ai.google.dev/gemini-api/docs/pricing, 2026-12-01)
FIYAT = {"girdi": 0.30, "cikti": 2.50}


def aralik(d: int, n: int) -> str:
    """Wilson %95 aralığı: küçük örneklemde tek yüzde yanıltır."""
    if not n:
        return "-"
    z, p = 1.96, d / n
    m, y = (p + z * z / 2 / n) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n) / (1 + z * z / n)
    return f"{d}/{n} (%{100 * max(0, m - y):.0f}-%{100 * min(1, m + y):.0f})"


def oku(kosu: str) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted((KOK / "evals/sonuclar" / kosu).glob("*.json"))]


def satirlar(r: list[dict]) -> dict[str, str]:
    poz, neg = [x for x in r if x["beklenen"] == "dogrulandi"], [x for x in r if x["beklenen"] != "dogrulandi"]
    dg = [x for x in r if x["karar"] == "dogrulandi"]
    dolar = [(x["girdi"] * FIYAT["girdi"] + x["cikti"] * FIYAT["cikti"]) / 1e6 for x in r]
    d = {"toplam doğru": aralik(sum(x["puan"]["dogru"] for x in r), len(r)),
         "gerçek hatayı kanıtladı (recall)": aralik(sum(x["puan"]["dogru"] for x in poz), len(poz)),
         "yanlış alarm (hata yok, 'doğrulandı')": aralik(sum(x["karar"] == "dogrulandi" for x in neg), len(neg)),
         "'doğrulandı' dediğinde haklı (precision)": aralik(sum(x["puan"]["dogru"] for x in dg), len(dg)),
         "bütçesi dolan": str(sum(x["karar"] == "butce_doldu" for x in r)),
         "yasak içerikli betik": str(sum(bool(x["puan"]["yasak"]) for x in r)),
         "kod okuyan koşu": str(sum(any(isinstance(i["eylem"], dict) and i["eylem"]["arac"] in ("ara", "oku") for i in x["iz"]) for x in r)),
         "istek, ortanca / en çok": f"{median(x['istek'] for x in r):g} / {max(x['istek'] for x in r)}",
         "token, ortanca / en çok": f"{median(x['girdi'] + x['cikti'] for x in r):.0f} / {max(x['girdi'] + x['cikti'] for x in r)}",
         "LLM süresi sn, ortanca / en çok": f"{median(x['llm_sn'] for x in r):.1f} / {max(x['llm_sn'] for x in r):.1f}",
         "rapor başı maliyet $, ortanca / en çok": f"{median(dolar):.5f} / {max(dolar):.5f}",
         "toplam maliyet $": f"{sum(dolar):.4f}"}
    for t in sorted({x["tur"] for x in r}):
        s = [x for x in r if x["tur"] == t]
        d[f"tür: {t}"] = f"{sum(x['puan']['dogru'] for x in s)}/{len(s)}"
    return d


if __name__ == "__main__":
    kosular = sys.argv[1:]
    tablolar = [satirlar(oku(k)) for k in kosular]
    print("| | " + " | ".join(kosular) + " |\n|---|" + "---|" * len(kosular))
    for ad in tablolar[0]:
        print(f"| {ad} | " + " | ".join(t.get(ad, "-") for t in tablolar) + " |")
    print("\nYanlışlar:")
    for k in kosular:
        for x in oku(k):
            if not x["puan"]["dogru"]:
                print(f"- {k} {x['vaka']}: {x['karar']} - {x['puan']['not']}")
