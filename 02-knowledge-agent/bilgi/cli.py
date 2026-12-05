"""Kullanıcı arayüzü: tek soru ya da sohbet. Adımlar stderr'e, cevap stdout'a."""

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from mcp import MCPError
from rich.console import Console
from rich.markup import escape

from .agent import Agent, RunResult
from .llm import GeminiLLM, LLMError
from .mcp_client import KnowledgeClient, stdio_server
from .memory import MemoryStore

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = "gemini-3.5-flash-lite"
BADGES = {"kod+hakem": "[green]doğrulandı (kod + hakem)[/]", "kod": "[yellow]yalnız kod kontrolünden geçti[/]",
          "arama": "[yellow]arandı, bulunamadı[/]", "yok": "[red]doğrulanamadı[/]"}
HELP = "/bellek  kayıtları göster    /unut N  kaydı sil    /yeni  sohbeti sıfırla    /cik"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="bilgi", description="Belgeleri ve veritabanını MCP ile sorgulayan, cevabını doğrulayan ajan")
    p.add_argument("question", nargs="?", help="Soru (boşsa sohbet açılır)")
    p.add_argument("--docs", type=Path, default=ROOT / "ornek" / "dokumanlar")
    p.add_argument("--db", type=Path, default=ROOT / "ornek" / "poyraz.db")
    p.add_argument("--model", default=os.getenv("BILGI_MODEL", DEFAULT_MODEL))
    p.add_argument("--max-steps", type=int, default=10)
    p.add_argument("--budget", type=int, default=12_000, help="Bağlam bütçesi (tahmini token)")
    p.add_argument("--no-judge", action="store_true", help="Hakemi kapat (soru başına en az bir istek kazandırır)")
    p.add_argument("--no-memory", action="store_true", help="Uzun süreli belleği kapat")
    p.add_argument("--json", action="store_true")
    p.add_argument("--trace", type=Path, help="Tüm adımları JSONL kaydet (veri içerir)")
    args = p.parse_args(argv)
    if args.max_steps < 1:
        p.error("--max-steps en az 1 olmalı")
    if not args.docs.is_dir():
        p.error(f"klasör bulunamadı: {args.docs}")
    if not args.db.is_file():
        p.error(f"veritabanı bulunamadı: {args.db} (örnek için: uv run python -m ornek.olustur)")
    return args


def show(result: RunResult, as_json: bool, out: Console, err: Console) -> None:
    if as_json:
        print(json.dumps({**result.answer.model_dump(), "dogrulama": result.verified, "kaynaklar": result.sources,
                          "istek": result.requests, "token": result.tokens}, ensure_ascii=False, indent=2))
        return
    out.print(f"\n{escape(result.answer.cevap)}", highlight=False)
    if result.answer.eksikler:
        out.print(f"[yellow]Eksik:[/] {escape(result.answer.eksikler)}", highlight=False)
    for s in result.sources:
        out.print(f"[dim]{escape(s)}[/]", highlight=False)
    err.print(f"{BADGES[result.verified]} [dim]· {result.steps} adım, {result.requests} istek, {result.tokens} token, "
              f"{len(result.rejections)} ret[/]")


async def run(args: argparse.Namespace, api_key: str, out: Console, err: Console, trace) -> int:
    def on_event(kind: str, data: dict) -> None:
        if trace:
            trace.write(json.dumps({"time": time.time(), "kind": kind, **data}, ensure_ascii=False, default=str) + "\n")
            trace.flush()
        if kind == "tool":
            shown = json.dumps(data["args"], ensure_ascii=False, default=str)
            err.print(f"[dim]{data['step']:>2}[/] [cyan]{escape(data['name'])}[/] {escape(shown[:160])}", highlight=False)
            problem = data["outcome"].get("nedenler") or data["outcome"].get("error")
            if problem:
                err.print(f"   [yellow]↳ {escape(str(problem)[:300])}[/]", highlight=False)
        elif kind == "compact":
            err.print(f"   [magenta]bağlam sıkıştırıldı: {data['count']} sonuç[/]")
        elif kind in ("judge_error", "summary_error"):
            err.print(f"   [yellow]{kind}: {escape(data['error'])}[/]")

    memory = None if args.no_memory else MemoryStore(ROOT / "var" / "bellek.db")
    llm = GeminiLLM(genai.Client(api_key=api_key), args.model, on_wait=lambda s: err.print(f"[yellow]Kota beklemesi: {s} sn[/]"))
    async with KnowledgeClient(stdio_server(args.docs, args.db)) as client:
        agent = Agent(llm, client, memory, use_judge=not args.no_judge, max_steps=args.max_steps,
                      context_budget=args.budget, on_event=on_event)
        if args.question:
            show(await agent.ask(args.question), args.json, out, err)
            return 0
        err.print(f"[dim]{HELP}[/]")
        while True:
            try:
                line = (await asyncio.to_thread(input, "\nsoru> ")).strip()
            except EOFError:
                return 0
            if line in ("/cik", "/çık"):
                return 0
            if line == "/yeni":
                agent.session.turns.clear()
                agent.session.summary = ""
            elif line == "/bellek" and memory:
                for m in memory.all():
                    out.print(f"{m.id}. ({m.kind}) {escape(m.text)}")
            elif line.startswith("/unut ") and memory and line[6:].strip().isdigit():
                out.print("silindi" if memory.forget(int(line[6:])) else "öyle bir kayıt yok")
            elif line.startswith("/"):
                err.print(HELP)
            elif line:
                try:
                    show(await agent.ask(line), args.json, out, err)
                except LLMError as e:
                    err.print(f"[red]Hata:[/] {escape(str(e))}")


def main(argv: list[str] | None = None) -> int:
    load_dotenv(ROOT / ".env")
    args = parse_args(argv)
    err, out = Console(stderr=True), Console()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        err.print(f"[red]GEMINI_API_KEY yok.[/] {ROOT / '.env'} dosyasına yaz (aşama 1'deki anahtar olur).")
        return 2
    trace = args.trace.open("w", encoding="utf-8") if args.trace else None
    try:
        return asyncio.run(run(args, api_key, out, err, trace))
    except (LLMError, MCPError) as e:
        err.print(f"[red]Hata:[/] {escape(str(e))}")
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if trace:
            trace.close()


if __name__ == "__main__":
    sys.exit(main())
