"""DERS 5 - Kullanıcı arayüzü ve gözlemlenebilirlik.

Ajanın ne yaptığını göremezsen hatasını da bulamazsın. Her adım stderr'e yazılır;
rapor stdout'a gider, böylece `ajan ... --json | jq` gibi kullanılabilir.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv
from google import genai
from rich.console import Console
from rich.markdown import Markdown
from rich.markup import escape

from .agent import AgentError, run_agent
from .llm import GeminiLLM, LLMError
from .report import to_markdown
from .tools import ToolContext

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_HOSTS = {"api.github.com", "api.open-meteo.com", "pypi.org", "registry.npmjs.org"}
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="ajan", description="Dosyalarda arayan, API'den veri çeken rapor ajanı")
    p.add_argument("question", help="Araştırılacak soru")
    p.add_argument("--root", type=Path, default=Path.cwd(), help="Ajanın görebileceği klasör (varsayılan: bulunduğun yer)")
    p.add_argument("--out", type=Path, help="Raporu dosyaya yaz (.json ise JSON, değilse Markdown)")
    p.add_argument("--json", action="store_true", help="Raporu stdout'a JSON olarak bas")
    p.add_argument("--trace", type=Path, help="Tüm adımları JSONL olarak kaydet (dosya içeriği barındırır)")
    p.add_argument("--max-steps", type=int, default=10, help="Araştırma turu sınırı")
    p.add_argument("--allow-host", action="append", default=[], help="Sormadan izin verilecek API sunucusu")
    p.add_argument("--model", default=os.getenv("AJAN_MODEL", DEFAULT_MODEL))
    args = p.parse_args(argv)
    if args.max_steps < 1:
        p.error("--max-steps en az 1 olmalı")
    if not args.root.expanduser().is_dir():
        p.error(f"klasör bulunamadı: {args.root}")
    return args


def main(argv: list[str] | None = None) -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    args = parse_args(argv)
    err, out = Console(stderr=True), Console()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        err.print("[red]GEMINI_API_KEY yok.[/] https://aistudio.google.com/apikey adresinden al, "
                  f"{PROJECT_ROOT / '.env'} dosyasına yaz.")
        return 2

    def approve(url: str) -> bool:
        if not sys.stdin.isatty():
            return False  # soracak kimse yoksa güvenli taraf: hayır
        err.print(f"[yellow]Ajan yeni bir sunucuya erişmek istiyor:[/] {escape(url)}")
        return input(f"{urlsplit(url).hostname} için izin ver? [e/H] ").strip().lower() in {"e", "evet"}

    trace = args.trace.open("w", encoding="utf-8") if args.trace else None

    def on_event(kind: str, data: dict) -> None:
        if trace:
            trace.write(json.dumps({"time": time.time(), "kind": kind, **data}, ensure_ascii=False) + "\n")
            trace.flush()
        if kind == "tool":
            failed = data["outcome"].get("error")
            shown = json.dumps(data["args"], ensure_ascii=False)
            shown = shown if len(shown) <= 160 else shown[:160] + "…"
            err.print(f"[dim]{data['step']:>2}[/] [cyan]{escape(data['name'])}[/] {escape(shown)}", highlight=False)
            if failed:
                err.print(f"   [yellow]↳ {escape(failed[:200])}[/]", highlight=False)

    try:
        with httpx.Client(headers={"User-Agent": "file-research-agent/0.1"}) as http:
            ctx = ToolContext(args.root, approve, http, DEFAULT_HOSTS | {h.lower() for h in args.allow_host})
            llm = GeminiLLM(genai.Client(api_key=api_key), args.model,
                            on_wait=lambda s: err.print(f"[yellow]Kota/sunucu beklemesi: {s} sn[/]"))
            result = run_agent(args.question, llm, ctx, args.max_steps, on_event)
    except (AgentError, LLMError, httpx.HTTPError) as e:
        err.print(f"[red]Hata:[/] {escape(str(e))}")
        return 1
    except KeyboardInterrupt:
        err.print("[red]Durduruldu.[/]")
        return 130
    finally:
        if trace:
            trace.close()

    as_json, as_md = result.report.model_dump_json(indent=2), to_markdown(result.report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(as_json if args.out.suffix == ".json" else as_md, encoding="utf-8")
        err.print(f"[green]Rapor yazıldı:[/] {args.out}")
    if args.json:
        print(as_json)
    elif not args.out:
        out.print(Markdown(as_md))
    err.print(f"[dim]{result.requests} istek, {result.tokens} token[/]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
