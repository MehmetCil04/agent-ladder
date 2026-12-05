from pathlib import Path

from google.genai import types

from orkestra import ham_graf
from orkestra.checks import check_draft, numbers, quote_problem
from orkestra.publish import digest, publish, render
from orkestra.sources import MAX_TEXT, Arxiv, Folder, Page, SourceError, Wikipedia
from orkestra.state import Note, merge_notes
from orkestra.worker import MAX_STEPS, build_worker, run_worker

import pytest

from .conftest import TEXTS, FakeLLM, FakeSource, Usage, call, draft, note

NOTES = [{"id": "N1", "bilgi": "b", "alinti": "Köprü 1.200 metre ve 1998'de açıldı.", "kaynak": "u1", "baslik": "A"},
         {"id": "N2", "bilgi": "b", "alinti": "Trafik %3,5 arttı.", "kaynak": "u2", "baslik": "B (2024-05-01)"}]


def problems(extra="", notes=("N1", "N2"), title="Köprü"):
    return check_draft(draft(extra, notes, title).model_dump(), NOTES)


def test_temiz_taslak():
    assert problems("1998'de açılan köprü 1200 metredir, trafik %3.5 arttı (2024).") == []


@pytest.mark.parametrize("kw,beklenen", [
    ({"extra": "Uzunluk 1300."}, "1300"), ({"notes": ["N9"]}, "N9"), ({"notes": []}, "dayanmıyor"), ({"notes": ["N1"]}, "tek kaynağa"),
    ({"extra": "Bu ÇIĞIR AÇAN yapı."}, "Abartılı"), ({"title": "Köprünün 77 yılı"}, "Başlıktaki"), ({"extra": "bkz. https://x.y"}, "bağlantı"),
    ({"extra": "kelime " * 400}, "kelime"), ({"extra": "Trafik %3,5 arttı.", "notes": ["N1", "N1"]}, "3,5")])
def test_kod_kapisi(kw, beklenen):
    assert any(beklenen in p for p in problems(**kw))


def test_kisa_ama_dogru_taslak_gecer():
    """Canlıda 22 kelimelik doğru cevap alt sınıra takıldı; yazar doldurdu, eleştirmen doldurmayı reddetti."""
    d = draft().model_dump()
    d["paragraflar"][0] |= {"metin": "Köprü 1998'de açıldı. Uzunluğu 1.200 metredir; trafik ise %3,5 arttı diye kaynak söylüyor.", "notlar": ["N1", "N2"]}
    assert check_draft(d, NOTES) == []


def test_kisa_taslak_reddedilir():
    d = draft().model_dump()
    d["paragraflar"][0]["metin"] = "Çok kısa."
    assert any("kelime" in p for p in check_draft(d, NOTES))


def test_sayi_okumalari():
    assert numbers("1.200") & numbers("1200") and numbers("3,50") & numbers("3.5") and not numbers("120") & numbers("12")


def test_alinti():
    assert quote_problem("KÖPRÜ  1998 yılında açıldı ve", TEXTS["ansiklopedi"]) is None
    assert quote_problem("Köprü 1999 yılında açıldı ve toplam", TEXTS["ansiklopedi"]) and quote_problem("Köprü", TEXTS["ansiklopedi"])


def test_reducer_saf_ve_tekrarsiz():
    a = merge_notes([], [{"kaynak": "u", "alinti": "x"}])
    b = merge_notes(a, [{"kaynak": "u", "alinti": "x"}, {"kaynak": "u", "alinti": "y"}])
    assert [n["id"] for n in b] == ["N1", "N2"] and len(a) == 1


class Script:
    def __init__(self, *steps):
        self.steps, self.only = list(steps), []

    def step(self, role, system, contents, tools, only):
        self.only.append(only)
        return (self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]), Usage(1, 1)


def worker(*steps):
    llm, events = Script(*steps), []
    g = build_worker(llm, FakeSource("ansiklopedi"), "ansiklopedi", lambda k, d: events.append(d))
    return run_worker(g, "soru"), llm, events


READ = call("oku", kaynak_id="ansiklopedi-1")


def deliver(*notes):
    return call("teslim", ozet="o", notlar=list(notes))


def test_isci_okumadan_alinti_yapamaz():
    (r, _), _, ev = worker(call("ara", sorgu="x"), deliver(note("ansiklopedi")), READ, deliver(note("ansiklopedi")))
    assert len(r["notlar"]) == 1 and "önce oku" in ev[1]["cikti"]["nedenler"][0]


def test_isci_ikinci_rette_bozuk_notu_dusurur():
    (r, _), _, _ = worker(READ, deliver(note("ansiklopedi"), note("ansiklopedi", "Uydurulmuş uzun bir cümle burada duruyor.")))
    assert len(r["notlar"]) == 1 and r["dusen"] == 1


def test_isci_sonsuza_dek_aramaz():
    (r, u), llm, _ = worker(call("ara", sorgu="x"))
    assert u.requests <= MAX_STEPS + 1
    assert llm.only[MAX_STEPS - 1] == ["teslim"] and r["notlar"] == []


def test_isci_okumadan_bulunamadi_diyemez():
    (r, _), _, ev = worker(call("ara", sorgu="x"), deliver(), READ, deliver(note("ansiklopedi")))
    assert "okunmadı" in ev[1]["cikti"]["nedenler"][0] and r["okunan"] == 1 and len(r["notlar"]) == 1


def test_isci_sonuc_yoksa_bos_teslim_edebilir():
    class Empty(FakeSource):
        def search(self, query):
            return []
    llm = Script(call("ara", sorgu="x"), deliver())
    r, u = run_worker(build_worker(llm, Empty("ansiklopedi"), "a", lambda k, d: None), "s")
    assert r["ozet"] == "o" and r["okunan"] == 0 and u.requests == 2


def test_isci_hep_ararsa_son_adimdan_once_okumaya_zorlanir():
    (_, _), llm, _ = worker(*[call("ara", sorgu="x")] * (MAX_STEPS - 2), READ, deliver(note("ansiklopedi")))
    assert llm.only[MAX_STEPS - 2:] == [["oku"], ["teslim"]]
    (_, _), llm, _ = worker(call("ara", sorgu="x"), READ, *[call("ara", sorgu="x")] * (MAX_STEPS - 3), deliver())
    assert llm.only[MAX_STEPS - 2] is None  # okuyan işçi zorlanmaz


def test_arxiv_sorgusunda_dolgu_kelime_olmaz(monkeypatch):
    seen = []
    monkeypatch.setattr(Arxiv, "_query", lambda self, params: seen.append(params["search_query"]) or [])
    Arxiv().search("Self-Refine: Iterative Refinement with Self-Feedback")
    assert seen == ["all:Self-Refine AND all:Iterative AND all:Refinement AND all:Self-Feedback"]
    with pytest.raises(SourceError):
        Arxiv().search("what is the")


def test_kaynak_hatasi_kodu_gosterir(monkeypatch):
    import httpx
    monkeypatch.setattr("httpx.get", lambda url, **kw: httpx.Response(429, request=httpx.Request("GET", url)))
    with pytest.raises(SourceError, match="HTTP 429"):
        Wikipedia().search("x")


def test_isci_arac_cagirmazsa_uyarilir():
    (r, _), _, _ = worker({"role": "model", "parts": [{"text": "bence"}]}, {"role": "model", "parts": []}, READ, deliver(note("ansiklopedi")))
    assert len(r["notlar"]) == 1


def test_isci_teslimi_tek_basina_yapar_ve_kaynak_hatasi_mesajdir():
    both = {"role": "model", "parts": READ["parts"] + deliver(note("ansiklopedi"))["parts"]}
    (r, _), _, ev = worker(call("oku", kaynak_id="yok"), both, deliver(note("ansiklopedi")))
    assert "error" in ev[0]["cikti"] and "tek başına" in ev[2]["cikti"]["error"] and len(r["notlar"]) == 1


def test_imza_duz_veriden_geri_gelir():
    c = types.Content(role="model", parts=[types.Part(text="x", thought_signature=b"\x00\xff\xfe imza")])
    assert types.Content.model_validate(c.model_dump(mode="json", exclude_none=True)) == c


def test_yayin_idempotent_ve_yol_guvenli(tmp_path):
    state = {"taslak": draft(title="../../etc/passwd\n# x").model_dump(), "notlar": NOTES}
    text = render(state)
    a = publish(text, digest(text), state["taslak"]["baslik"], tmp_path)
    stamp = a.stat().st_ino  # mtime yetmez: iki yazma aynı tike denk gelebilir
    b = publish(text, digest(text), state["taslak"]["baslik"], tmp_path)
    assert a == b and a.parent == tmp_path and b.stat().st_ino == stamp and len(list(tmp_path.iterdir())) == 1
    assert text.count("\n# ") == 0


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Koruma kalkarsa test internete çıkıp BAŞKA nedenle geçmesin."""
    def blocked(*a, **kw):
        raise AssertionError("test ağa çıktı")
    monkeypatch.setattr("httpx.get", blocked)


@pytest.mark.parametrize("bad", ["fr:Başlık", "evil.com/x", "en:", ""])
def test_vikipedi_adresi_modelden_gelmez(bad):
    with pytest.raises(SourceError):
        Wikipedia().read(bad)


@pytest.mark.parametrize("bad", ["1&x=http://evil", "", "../../x y"])
def test_arxiv_kimligi(bad):
    with pytest.raises(SourceError):
        Arxiv().read(bad)


def test_klasor(tmp_path):
    (tmp_path / "a.md").write_text("# Köprü\nİADE süresi")
    f = Folder(tmp_path)
    assert f.search("iade")[0].id == "a" and f.search("zzz") == []
    with pytest.raises(SourceError):
        f.read("../a")


def test_ham_graf_dersi(tmp_path, capsys):
    ham_graf.sayac.update(yaz=0, yan_etki=0)
    ham_graf.main()
    assert ham_graf.sayac == {"yaz": 1, "yan_etki": 2}


def test_isci_yalniz_gordugu_metinden_alinti_yapar():
    class Long(FakeSource):
        def __init__(self):
            super().__init__("ansiklopedi")
            self.page = Page("ansiklopedi-1", "b", "u", "x " * MAX_TEXT + TEXTS["ansiklopedi"])
    g = build_worker(Script(READ, deliver(note("ansiklopedi"))), Long(), "a", lambda k, d: None)
    assert run_worker(g, "s")[0]["notlar"] == []


def test_kayittan_python_nesnesi_dogmaz():
    """Kayıt dosyasını değiştirebilen biri kod çalıştıramasın: yalnız düz veri geri gelir."""
    from orkestra.graph import open_checkpointer
    serde = open_checkpointer(Path(":memory:")).serde
    back = serde.loads_typed(serde.dumps_typed({"x": note_model()}))
    assert not isinstance(back["x"], Note)


def note_model():
    return Note(bilgi="b", alinti="a", kaynak_id="k")
