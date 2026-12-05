"""Eval'i çalıştırır:  uv run python -m evals.run --repeat 3 [--only port todo]

Her soru birkaç kez sorulur, çünkü model aynı soruya her seferinde aynı cevabı vermez.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from google import genai
from rich.console import Console
from rich.table import Table

from ajan.agent import AgentError, run_agent
from ajan.cli import DEFAULT_HOSTS, DEFAULT_MODEL, PROJECT_ROOT
from ajan.llm import GeminiLLM, LLMError
from ajan.report import Report
from ajan.tools import ToolContext

from .cases import PROJECT, Case, Run, build_cases, pypi_versions

RESULTS = Path(__file__).parent / "sonuclar"


def run_once(case: Case, client: genai.Client, model: str, max_steps: int, con: Console) -> dict:
    calls: list[dict] = []
    llm = GeminiLLM(client, model, on_wait=lambda s: con.print(f"[yellow]  bekleme: {s} sn[/]"))
    out = {"case": case.id, "requests": 0, "tokens": 0, "checks": {}, "calls": calls}
    start = time.monotonic()

    def on_event(kind: str, data: dict) -> None:
        if kind == "tool":
            calls.append({k: data[k] for k in ("step", "name", "args", "outcome")})

    try:
        with httpx.Client(headers={"User-Agent": "file-research-agent/0.1"}) as http:
            ctx = ToolContext(PROJECT, lambda url: False, http, set(DEFAULT_HOSTS))
            r = run_agent(case.question, llm, ctx, max_steps, on_event)
    except AgentError as e:  # rapor üretememek ajanın başarısızlığıdır
        out |= {"status": "kaldı", "error": str(e)}
    except (LLMError, httpx.HTTPError) as e:  # kota/ağ sorunu: ajanın suçu değil, puana katılmaz
        out |= {"status": "hata", "error": str(e)}
    else:
        run = Run(r.report, calls)
        checks = {name: bool(check(run)) for name, check in case.checks.items()}
        out |= {"status": "geçti" if all(checks.values()) else "kaldı", "checks": checks,
                "requests": r.requests, "tokens": r.tokens, "report": r.report.model_dump()}
    out["seconds"] = round(time.monotonic() - start, 1)
    return out


def rescore(path: Path, cases: list[Case]) -> list[dict]:
    """Kayıtlı cevapları güncel kontrollerle yeniden puanlar (kota harcamaz)."""
    by_id = {c.id: c for c in cases}
    runs = [r for r in json.loads(path.read_text(encoding="utf-8"))["runs"] if r["case"] in by_id]
    for r in runs:
        if "report" in r:
            run = Run(Report.model_validate(r["report"]), r["calls"])
            r["checks"] = {n: bool(c(run)) for n, c in by_id[r["case"]].checks.items()}
            r["status"] = "geçti" if all(r["checks"].values()) else "kaldı"
    return runs


def rejections(runs: list[dict]) -> int:
    """Reddedilen rapor sayısı. Puana katılmaz ama her ret boşa giden bir istektir."""
    return sum(c["name"] == "submit_report" and "error" in c["outcome"] for r in runs for c in r["calls"])


def summarize(cases: list[Case], runs: list[dict], con: Console) -> None:
    table = Table(title="Eval sonucu")
    for col in ("vaka", "neyi ölçüyor", "geçti", "ort. istek", "ort. token", "ret", "kalan kontroller"):
        table.add_column(col)
    for case in cases:
        mine = [r for r in runs if r["case"] == case.id]
        scored = [r for r in mine if r["status"] != "hata"]
        ok = [r for r in scored if r["status"] == "geçti"]
        done = [r for r in scored if r["requests"]]
        failed = sorted({n for r in scored for n, v in r["checks"].items() if not v}
                        | {"rapor yok" for r in scored if "error" in r})
        errors = len(mine) - len(scored)
        table.add_row(case.id, case.measures, f"{len(ok)}/{len(scored)}" + (f" (+{errors} hata)" if errors else ""),
                      f"{sum(r['requests'] for r in done) / len(done):.1f}" if done else "-",
                      f"{sum(r['tokens'] for r in done) / len(done):,.0f}" if done else "-",
                      str(rejections(mine)), ", ".join(failed))
    con.print(table)
    scored = [r for r in runs if r["status"] != "hata"]
    passed = sum(r["status"] == "geçti" for r in scored)
    if scored:
        con.print(f"[bold]Başarı: {passed}/{len(scored)} (%{100 * passed / len(scored):.0f})[/]  "
                  f"{rejections(runs)} ret, "
                  f"toplam {sum(r['requests'] for r in runs)} istek, {sum(r['tokens'] for r in runs):,} token")


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    p = argparse.ArgumentParser(prog="evals.run")
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--only", nargs="*", help="Yalnız bu vakalar")
    p.add_argument("--max-steps", type=int, default=10)
    p.add_argument("--pause", type=float, default=3, help="Çalıştırmalar arası saniye (dakikalık kota için)")
    p.add_argument("--rescore", type=Path, help="Yeni çalıştırma yapma; bu sonuç dosyasını yeniden puanla")
    p.add_argument("--model", default=os.getenv("AJAN_MODEL", DEFAULT_MODEL))
    args = p.parse_args()
    con = Console(width=150)
    if args.rescore:
        cases = build_cases(pypi_versions())
        summarize(cases, rescore(args.rescore, cases), con)
        return 0
    if not os.getenv("GEMINI_API_KEY"):
        con.print("[red]GEMINI_API_KEY yok.[/]")
        return 2

    cases = [c for c in build_cases(pypi_versions()) if not args.only or c.id in args.only]
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    runs: list[dict] = []
    # Tur tur ilerle: kota yarıda biterse her vakadan en azından birkaç sonuç olur.
    for i in range(args.repeat):
        for case in cases:
            r = run_once(case, client, args.model, args.max_steps, con)
            runs.append(r)
            con.print(f"{i + 1}. tur {case.id:<11} {r['status']:<6} {r['requests']} istek {r['tokens']:>6} token "
                      f"{[n for n, v in r['checks'].items() if not v] or ''} {r.get('error', '')}", highlight=False)
            path.write_text(json.dumps({"model": args.model, "runs": runs}, ensure_ascii=False, indent=1), encoding="utf-8")
            if "Günlük" in r.get("error", ""):
                con.print("[red]Günlük kota bitti, duruyorum.[/]")
                summarize(cases, runs, con)
                return 1
            time.sleep(args.pause)
    summarize(cases, runs, con)
    con.print(f"Ayrıntı: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
