"""Ağ yok, kota yok: yeniden deneme, yedek model, günlük sınır, izleme."""

import json
from types import SimpleNamespace as N

import pytest
from google.genai import errors

from kanit.butce import GunlukDoldu, gunluk_say
from kanit.iz import baslat
from kanit.llm import EylemBelirti as Eylem
from kanit.llm import Gemini, Kullanim, LLMHatasi, Yedekli


def hata(kod, ayrinti=""):
    return errors.APIError(kod, {"error": {"code": kod, "message": ayrinti or "x", "status": "S", "details": [{"quotaId": ayrinti}]}})


class Istemci:
    def __init__(self, *olaylar):
        self.olaylar, self.models = list(olaylar), self

    def generate_content(self, **k):
        o = self.olaylar.pop(0)
        if isinstance(o, Exception):
            raise o
        return N(text=o, usage_metadata=N(prompt_token_count=7, total_token_count=10))


def gemini(*olaylar):
    uyku, say = [], []
    g = Gemini(istemci=Istemci(*olaylar), uyu=uyku.append, say=lambda: say.append(1))
    return g, uyku, say


MESAJ = [{"role": "user", "content": "x"}]


def test_gecici_hatada_bekleyip_dener_ve_her_istek_sayilir():
    g, uyku, say = gemini(hata(503), hata(429, "PerMinute"), "{}")
    metin, k = g.adim("s", MESAJ, Eylem)
    assert (metin, k.istek, k.girdi, k.cikti) == ("{}", 3, 7, 3) and uyku == [5, 15] and len(say) == 3


def test_kalici_hata_tekrarlanmaz():
    g, uyku, say = gemini(hata(400))
    with pytest.raises(LLMHatasi):
        g.adim("s", MESAJ, Eylem)
    assert uyku == [] and len(say) == 1


def test_gunluk_kotada_beklenmez():
    g, uyku, _ = gemini(hata(429, "GenerateRequestsPerDayPerProject"))
    with pytest.raises(GunlukDoldu):
        g.adim("s", MESAJ, Eylem)
    assert uyku == []


def test_deneme_hakki_biter():
    g, uyku, _ = gemini(*[hata(503)] * 4)
    with pytest.raises(LLMHatasi):
        g.adim("s", MESAJ, Eylem)
    assert uyku == [5, 15, 40]


class Model:
    def __init__(self, ad, hata=None):
        self.ad, self.hata = ad, hata

    def adim(self, *a):
        if self.hata:
            raise self.hata
        return self.ad, Kullanim(1)


def test_yedek_devreye_girer_ve_adi_gorunur():
    y = Yedekli(Model("a", LLMHatasi("düştü")), Model("b"))
    assert y.adim("s", MESAJ, Eylem)[0] == "b" and y.son_ad == "b"


def test_hepsi_duserse_ilk_hata_gorunur():
    with pytest.raises(GunlukDoldu):
        Yedekli(Model("a", GunlukDoldu("k")), Model("b", LLMHatasi("z"))).adim("s", MESAJ, Eylem)


def test_gunluk_sinir(tmp_path):
    f = tmp_path / "g.json"
    assert [gunluk_say(f, 2), gunluk_say(f, 2)] == [1, 2]
    with pytest.raises(GunlukDoldu):
        gunluk_say(f, 2)


def test_gun_donunce_sayac_sifirlanir(tmp_path):
    f = tmp_path / "g.json"
    f.write_text('{"2020-01-01": 999}')
    assert gunluk_say(f, 2) == 1


def test_iz_agaci_dosyaya_yazilir(tmp_path):
    f = tmp_path / "iz.jsonl"
    sp = baslat(f)
    t = sp.get_tracer("t")
    with t.start_as_current_span("kosu"):
        with t.start_as_current_span("llm", attributes={"gen_ai.usage.input_tokens": 5}):
            pass
    s = {x["ad"]: x for x in map(json.loads, f.read_text().splitlines())}
    assert s["llm"]["ust"] == s["kosu"]["id"] and s["llm"]["iz"] == s["kosu"]["iz"] and s["kosu"]["ust"] is None
