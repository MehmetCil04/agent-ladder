"""Kullanıcı arayüzü. Her komut ayrı bir süreç; aralarındaki tek bağ var/kayit.db.

    baslat "istek"   yeni akış (onayda durur)        devam ID [--butce N]  çöken/kotaya takılan akışı sürdür
    karar ID         taslağı oku, karar ver          liste                 bütün akışlar
    gecmis ID        kayıt noktaları                 catal ID ADIM --not   geçmişe dön, başka dal aç
    cizim            graf (mermaid)
"""

import argparse
import json
import os
import secrets
import sys
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from langgraph.types import Command
from rich.console import Console
from rich.markup import escape

from .graph import build_graph, open_checkpointer, run, thread
from .llm import DEFAULT_MODEL, LLMError, GeminiLLM
from .nodes import Deps
from .publish import PublishError
from .sources import fixed_sources, live_sources

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "var" / "kayit.db"
CHOICES = {"o": "onayla", "d": "duzelt", "a": "arastir", "r": "reddet"}


def parse_args(argv):
    p = argparse.ArgumentParser(prog="orkestra", description="Araştır → yaz → eleştir → insana sor → yayınla")
    p.add_argument("--model", default=os.getenv("ORKESTRA_MODEL", DEFAULT_MODEL))
    p.add_argument("--hakem-model", help="Eleştirmen için ayrı model (kör noktalar ayrışsın)")
    p.add_argument("--elestirisiz", action="store_true", help="Eleştirmeni kapat (karşılaştırma için)")
    p.add_argument("--sabit", action="store_true", help="İnternet yerine ornek/ klasörünü kullan")
    p.add_argument("--butce", type=int, default=60, help="Akış başına en çok istek")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("baslat").add_argument("istek")
    for name in ("devam", "karar", "gecmis"):
        sub.add_parser(name).add_argument("id")
    c = sub.add_parser("catal")
    c.add_argument("id")
    c.add_argument("adim", type=int, help="gecmis çıktısındaki numara")
    c.add_argument("--not", dest="not_", default="", help="Yeni dala eklenecek yönlendirme")
    sub.add_parser("liste")
    sub.add_parser("cizim")
    return p.parse_args(argv)


class App:
    def __init__(self, args, llm, out: Console, err: Console, trace: Path | None = None):
        self.out, self.err, self.trace = out, err, trace
        self.checkpointer = open_checkpointer(DB)
        sources = fixed_sources(ROOT / "ornek") if args.sabit else live_sources()
        self.graph = build_graph(Deps(llm, sources, ROOT / "yayin", use_critic=not args.elestirisiz, max_requests=args.butce,
                                      on_event=self.on_event), self.checkpointer)

    def on_event(self, kind: str, data: dict) -> None:
        if self.trace:
            with self.trace.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"zaman": time.time(), "olay": kind, **data}, ensure_ascii=False, default=str) + "\n")
        line = {
            "rota": lambda d: f"[cyan]yönlendirici[/] → {d['rota']}: {escape(d['gerekce'])}",
            "plan": lambda d: f"[cyan]yönetici[/] (tur {d['tur']}): {escape(d['gerekce'])}" + "".join(
                f"\n   → [blue]{t['isci']}[/]: {escape(t['soru'])}" for t in d["gorevler"]),
            "arac": lambda d: f"   [dim]{d['isci']} · {d['arac']} {escape(json.dumps(d['girdi'], ensure_ascii=False)[:90])}"
                              f"{' ✘ ' + escape(str(d['cikti'].get('nedenler') or d['cikti']['error'])[:140]) if 'error' in d['cikti'] else ''}[/]",
            "rapor": lambda d: f"   [green]{d['isci']}[/]: {d['not']} not, {d['dusen']} düşen. {escape(d['ozet'])}",
            "taslak": lambda d: f"[cyan]yazar[/] → taslak {d['no']}: {escape(d['taslak']['baslik'])}",
            "denetim": lambda d: f"[cyan]{d['kapi']} kapısı[/] (taslak {d['taslak']}): " + ("[green]temiz[/]" if not d["kusurlar"] else
                                 "".join(f"\n   [yellow]✘ {escape(k)}[/]" for k in d["kusurlar"])),
            "elestirmen_coktu": lambda d: f"[red]eleştirmen çöktü:[/] {escape(d['hata'])}",
        }.get(kind)
        if line:
            self.err.print(line(data), highlight=False)

    def state(self, tid: str):
        return self.graph.get_state(thread(tid))

    def drive(self, value, tid: str, config=None) -> int:
        """Grafı sonuna, kesintiye ya da hataya kadar yürütür; kesintide insana sorar."""
        config = config or thread(tid)
        while True:
            try:
                run(self.graph, value, config)
            except (LLMError, PublishError) as e:
                self.err.print(f"[red]Durdu:[/] {escape(str(e))}\nDurum kayıtlı. Sürdürmek için: uv run orkestra devam {tid}")
                return 1
            except KeyboardInterrupt:
                self.err.print(f"\nYarıda kesildi, durum kayıtlı: uv run orkestra devam {tid}")
                return 130
            config = thread(tid)
            snap = self.state(tid)
            if not snap.interrupts:
                self.finish(snap.values)
                return 0
            answer = self.ask(snap.interrupts[0].value, snap.values)
            if answer is None:
                self.err.print(f"[yellow]Onay bekliyor.[/] Bilgisayarı kapatabilirsin: uv run orkestra karar {tid}")
                return 0
            value = Command(resume=answer)

    def ask(self, shown: dict, values: dict) -> dict | None:
        color = "red" if shown["etiket"] == "kusurlu" else "green"
        self.out.rule("ONAY")
        self.out.print(escape(shown["metin"]), highlight=False)
        self.out.rule()
        self.err.print(f"[{color}]denetim: {shown['etiket']}[/] · {values['taslak_no']} taslak, {len(values['notlar'])} not, "
                       f"{values['istek_sayisi']} istek, {values['token']} token", highlight=False)
        for k in shown["kusurlar"]:
            self.err.print(f"   [yellow]✘ {escape(k)}[/]", highlight=False)
        if shown["hata"]:
            self.err.print(f"[red]{escape(shown['hata'])}[/]")
        if not sys.stdin.isatty():
            return None
        while True:
            key = input("\n[o]nayla  [d]üzelt  [a]raştır  [r]eddet  [s]onra > ").strip().lower()[:1]
            if key == "s":
                return None
            if key in CHOICES:
                break
        note = input("not> ").strip() if key in "da" else ""
        force = key == "o" and shown["etiket"] == "kusurlu" and input("Denetimden geçmedi, yine de? (evet yaz) > ").strip() == "evet"
        return {"karar": CHOICES[key], "ozet": shown["ozet"], "not_": note, "yine_de": force}

    def finish(self, values: dict) -> None:
        self.out.print(escape(values.get("cikti", "")), highlight=False)
        self.err.print(f"[dim]{values.get('sonuc')} · {values.get('istek_sayisi', 0)} istek, {values.get('token', 0)} token[/]")

    def list_threads(self) -> None:
        seen = {}
        for c in self.checkpointer.list(None):
            seen.setdefault(c.config["configurable"]["thread_id"], None)
        for tid in seen:
            s = self.state(tid)
            status = "onay bekliyor" if s.interrupts else (f"yarıda: {', '.join(s.next)}" if s.next else s.values.get("sonuc", "?"))
            self.out.print(f"{tid}  [cyan]{escape(status)}[/]  {escape(s.values.get('istek', '')[:70])}", highlight=False)

    def history(self, tid: str) -> list:
        return list(reversed(list(self.graph.get_state_history(thread(tid)))))

    def show_history(self, tid: str) -> None:
        for i, h in enumerate(self.history(tid)):
            v = h.values
            self.out.print(f"{i:>3}  sırada: {', '.join(h.next) or '(bitti)':<28} not={len(v.get('notlar', []))} taslak={v.get('taslak_no', 0)} "
                           f"kusur={len(v.get('kusurlar', []))} istek={v.get('istek_sayisi', 0)}", highlight=False)

    def fork(self, tid: str, step: int, note: str) -> int:
        history = self.history(tid)
        if not 0 <= step < len(history) or not history[step].next or history[step].next == ("__start__",):
            self.err.print("[red]Bu adımdan çatallanamaz.[/] Önce: orkestra gecmis " + tid)
            return 2
        config = self.graph.update_state(history[step].config, {"insan_notlari": [note] if note else []})
        return self.drive(None, tid, thread(tid) | {"configurable": config["configurable"]})


def main(argv=None) -> int:
    load_dotenv(ROOT / ".env")
    args = parse_args(argv)
    out, err = Console(), Console(stderr=True)
    key = os.getenv("GEMINI_API_KEY")
    if not key and args.cmd in ("baslat", "devam", "karar", "catal"):
        err.print(f"[red]GEMINI_API_KEY yok.[/] {ROOT / '.env'} dosyasına yaz (aşama 1 ve 2'deki anahtar olur).")
        return 2
    llm = GeminiLLM(genai.Client(api_key=key), args.model, judge_model=args.hakem_model,
                    on_wait=lambda s: err.print(f"[yellow]Kota beklemesi: {s} sn[/]")) if key else None
    tid = getattr(args, "id", None) or f"{date.today():%m%d}-{secrets.token_hex(2)}"
    app = App(args, llm, out, err, DB.parent / f"{tid}.trace.jsonl" if llm and args.cmd not in ("liste", "cizim", "gecmis") else None)
    if args.cmd == "liste":
        app.list_threads()
    elif args.cmd == "cizim":
        print(app.graph.get_graph().draw_mermaid())
    elif args.cmd == "baslat":
        err.print(f"akış: [bold]{tid}[/]", highlight=False)
        return app.drive({"istek": args.istek}, tid)
    elif not app.state(tid).values:
        err.print(f"'{tid}' diye bir akış yok. Bak: orkestra liste")
        return 2
    elif args.cmd == "gecmis":
        app.show_history(tid)
    elif args.cmd == "catal":
        return app.fork(tid, args.adim, args.not_)
    else:
        snap = app.state(tid)
        if not snap.next:
            app.finish(snap.values)
        elif snap.interrupts:   # insan bekleniyor: önce göster, sonra karar
            answer = app.ask(snap.interrupts[0].value, snap.values)
            return app.drive(Command(resume=answer), tid) if answer else 0
        elif args.cmd == "devam":
            return app.drive(None, tid)
        else:
            err.print(f"Akış yarıda ({', '.join(snap.next)}). Önce: orkestra devam {tid}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
