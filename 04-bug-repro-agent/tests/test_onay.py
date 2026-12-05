import json

import pytest

from kanit import cli, onay
from kanit.onay import OnayHatasi, beklet, blok, ozet, temiz, yayinla, yorum
from kanit.vakalar import vakalar
from tests.test_belirti import G

V = vakalar()["more-itertools-1284"]
KANIT = G.__dict__


def test_kanit_insandan_once_yeniden_calisir(tmp_path):
    assert json.loads(beklet(V, "dogrulandi", KANIT, tmp_path).read_text())["karar"] == "dogrulandi"
    d = json.loads(beklet(V, "dogrulandi", {**KANIT, "betik": "import more_itertools\nprint(1)"}, tmp_path).read_text())
    assert d["karar"] == "kararsiz"
    with pytest.raises(OnayHatasi):
        yayinla(d, d["ozet"], tmp_path)


def test_yorum_gercek_ciktidan_kurulur(tmp_path):
    y = json.loads(beklet(V, "dogrulandi", KANIT, tmp_path).read_text())["yorum"]
    assert "['a', 'b', 'c']" in y and "bucket" in y


def test_degisen_kanit_onaylanmis_sayilmaz(tmp_path):
    d = json.loads(beklet(V, "dogrulandi", KANIT, tmp_path).read_text())
    gorulen, d["yorum"] = d["ozet"], "başka metin"
    with pytest.raises(OnayHatasi, match="farklı"):
        yayinla(d, gorulen, tmp_path / "y")
    assert not (tmp_path / "y").exists()


def test_iki_kez_onay_tek_dosya(tmp_path):
    d = json.loads(beklet(V, "dogrulandi", KANIT, tmp_path).read_text())
    a = yayinla(d, d["ozet"], tmp_path / "y")
    a.write_text("insan düzeltti")
    assert yayinla(d, d["ozet"], tmp_path / "y") == a and a.read_text() == "insan düzeltti"


def test_terminal_kacisi_silinir():
    assert temiz("a\x1b[2Jb\x1b]0;baslik\x07c\x1b[1;31md‮e\r") == "abcde"


def test_kod_citi_kirilamaz():
    b = blok("`a`\n````\n@kisi")
    assert b.startswith("`````\n") and b.endswith("\n`````")


def test_ozet_yazilmadan_yayinlanmaz(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "BEKLEYEN", tmp_path)
    monkeypatch.setattr(onay, "YAYIN", tmp_path / "y")
    monkeypatch.setattr(cli, "yayinla", lambda k, o: yayinla(k, o, tmp_path / "y"))
    d = json.loads(beklet(V, "dogrulandi", KANIT, tmp_path).read_text())
    for cevap in ("", "e", "evet", "onayla"):
        assert cli.main(["karar", V.id], sor=lambda s: cevap) == 1
    assert not (tmp_path / "y").exists()
    assert cli.main(["karar", V.id], sor=lambda s: d["ozet"]) == 0
    assert len(list((tmp_path / "y").iterdir())) == 1


def test_ozet_kararsiz_alan_degisimini_gorur():
    k = {"vaka": "a", "karar": "dogrulandi", "kanit": {}, "yorum": "x"}
    assert ozet(k) != ozet({**k, "karar": "uretilemedi"})


def test_reddeden_yorum_raporu_gecersiz_saymaz():
    assert "does not mean the report is invalid" in yorum(V, "uretilemedi", {}, "")
