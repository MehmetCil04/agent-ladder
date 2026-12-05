import threading
from pathlib import Path

import pytest

from orkestra.graph import build_graph, open_checkpointer, run, thread
from orkestra.llm import LLMError, Usage
from orkestra.nodes import Deps
from orkestra.sources import Page, SourceError
from orkestra.state import Critique, Draft, Plan, Route

TEXTS = {"ansiklopedi": "Köprü 1998 yılında açıldı ve toplam 1.200 metre uzunluğundadır.",
         "akademik": "Yapılan ölçümlerde köprünün günlük trafiği 45000 araç olarak bulunmuştur."}


class FakeSource:
    def __init__(self, name):
        self.page = Page(f"{name}-1", f"{name} sayfası", f"sabit://{name}", TEXTS[name])

    def search(self, query):
        return [self.page]

    def read(self, page_id):
        if page_id != self.page.id:
            raise SourceError("yok")
        return self.page


def call(name, **args):
    return {"role": "model", "parts": [{"function_call": {"id": "1", "name": name, "args": args}}]}


def note(name, quote=None):
    return {"bilgi": "bulgu", "alinti": quote or TEXTS[name], "kaynak_id": f"{name}-1"}


def draft(extra="", notes=("N1", "N2"), title="Köprü hakkında"):
    text = "Köprü uzun yıllardır hizmet veriyor ve kaynaklar bunu açıkça anlatıyor diye yazıyoruz. " * 8
    return Draft.model_validate({"baslik": title, "paragraflar": [{"metin": text + extra, "notlar": list(notes)}]})


def critique(dayanak="tam", istek=5, anlatim=5, sorunlar=(), parcalar=("yanitlandi",)):
    return Critique.model_validate({"istek_parcalari": [{"parca": "köprü", "durum": d} for d in parcalar], "paragraflar": [{"no": 1, "gerekce": "çünkü", "dayanak": dayanak}],
                                    "istegi_karsilama": istek, "anlatim": anlatim, "sorunlar": list(sorunlar)})


def plan(*workers, ok=False, soru="Köprü?"):
    return Plan.model_validate({"gerekce": "g", "yeterli": ok, "gorevler": [{"isci": w, "soru": soru} for w in workers]})


ROUTE = Route(gerekce="g", rota="arastirma")


class FakeLLM:
    """Rol başına senaryo; son eleman tekrarlanır. İstisna verilirse fırlatılır."""

    def __init__(self, **script):
        base = {"yonlendirici": [ROUTE], "yonetici": [plan("ansiklopedi", "akademik"), plan(ok=True)],
                "yazar": [draft()], "elestirmen": [critique()], "dogrudan": ["merhaba"]}
        self.script = {k: list(v) for k, v in {**base, **script}.items()}
        self.calls, self.payloads, self.lock, self.worker_error, self.worker_quote = [], [], threading.Lock(), None, None

    def count(self, role):
        return self.calls.count(role)

    def _next(self, role, payload):
        with self.lock:
            self.calls.append(role)
            self.payloads.append((role, payload))
            items = self.script[role]
            item = items.pop(0) if len(items) > 1 else items[0]
        if isinstance(item, Exception):
            raise item
        return item, Usage(1, 10)

    def structured(self, role, system, payload, schema):
        return self._next(role, payload)

    def text(self, role, system, payload):
        return self._next(role, payload)

    def step(self, role, system, contents, tools, only):
        name = "akademik" if "'akademik'" in system else "ansiklopedi"
        with self.lock:
            self.calls.append(f"isci:{name}")
            if self.worker_error == name:
                raise LLMError("işçi çöktü")
        turn = sum(c["role"] == "model" for c in contents)
        if only == ["teslim"] or turn >= 2:
            return call("teslim", ozet="bulundu", notlar=[note(name, self.worker_quote)]), Usage(1, 10)
        return (call("ara", sorgu="x") if turn == 0 else call("oku", kaynak_id=f"{name}-1")), Usage(1, 10)


class World:
    """Her open() yeni bir 'süreç': ortak olan yalnız disk."""

    def __init__(self, tmp: Path):
        self.tmp, self.events, self.cfg = tmp, [], thread("t1")

    def open(self, llm, **kw):
        deps = Deps(llm, {n: FakeSource(n) for n in TEXTS}, self.tmp / "yayin", on_event=lambda k, d: self.events.append((k, d)), **kw)
        return build_graph(deps, open_checkpointer(self.tmp / "kayit.db"))

    def start(self, llm, **kw):
        g = self.open(llm, **kw)
        return g, run(g, {"istek": "Köprüyü anlat"}, self.cfg)

    def shown(self, g):
        return g.get_state(self.cfg).interrupts[0].value

    @property
    def files(self):
        folder = self.tmp / "yayin"
        return sorted(folder.iterdir()) if folder.exists() else []


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)
