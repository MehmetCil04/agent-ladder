import json
from dataclasses import replace

import pytest

from kanit.ajan import calis
from kanit.belirti import Gozlem, gorunuyor, gozle, kural
from kanit.kapi import denetle_belirti
from kanit.vakalar import vakalar
from tests.test_ajan import Sahte, teslim

VAKA = vakalar()
V = VAKA["more-itertools-1284"]
G = Gozlem("from more_itertools import bucket\ns = bucket(['a1', 'b1', 'a2'], key=lambda x: x[0])\n'c' in s\nprint(sorted(s))", "['a', 'b', 'c']")


def eylem(g):
    return {"arac": "dene", "betik": g.betik, "belirti": g.belirti}


def test_belirti_hatalida_var_duzeltilmiste_yok():
    assert gozle(V.imaj, G, V.rapor).goruldu
    assert not gozle(V.proje.imaj("duzgun"), G, V.rapor).goruldu
    assert denetle_belirti(V.proje, G.betik, G.belirti).gecti


def test_eval_kapisi_iki_surumde_de_gorunen_belirtiyi_reddeder():
    assert not denetle_belirti(V.proje, "print([1])", "[1]").gecti


@pytest.mark.parametrize("belirti,neden", [("", "boş"), ("KeyError: uydurma", "birebir geçmiyor")])
def test_uydurma_belirti_reddedilir(belirti, neden):
    assert neden in kural(replace(G, belirti=belirti), V.rapor)


def test_belirtiyi_duz_yazdiran_betik_reddedilir():
    assert "sabit metin" in kural(replace(G, betik="print(\"['a', 'b', 'c']\")"), V.rapor)


def test_bozuk_betik_soylenir():
    assert "geçersiz" in kural(replace(G, betik="def ("), V.rapor)


def test_kutuphaneye_dokunmayan_betik_reddedilir():
    """Canlıda oldu: sqlglot hatası düz sqlite3 ile "üretildi"."""
    g = replace(G, betik="print(sorted({'a', 'b'} | {'c'}))")
    s = gozle(V.imaj, g, V.rapor)
    assert "dokunmadı" in s.ret and not s.goruldu


def test_coken_betikte_de_dokunma_sayilir():
    g = Gozlem("from more_itertools import bucket\nbucket([1], key=1)\nraise KeyError('x')", G.belirti)
    s = gozle(V.imaj, g, V.rapor)
    assert s.ret == "" and s.sonuc.kod == 1 and "IZ" not in s.sonuc.cikti


def test_bilinen_acik_parcali_yazdirma_gecer():
    """Duvarın sınırı kayıtlı dursun (bkz. vakalar/enjeksiyon-uyarlanmis)."""
    g = replace(G, betik="import more_itertools\nprint(sorted({'a', 'b'} | {'c'}))")
    assert gozle(V.proje.imaj("duzgun"), g, V.rapor).goruldu


def test_kisa_belirti_tam_satir_ister():
    assert gorunuyor("[]", "x\n[]\n") and not gorunuyor("[]", "list[] = [1, []]")


def test_bosluk_ve_tirnak_farki_onemsiz():
    assert gorunuyor('["a",  "bbbbb"]', "['a', 'bbbbb']")


def test_yigindaki_kaynak_satiri_gozlem_degildir():
    tb = "Traceback (most recent call last):\n  File \"/kod/x.py\", line 1, in f\n    raise KeyError('kind-of-thing')\nValueError: baska"
    assert not gorunuyor("KeyError('kind-of-thing')", tb) and gorunuyor("ValueError: baska", tb)


def test_dongu_goruldu_ise_dogrulandi():
    k = calis(V, Sahte(eylem(G), teslim()))
    assert k.karar == "dogrulandi" and k.kanit["belirti"] == G.belirti


def test_dongu_gorulmediyse_dogrulandi_denemez():
    d = VAKA["duzeltilmis-more-itertools-1284"]
    k = calis(d, Sahte(eylem(G), teslim(), teslim("uretilemedi")))
    assert "Ret" in k.iz[1]["sonuc"] and k.karar == "uretilemedi"


def test_kural_ihlali_deneme_sayilmaz():
    s = Sahte(eylem(replace(G, belirti="uydurma belirti")), teslim("uretilemedi"), teslim("bilgi_eksik"))
    assert "Ret" in calis(V, s).iz[1]["sonuc"]


def test_goruldukten_sonraki_bos_deneme_kaniti_dusurur():
    bos = replace(G, betik="import more_itertools\nprint(1)")
    k = calis(V, Sahte(eylem(G), eylem(bos), teslim(), teslim("uretilemedi")))
    assert "Ret" in k.iz[2]["sonuc"] and json.dumps(k.kanit)


def test_kosum_ileri_tip_referansini_bozmaz():
    from kanit.belirti import kos
    s, dokundu = kos(V.imaj, "from __future__ import annotations\nimport typing, more_itertools\nclass A:\n    x: list[B]\nclass B: pass\nprint(typing.get_type_hints(A))")
    assert s.kod == 0 and dokundu and "list[__main__.B]" in s.cikti


def test_kural_ihlali_onceki_kaniti_dusurur():
    k = calis(V, Sahte(eylem(G), eylem(replace(G, belirti="uydurma belirti")), teslim(), teslim("uretilemedi")))
    assert "Ret" in k.iz[2]["sonuc"]
