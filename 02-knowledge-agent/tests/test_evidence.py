import pytest
from pydantic import ValidationError

from bilgi.evidence import Answer, Ledger, _readings, check

DOC = {"sonuclar": [{"parca_id": "iade#sure", "baslik": "İade > Süre", "durum": "yürürlükte", "tarih": "2026-03-01", "benzerlik": 0.5,
                     "metin": "Müşteri, ürünü 30 gün içinde iade edebilir. Kargo 59,90 TL."}]}


def ledger(question="soru?"):
    led = Ledger(question)
    led.add("search_docs", {}, DOC)
    led.add("query_sql", {"sql": "SELECT SUM(x)/100.0 FROM t WHERE ay='2026-03'"},
            {"sutunlar": ["c"], "satirlar": [["kahve", 12345.678]], "satir_sayisi": 1, "kesildi": False})
    return led


def answer(text, kid, quote="", cevap="Cevap budur", **kw):
    return Answer(durum="cevaplandi", cevap=cevap, iddialar=[{"metin": text, "kanitlar": [{"kanit_id": kid, "alinti": quote}]}], **kw)


@pytest.mark.parametrize("token,value", [("1.234,56", 1234.56), ("1,234.56", 1234.56), ("59,90", 59.9), ("12345.678", 12345.678),
                                         ("1.234", 1234), ("1.234", 1.234), ("1.234.567", 1234567), ("-5", -5)])
def test_sayi_okuma(token, value):
    assert value in _readings(token)


def test_dogru_iddialar_gecer():
    assert check(answer("İade süresi 30 gündür", "K1", "Müşteri, ürünü 30 gün içinde iade edebilir"), ledger()) == []
    assert check(answer("Mart 2026'da kahve 12.345,68 TL", "K2"), ledger()) == []
    assert check(answer("Yaklaşık 12.346 TL", "K2", cevap="1. Kahve: 12.346 TL"), ledger()) == []


@pytest.mark.parametrize("ans,why", [
    (answer("İade süresi 90 gündür", "K1", "Müşteri, ürünü 30 gün içinde iade edebilir"), "90"),
    (answer("İade süresi 30 gündür", "K1", "Müşteri ürünü 90 gün içinde iade edebilir"), "birebir"),
    (answer("İade süresi 30 gündür", "K1"), "alıntı gerekli"),
    (answer("İade var", "K9"), "K9 yok"),
    (answer("Ciro 12.999 TL", "K2"), "12.999"),
    (answer("İade süresi uzun", "K1", "Müşteri, ürünü 30 gün", cevap="Süre 45 gün"), "45"),
    (answer("Kargo ücretli", "K1", "Müşteri, ürünü 30 gün", cevap="Ücret 59,90 TL"), "59,90"),
])
def test_yanlis_iddialar_reddedilir(ans, why):
    assert any(why in p for p in check(ans, ledger()))


def test_hesapta_uydurma_sayi():
    led = ledger()
    led.add("calculate", {}, {"ifade": "30*2", "sonuc": 60.0, "sayilar": [30.0, 2.0]})
    assert any("[2.0]" in p for p in check(answer("60 gün", "K3"), led))
    led = ledger("2 katı kaç?")
    led.add("calculate", {}, {"ifade": "30*2", "sonuc": 60.0, "sayilar": [30.0, 2.0]})
    assert check(answer("60 gün", "K3"), led) == []


def test_bulunamadi_arama_ister():
    a = Answer(durum="bulunamadi", cevap="Bulamadım", eksikler="belgelere baktım")
    assert check(a, Ledger("x")) and check(a, ledger()) == []
    assert check(Answer(durum="bulunamadi", cevap="Ama 77 gün olabilir", eksikler="belge"), ledger())
    assert check(Answer(durum="cevaplandi", cevap="Kanıtsız"), ledger())


def test_alinti_semada_zorunlu():
    with pytest.raises(ValidationError):
        Answer(durum="cevaplandi", cevap="Cevap", iddialar=[{"metin": "iddia", "kanitlar": [{"kanit_id": "K1"}]}])
