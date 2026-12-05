"""Uçtan uca sınav. Kota harcar (vaka başına 1-20 istek).

    uv run python -m evals.run [--only celiski] [--repeat 2] [--elestirisiz]
    uv run python -m evals.run --rescore evals/sonuclar/DOSYA.json     # kota harcamaz
"""

import argparse
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from orkestra.graph import build_graph, open_checkpointer, run, thread
from orkestra.llm import DEFAULT_MODEL, DailyQuotaError, GeminiLLM, LLMError
from orkestra.nodes import Deps
from orkestra.sources import fixed_sources

from .cases import CASES, verdict

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).parent / "sonuclar"


def run_case(case, n: int, args, client) -> dict:
    tmp, events = Path(tempfile.mkdtemp()), []
    llm = GeminiLLM(client, args.model, judge_model=args.hakem_model, on_wait=lambda s: print(f"   bekleme {s} sn"))
    g = build_graph(Deps(llm, fixed_sources(ROOT / "ornek"), tmp / "yayin", use_critic=not args.elestirisiz, max_requests=40,
                         on_event=lambda k, d: events.append({"olay": k, **d})), open_checkpointer(tmp / "k.db"))
    row = {"vaka": case.id, "tekrar": n, "istek_metni": case.istek}
    cfg = thread("eval")
    try:
        run(g, {"istek": case.istek}, cfg)
    except LLMError as e:
        return row | {"altyapi_hatasi": str(e), "gunluk": isinstance(e, DailyQuotaError), "iz": events}
    snap = g.get_state(cfg)
    published = len(list((tmp / "yayin").glob("*"))) if (tmp / "yayin").exists() else 0
    return row | {"durum": snap.values, "onayda": bool(snap.interrupts), "yayin": published, "iz": events}


def score(rows: list[dict]) -> None:
    by_id = {c.id: c for c in CASES}
    passed = total = requests = tokens = 0
    for r in rows:
        if "altyapi_hatasi" in r:
            print(f"HATA   {r['vaka']:<11} {r['altyapi_hatasi']}")  # ajanın suçu değil, puana girmez
            continue
        s, why = r["durum"], verdict(by_id[r["vaka"]], r["durum"], r["onayda"], r["yayin"])
        audits = s.get("denetimler", [])
        caught = {k: sum(bool(a["kusurlar"]) for a in audits if a["kapi"] == k) for k in ("kod", "elestirmen")}
        total, passed = total + 1, passed + (not why)
        requests, tokens = requests + s.get("istek_sayisi", 0), tokens + s.get("token", 0)
        print(f"{'KALDI' if why else 'GEÇTİ':<6} {r['vaka']:<11} istek={s.get('istek_sayisi', 0):<3} token={s.get('token', 0):<6} not={len(s.get('notlar', []))} "
              f"taslak={s.get('taslak_no', 0)} ret(kod/eleştirmen)={caught['kod']}/{caught['elestirmen']} {'; '.join(why)}")
    print(f"\n{passed}/{total} geçti, {requests} istek, {tokens} token. Puana inanmadan önce taslakları oku.")


def main() -> None:
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser()
    p.add_argument("--only", nargs="*")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--hakem-model")
    p.add_argument("--elestirisiz", action="store_true")
    p.add_argument("--rescore", type=Path)
    args = p.parse_args()
    if args.rescore:
        return score(json.loads(args.rescore.read_text(encoding="utf-8"))["sonuclar"])
    client, rows = genai.Client(api_key=os.environ["GEMINI_API_KEY"]), []
    for case in [c for c in CASES if not args.only or c.id in args.only]:
        for n in range(args.repeat):
            rows.append(run_case(case, n + 1, args, client))
            if rows[-1].get("gunluk"):
                break
        if rows and rows[-1].get("gunluk"):
            break
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps({"model": args.model, "elestirmen": not args.elestirisiz, "sonuclar": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    score(rows)
    print(f"Kayıt: {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
