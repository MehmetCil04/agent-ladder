"""DERS 8 - Bağlantı: bütün akış bu dosyada. Önce bunu oku, sonra düğümlere in.

Kalın hatlar sabit (workflow), yalnız iki yerde özerklik var:
    yonetici : hangi işçiye ne sorulacağına model karar verir (sınırlı özerklik)
    isci     : neyi arayıp okuyacağına model karar verir    (tam ajan, worker.py)
"""

import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from .nodes import MAX_DRAFTS, MIN_NOTES, Deps, Nodes
from .state import State


def after_route(state: State) -> str:
    return {"arastirma": "yonetici", "dogrudan": "dogrudan"}.get(state["rota"], "kapsam_disi")


def after_plan(state: State):
    if state["gorevler"]:
        return [Send("isci", t) for t in state["gorevler"]]  # görev sayısı ancak çalışırken belli: paralel işçiler
    return "yazar" if len(state.get("notlar", [])) >= MIN_NOTES else "vazgec"


def _after_audit(state: State, clean: str) -> str:
    if not state["kusurlar"]:
        return clean
    return "yazar" if state["deneme"] < MAX_DRAFTS else "onay"  # hak bitti: kusuruyla insana


def build_graph(deps: Deps, checkpointer):
    n, g = Nodes(deps), StateGraph(State)
    for name in ("yonlendir", "dogrudan", "kapsam_disi", "yonetici", "isci", "vazgec", "yazar", "kod_kapisi", "elestirmen",
                 "onay", "yayinla", "reddedildi"):
        g.add_node(name, getattr(n, name))
    after_code = "elestirmen" if deps.use_critic else "onay"

    g.add_edge(START, "yonlendir")
    g.add_conditional_edges("yonlendir", after_route, ["yonetici", "dogrudan", "kapsam_disi"])
    g.add_conditional_edges("yonetici", after_plan, ["isci", "yazar", "vazgec"])
    g.add_edge("isci", "yonetici")                     # bütün işçiler bitince TEK kez
    g.add_edge("yazar", "kod_kapisi")
    g.add_conditional_edges("kod_kapisi", lambda s: _after_audit(s, after_code), list({"yazar", "onay", after_code}))
    g.add_conditional_edges("elestirmen", lambda s: _after_audit(s, "onay"), ["yazar", "onay"])
    g.add_conditional_edges("onay", lambda s: {"onayla": "yayinla", "duzelt": "yazar", "arastir": "yonetici"}.get(s["karar"], "reddedildi"),
                            ["yayinla", "yazar", "yonetici", "reddedildi"])
    for last in ("dogrudan", "kapsam_disi", "vazgec", "yayinla", "reddedildi"):
        g.add_edge(last, END)
    return g.compile(checkpointer=checkpointer)


def open_checkpointer(path: Path) -> SqliteSaver:
    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(path, check_same_thread=False))


def thread(thread_id: str) -> dict:
    # recursion_limit son duvar: döngü sınırları bozulursa graf yine de durur.
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 60, "max_concurrency": 3}


def run(graph, value, config):
    """durability=sync: sonraki adım başlamadan kayıt diske iner; elektrik kesilse en çok bir adım kaybolur."""
    return graph.invoke(value, config, durability="sync")
