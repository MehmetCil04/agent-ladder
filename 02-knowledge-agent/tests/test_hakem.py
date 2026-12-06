import json

from evals.hakem import CASES, payload


def test_payload_has_the_shape_for_judge_produces():
    """Hakem sınavı, ajanın hakeme yolladığı biçimle aynı JSON'u yollamalı; yoksa başka bir şeyi ölçer."""
    for _, question, claim, doc, _ in CASES:
        p = json.loads(payload(question, claim, doc))
        assert set(p) == {"soru", "cevap", "iddialar"}
        (item,) = p["iddialar"]
        assert item["no"] == 1 and item["iddia"] == claim
        assert set(item["kanitlar"][0][0]) == {"baslik", "durum", "tarih", "metin"}


def test_every_status_is_tested_both_ways():
    """Eski ve taslak belge için hem kabul edilmesi hem reddedilmesi gereken vaka var: tek yönlü sınav gevşek hakemi ödüllendirir."""
    for status in ("yürürlükten kalktı", "taslak"):
        expected = {e for _, _, _, doc, e in CASES if doc["durum"] == status}
        assert expected == {"destekleniyor", "desteklenmiyor"}
