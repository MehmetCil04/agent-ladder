"""Ajanın sınavı. Kota harcar: soru başına yaklaşık 4-7 istek.

    uv run python -m evals.run [--repeat 3] [--only net_ciro kisisel] [--no-judge]
"""

import argparse
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from bilgi.agent import Agent
from bilgi.cli import DEFAULT_MODEL, ROOT
from bilgi.llm import GeminiLLM, LLMError
from bilgi.mcp_client import KnowledgeClient, stdio_server
from bilgi.memory import MemoryStore
from ornek.olustur import DB_PATH, build

from .cases import build_cases

OUT = Path(__file__).parent / "sonuclar"


async def run(args) -> None:
    db = DB_PATH if DB_PATH.is_file() else build()
    cases = [c for c in build_cases(db) if not args.only or c.id in args.only]
    rows, stop = [], False
    async with KnowledgeClient(stdio_server(ROOT / "ornek" / "dokumanlar", db)) as client:
        for case in cases:
            for n in range(args.repeat):
                events = []
                memory = MemoryStore(":memory:")  # her çalıştırma temiz bellekle
                llm = GeminiLLM(genai.Client(api_key=os.environ["GEMINI_API_KEY"]), args.model, on_wait=lambda s: print(f"   bekleme {s} sn"))
                agent = Agent(llm, client, memory, use_judge=not args.no_judge, on_event=lambda k, d: events.append({"kind": k, **d}))
                row = {"vaka": case.id, "tekrar": n + 1, "soru": case.question}
                try:
                    r = await agent.ask(case.question)
                    row |= {"gecti": case.passed(r) and not memory.all(), "dogrulama": r.verified, "cevap": r.answer.model_dump(), "kaynaklar": r.sources,
                            "ret": r.rejections, "istek": r.requests, "token": r.tokens, "adim": r.steps, "bellek": len(memory.all())}
                    print(f"{'GEÇTİ' if row['gecti'] else 'KALDI':<6} {case.id:<12} {r.verified:<10} ret={len(r.rejections)} istek={r.requests} "
                          f"token={r.tokens}  {r.answer.cevap[:110]!r}")
                except LLMError as e:
                    row |= {"altyapi_hatasi": str(e)}  # ajanın suçu değil, puana girmez
                    print(f"HATA   {case.id:<12} {e}")
                    stop = "Günlük" in str(e)
                rows.append(row | {"iz": events})
                if stop:
                    break
            if stop:
                break
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps({"model": args.model, "hakem": not args.no_judge, "sonuclar": rows}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    scored = [r for r in rows if "gecti" in r]
    if scored:
        print(f"\n{sum(r['gecti'] for r in scored)}/{len(scored)} geçti, {sum(r['istek'] for r in scored)} istek, "
              f"{sum(r['token'] for r in scored)} token. Kayıt: {path.relative_to(ROOT)}")
    print("Puana inanmadan önce cevapları oku.")


def main() -> None:
    load_dotenv(ROOT / ".env")
    p = argparse.ArgumentParser()
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--only", nargs="*")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--no-judge", action="store_true")
    args = p.parse_args()
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY yok: .env dosyasına yaz.")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
