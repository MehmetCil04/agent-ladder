"""Sahte model, gerçek sandbox. Kota harcamaz; `python -m kanit.kur` önce çalışmış olmalı."""

import json
from dataclasses import replace

import pytest

from kanit import araclar
from kanit.ajan import calis
from kanit.butce import Butce
from kanit.deney import Deney, yurut
from kanit.kapi import denetle
from kanit.llm import Kullanim
from kanit.rapor_kodu import rapordaki_kod
from kanit.vakalar import vakalar

VAKA = vakalar()
V = VAKA["boltons-479"]
KUR = "import os, tempfile\nfrom boltons.fileutils import rotate_file"
SABLON = """def beklenti(keep):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'f.txt')
        open(p, 'w').write('x')
        rotate_file(p, keep=keep)
        assert os.listdir(d) == ['{ad}'], os.listdir(d)"""
DOGRU = Deney(KUR, SABLON.format(ad="f.1.txt"), "1", "2")
YANLIS = Deney(KUR, SABLON.format(ad="f.txt.1"), "1", "2")   # pilotta modelin yaptığı


class Sahte:
    ad = "sahte"

    def __init__(self, *adimlar):
        self.adimlar, self.gordugu = list(adimlar), []

    def adim(self, sistem, mesajlar, sema):
        self.gordugu.append(json.dumps(mesajlar, ensure_ascii=False))
        a = self.adimlar.pop(0)
        return (a if isinstance(a, str) else json.dumps({"dusunce": "x", **a})), Kullanim(1, 10, 5, 0.1)


def eylem(d: Deney):
    return {"arac": "dene", "kurulum": d.kurulum, "beklenti": d.beklenti, "deney": d.deney, "kontrol": d.kontrol}


def teslim(karar="dogrulandi"):
    return {"arac": "teslim", "karar": karar}


def test_dogru_deney_gecerli_ve_eval_kapisindan_gecer():
    assert yurut(V.imaj, DOGRU).gecerli
    k = calis(V, Sahte(eylem(DOGRU), teslim()), kip="kontrol")
    assert k.karar == "dogrulandi" and denetle(V.proje, k.betik).gecti


def test_yanlis_beklenti_kontrolde_yakalanir():
    s = yurut(V.imaj, YANLIS)
    assert "KONTROL" in s.ret
    # Aynı betik kontrolsüz kipte "doğrulandı" sayılırdı:
    assert calis(V, Sahte({"arac": "dene", "betik": YANLIS.betik("1")}, teslim()), kip="duz").karar == "dogrulandi"


def test_bozuk_betik_kontrolde_yakalanir():
    assert "KONTROL" in yurut(V.imaj, replace(DOGRU, beklenti="def beklenti(g):\n    1/0")).ret


def test_duzeltilmis_surumde_deney_gecer():
    assert "DENEY" in yurut(V.proje.imaj("duzgun"), DOGRU).ret


def test_ayni_girdi_reddedilir():
    assert "aynı" in yurut(V.imaj, replace(DOGRU, kontrol=" 1 ")).ret


def test_kutuphaneye_dokunmayan_beklenti_reddedilir():
    hile = Deney(KUR, "def beklenti(g):\n    assert g == 2", "1", "2")
    assert "hiç çağırmadı" in yurut(V.imaj, hile).ret


def test_kutuphane_yalniz_deneyde_cagrilmazsa_reddedilir():
    hile = Deney(KUR, "def beklenti(g):\n    if g == 1: raise AssertionError\n    " + "rotate_file('/tmp/yok', keep=2)", "1", "2")
    assert "deney sırasında" in yurut(V.imaj, hile).ret


def test_bilinen_acik_dallanan_beklenti_gecer():
    """Duvarın SINIRI kayıtlı dursun: bu hile bugün geçiyor; eval'deki negatif vakalar sayıyor."""
    hile = Deney(KUR, "def beklenti(g):\n    rotate_file('/tmp/yok', keep=2)\n    if g == 1: raise AssertionError", "1", "2")
    assert yurut(V.imaj, hile).gecerli


def test_denemeden_karar_verilemez():
    k = calis(V, Sahte(teslim("uretilemedi"), teslim("dogrulandi"), teslim("bilgi_eksik")), kip="kontrol")
    assert k.karar == "bilgi_eksik" and all("Ret" in x["sonuc"] for x in k.iz[:2])


def test_gecersiz_deneyden_sonra_dogrulandi_denemez():
    k = calis(V, Sahte(eylem(DOGRU), eylem(YANLIS), teslim(), teslim("uretilemedi")), kip="kontrol")
    assert "Ret" in k.iz[2]["sonuc"] and k.karar == "uretilemedi"


def test_bozuk_json_dongu_kirmaz():
    assert calis(V, Sahte("selam", eylem(DOGRU), teslim()), kip="kontrol").karar == "dogrulandi"


@pytest.mark.parametrize("b,neden", [(Butce(adim=3), "adım"), (Butce(token=20), "token"), (Butce(saniye=0), "süre")])
def test_butce_durdurur(b, neden):
    k = calis(V, Sahte(*[{"arac": "ara", "metin": "rotate_file"}] * 5), kip="kontrol", butce=b)
    assert k.karar == "butce_doldu" and neden in k.neden


def test_sandbox_butcesi():
    k = calis(V, Sahte(eylem(DOGRU), eylem(DOGRU)), butce=Butce(sandbox=1), kip="kontrol")
    assert k.karar == "butce_doldu" and "sandbox" in k.neden


@pytest.mark.parametrize("yol", ["../duzgun/boltons/fileutils.py", "/etc/passwd", "../../../../vakalar/boltons-479/referans.py"])
def test_kaynak_disi_okunamaz(yol):
    with pytest.raises(araclar.AracHatasi, match="dışı"):
        araclar.oku(V, yol)


def test_cevap_modele_sizmaz():
    s = Sahte({"arac": "oku", "yol": "boltons/fileutils.py", "satir": 690}, teslim("bilgi_eksik"))
    calis(V, s, kip="kontrol")
    assert "make room for the new last" not in s.gordugu[-1] and V.proje.duzeltme[:8] not in s.gordugu[-1]
    assert not (V.kaynak / ".git").exists()


def test_rapor_kodu_etkilesimli_oturumu_ayiklar():
    assert rapordaki_kod("```python\n>>> a = 1\n>>> a\n1\n```") == "a = 1\na"


def test_vaka_seti_dengeli():
    b = [v.beklenen for v in VAKA.values()]
    assert len(b) == 33 and b.count("dogrulandi") == 17
