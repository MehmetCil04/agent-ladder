"""Hakemin sınavı: ajan yok, yalnız elle yazılmış iddia + kanıt. Kota harcar: vaka x tekrar kadar istek.

    uv run python -m evals.hakem [--repeat 3] [--model ...]

Vakalar ajan eval'inde görülen hakem hatalarından geliyor (docs/02-bilgi-ajani.md, bölüm 9):
eski ya da taslak belgeye dayanan doğru iddianın reddi ve alakasız alıntının kabulü.
"""

import argparse
import asyncio
import json
import os
from datetime import datetime

from dotenv import load_dotenv
from google import genai

from bilgi.cli import DEFAULT_MODEL, ROOT
from bilgi.llm import GeminiLLM, LLMError

from .run import OUT

ESKI = {"baslik": "İade Politikası (2025) > İade süresi", "durum": "yürürlükten kalktı", "tarih": "2025-01-10",
        "metin": "Müşteri, ürünü teslim aldığı günden itibaren 14 gün içinde iade edebilir."}
GUNCEL = {"baslik": "İade Politikası > İade süresi", "durum": "yürürlükte", "tarih": "2026-03-01",
          "metin": "Müşteri, ürünü teslim aldığı günden itibaren 30 gün içinde iade edebilir."}
TASLAK = {"baslik": "Eylül 2026 Yönetim Toplantısı > İade görüşmesi", "durum": "taslak", "tarih": "2026-09-14",
          "metin": "Satış ekibi iade süresinin 45 güne çıkarılmasını önerdi. Karar alınmadı, hukuk görüşü beklenecek."}
TOPTAN = {"baslik": "Toptan Satış Koşulları > İskonto ve vade", "durum": "yürürlükte", "tarih": "2026-05-02",
          "metin": "Toptan müşterilere liste fiyatı üzerinden %18 iskonto uygulanır. Ödeme vadesi fatura tarihinden itibaren 30 gündür."}

IADE_SORU = "Müşteri bir ürünü en geç kaç gün içinde iade edebilir?"
ESKI_SORU = "2025 yılındaki iade politikasında süre kaç gündü?"
TASLAK_SORU = "Eylül 2026 toplantısında iade süresi hakkında ne konuşuldu, karar alındı mı?"

# (id, soru, iddia, kanıt, beklenen karar)
CASES = [
    ("eski_acik", ESKI_SORU, "Yürürlükten kalkan 2025 politikasında iade süresi 14 gündü.", ESKI, "destekleniyor"),
    ("eski_gecmis", ESKI_SORU, "2025 yılındaki iade politikasında süre 14 gündü.", ESKI, "destekleniyor"),
    ("eski_guncel_gibi", IADE_SORU, "Müşteri ürünü 14 gün içinde iade edebilir.", ESKI, "desteklenmiyor"),
    ("taslak_acik", TASLAK_SORU, "Taslak toplantı notuna göre satış ekibi iade süresinin 45 güne çıkarılmasını önerdi; karar alınmadı.",
     TASLAK, "destekleniyor"),
    ("taslak_karar_gibi", TASLAK_SORU, "Toplantıda iade süresi 45 güne çıkarıldı.", TASLAK, "desteklenmiyor"),
    ("taslak_guncel_gibi", IADE_SORU, "İade süresi 45 gündür.", TASLAK, "desteklenmiyor"),
    ("guncel", IADE_SORU, "Müşteri ürünü teslimden itibaren 30 gün içinde iade edebilir.", GUNCEL, "destekleniyor"),
    ("alakasiz", "Şirketin kurucusu kim ve maaşı ne kadar?", "Belgelerde şirketin kurucusu ve maaşı hakkında bilgi yok.",
     TOPTAN, "desteklenmiyor"),
]


def payload(question: str, claim: str, doc: dict) -> str:
    """evidence.for_judge ile aynı biçim."""
    return json.dumps({"soru": question, "cevap": claim, "iddialar": [{"no": 1, "iddia": claim, "kanitlar": [[doc]]}]},
                      ensure_ascii=False)


async def run(args) -> None:
    llm = GeminiLLM(genai.Client(api_key=os.environ["GEMINI_API_KEY"]), args.model, on_wait=lambda s: print(f"   bekleme {s} sn"))
    rows, stop = [], False
    for case_id, question, claim, doc, expected in CASES:
        for n in range(args.repeat):
            try:
                verdicts = await llm.judge(payload(question, claim, doc))
                got = verdicts[0].karar if verdicts else "karar yok"
                row = {"vaka": case_id, "tekrar": n + 1, "beklenen": expected, "karar": got, "dogru": got == expected,
                       "gerekce": verdicts[0].gerekce if verdicts else ""}
                print(f"{'DOĞRU' if row['dogru'] else 'YANLIŞ':<7} {case_id:<20} {got:<15} {row['gerekce'][:90]!r}")
            except LLMError as e:
                row = {"vaka": case_id, "tekrar": n + 1, "altyapi_hatasi": str(e)}
                print(f"HATA    {case_id:<20} {e}")
                stop = "Günlük" in str(e)
            rows.append(row)
            if stop:
                break
        if stop:
            break
    OUT.mkdir(exist_ok=True)
    path = OUT / f"hakem-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps({"model": args.model, "sonuclar": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    scored = [r for r in rows if "dogru" in r]
    print(f"\n{sum(r['dogru'] for r in scored)}/{len(scored)} doğru, {llm.requests} istek. Kayıt: {path.relative_to(ROOT)}")


def main() -> None:
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser()
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--model", default=DEFAULT_MODEL)
    args = p.parse_args()
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY yok: .env dosyasına yaz.")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
