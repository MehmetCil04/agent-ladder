from bilgi.chunks import MAX_CHARS, fold, load_chunks
from bilgi.search import Index, fts_query

from .conftest import HashEmbedder


def test_turkce_katlama():
    assert fold("İADE Süresi ŞIRNAK ığüşöç") == "iade suresi sirnak igusoc"


def test_parca_basligi_ve_durumu_tasir(chunks):
    c = next(c for c in chunks if c.id == "iade-politikasi-2025#iade-suresi")
    assert c.title == "İade Politikası (2025) > İade süresi" and c.status == "yürürlükten kalktı"


def test_uzun_ve_ayni_baslikli_bolumler(tmp_path):
    (tmp_path / "a.md").write_text("önsöz\n\n## X\n" + "Cümle burada. " * 300 + "\n\n## X\nson", encoding="utf-8")
    cs = load_chunks(tmp_path)
    assert len({c.id for c in cs}) == len(cs) and all(len(c.text) <= MAX_CHARS for c in cs)
    assert cs[0].text == "önsöz" and cs[-1].text == "son"


def test_fts_sozdizimi_kacisi(chunks):
    index = Index(chunks, None)
    for q in ['"', "a AND (", "NEAR/2 *", "-- ; DROP", "ve ile", "col:x"]:
        index.search(q, mode="keyword")
    assert fts_query("ve ile") == ""


def test_guncel_politika_eskinin_onunde(chunks):
    ids = [h.chunk.id for h in Index(chunks, HashEmbedder()).search("iade süresi", 8)]
    assert ids.index("iade-politikasi#iade-suresi") < ids.index("iade-politikasi-2025#iade-suresi")


def test_bos_klasor(tmp_path):
    assert Index(load_chunks(tmp_path), HashEmbedder()).search("x") == []
