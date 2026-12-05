import json

import pytest
from langgraph.types import Command

from orkestra import nodes
from orkestra.llm import DailyQuotaError, LLMError
from orkestra.nodes import MAX_DRAFTS, MAX_ROUNDS, BudgetError
from orkestra.publish import PublishError
from orkestra.state import Route

from .conftest import FakeLLM, critique, draft, plan, run


def decide(world, g, karar="onayla", **kw):
    ozet = kw.pop("ozet", None) or world.shown(g)["ozet"]
    return run(g, Command(resume={"karar": karar, "ozet": ozet, **kw}), world.cfg)


# ---------------------------------------------------------------- rota

@pytest.mark.parametrize("rota,sonuc", [("dogrudan", "cevaplandi"), ("kapsam_disi", "kapsam_disi")])
def test_arastirma_gerektirmeyen_rotalar_isci_calistirmaz(world, rota, sonuc):
    llm = FakeLLM(yonlendirici=[Route(gerekce="g", rota=rota)])
    _, s = world.start(llm)
    assert s["sonuc"] == sonuc and llm.count("yonetici") == 0 and not world.files


# ---------------------------------------------------------------- supervisor / worker

def test_paralel_notlar_carpismadan_numaralanir(world):
    llm = FakeLLM()
    _, s = world.start(llm)
    assert [n["id"] for n in s["notlar"]] == ["N1", "N2"] and len({n["kaynak"] for n in s["notlar"]}) == 2
    assert llm.count("yonetici") == 2  # iki işçi bitince yönetici TEK kez
    assert s["istek_sayisi"] == len(llm.calls) and s["token"] == 10 * len(llm.calls)


def test_ayni_gorev_ikinci_kez_verilmez_ve_tur_sinirli(world):
    llm = FakeLLM(yonetici=[plan("ansiklopedi")])
    _, s = world.start(llm)
    assert llm.calls.count("isci:ansiklopedi") == 3 and s["sonuc"] == "vazgecildi"


def test_tur_siniri(world):
    llm = FakeLLM(yonetici=[plan("ansiklopedi", soru=f"s{i}") for i in range(9)])
    world.start(llm)
    assert llm.count("yonetici") == MAX_ROUNDS


def test_hic_aramadan_yeterli_denemez(world):
    _, s = world.start(FakeLLM(yonetici=[plan(ok=True)]))
    assert len(s["notlar"]) == 2


def test_uydurma_alinti_ana_akisa_giremez(world):
    llm = FakeLLM()
    llm.worker_quote = "Köprü tam 5000 metre uzunluğunda ve altındandır."
    _, s = world.start(llm)
    assert s["sonuc"] == "vazgecildi" and not s.get("notlar") and all(r["dusen"] == 1 for r in s["raporlar"])
    assert llm.count("yazar") == 0


def test_isci_baska_bilgi_gormez(world):
    seen = []

    class Spy(FakeLLM):
        def step(self, role, system, contents, tools, only):
            seen.append(json.dumps(contents, ensure_ascii=False))
            return super().step(role, system, contents, tools, only)

    world.start(Spy())
    assert all("Köprüyü anlat" not in c for c in seen)


# ---------------------------------------------------------------- reflection

def test_kod_kapisi_elestirmenden_once_ve_bedava(world):
    llm = FakeLLM(yazar=[draft("Uzunluk 9999 metredir."), draft()])
    g, s = world.start(llm)
    assert llm.count("yazar") == 2 and llm.count("elestirmen") == 1 and s["denetim_etiketi"] == "kod+eleştirmen"
    payload = json.loads([p for r, p in llm.payloads if r == "yazar"][1])
    assert "9999" in payload["kusurlar"][0] and payload["onceki_taslak"]


def test_elestirmen_kusuru_yazara_doner(world):
    llm = FakeLLM(elestirmen=[critique("yok"), critique()])
    _, s = world.start(llm)
    assert llm.count("yazar") == 2 and s["kusurlar"] == [] and len(s["denetimler"]) == 4


def test_elestirmen_onceki_elestiriyi_ve_arastirmayi_gormez(world):
    llm = FakeLLM(elestirmen=[critique("yok", sorunlar=["GIZLI-KUSUR"]), critique()])
    world.start(llm)
    second = [p for r, p in llm.payloads if r == "elestirmen"][1]
    assert "GIZLI-KUSUR" not in second and "bilgi" not in second and "rapor" not in second


def test_oneri_tek_basina_ret_degil_ve_eksik_karar_gecmez(world):
    assert nodes.judge(critique(sorunlar=["şu kelime daha iyi olabilir"]), 1) == []
    assert nodes.judge(critique(), 2) and nodes.judge(critique("kismi"), 1) and nodes.judge(critique(istek=3), 1)
    assert nodes.judge(critique(anlatim=3), 1)
    assert nodes.judge(critique(parcalar=["yanitlandi", "eksik"]), 1) and nodes.judge(critique(parcalar=[]), 1)
    assert nodes.judge(critique(parcalar=["yanitlandi", "kaynakta_yok_denmis"]), 1) == []


def test_dongu_sinirli_ve_kusurlu_metin_kolayca_onaylanamaz(world):
    llm = FakeLLM(elestirmen=[critique("yok")])
    g, s = world.start(llm)
    assert llm.count("yazar") == MAX_DRAFTS and s["denetim_etiketi"] == "kusurlu"
    decide(world, g)
    assert "denetimden geçmedi" in world.shown(g)["hata"] and not world.files
    s = decide(world, g, yine_de=True)
    assert s["sonuc"] == "yayinlandi" and "Uyarı" in world.files[0].read_text()


def test_elestirmen_cokerse_denetlendi_denmez(world):
    _, s = world.start(FakeLLM(elestirmen=[LLMError("x")]))
    assert s["denetim_etiketi"] == "kod" and s["kusurlar"] == []


# ---------------------------------------------------------------- insan onayı

def test_onaysiz_yayin_yok_ve_baska_surec_onaylar(world):
    llm = FakeLLM()
    g, s = world.start(llm)
    assert g.get_state(world.cfg).next == ("onay",) and not world.files
    fresh = FakeLLM()                      # yeni süreç: yeni model, yeni graf, yeni bağlantı
    s = decide(world, world.open(fresh))
    assert s["sonuc"] == "yayinlandi" and len(world.files) == 1 and fresh.calls == []
    text = world.files[0].read_text()
    assert "sabit://ansiklopedi" in text and "[1][2]" in text


def test_ret_hicbir_sey_yayinlamaz(world):
    g, _ = world.start(FakeLLM())
    assert decide(world, g, "reddet")["sonuc"] == "reddedildi" and not world.files


def test_eski_metnin_onayi_yenisini_yayinlamaz(world):
    g, _ = world.start(FakeLLM(yazar=[draft(), draft("Ek cümle geldi.")]))
    old = world.shown(g)["ozet"]
    decide(world, g, "duzelt", not_="kısalt")
    assert world.shown(g)["ozet"] != old
    decide(world, g, ozet=old)
    assert "başka bir metin" in world.shown(g)["hata"] and not world.files


@pytest.mark.parametrize("cevap", ["evet", {"karar": "YAYINLA"}, {}, {"karar": "duzelt", "ozet": "?"}])
def test_bozuk_karar_yayinlamaz(world, cevap):
    g, _ = world.start(FakeLLM())
    run(g, Command(resume=cevap), world.cfg)
    assert g.get_state(world.cfg).next == ("onay",) and not world.files


def test_notsuz_duzeltme_reddedilir(world):
    g, _ = world.start(FakeLLM())
    decide(world, g, "duzelt", not_="  ")
    assert "not gerekli" in world.shown(g)["hata"]


def test_insan_notu_yazara_ve_elestirmene_gider_hak_sifirlanir(world):
    llm = FakeLLM(elestirmen=[critique("yok")] * MAX_DRAFTS + [critique("yok"), critique()])
    g, _ = world.start(llm)
    s = decide(world, g, "duzelt", not_="daha sade yaz")
    assert llm.count("yazar") == MAX_DRAFTS + 2 and s["denetim_etiketi"] == "kod+eleştirmen"
    assert all("daha sade yaz" in [p for r, p in llm.payloads if r == role][-1] for role in ("yazar", "elestirmen"))


def test_insan_ek_arastirma_isteyebilir(world):
    llm = FakeLLM(yonetici=[plan("ansiklopedi", "akademik"), plan(ok=True), plan("akademik", soru="trafik?"), plan(ok=True)])
    g, _ = world.start(llm)
    before = llm.calls.count("isci:akademik")
    s = decide(world, g, "arastir", not_="trafiği de ara")
    assert llm.calls.count("isci:akademik") == before + 3 and g.get_state(world.cfg).next == ("onay",)
    assert len(s["notlar"]) == 2  # aynı alıntı ikinci kez eklenmedi


def test_ek_arastirma_tur_hakki_bitmisken_de_tek_tur_verir(world):
    llm = FakeLLM(yonetici=[plan("ansiklopedi", "akademik")] + [plan("akademik", soru=f"s{i}") for i in range(9)])
    g, _ = world.start(llm)
    assert llm.count("yonetici") == MAX_ROUNDS
    decide(world, g, "arastir", not_="devam")
    assert llm.count("yonetici") == MAX_ROUNDS + 1


# ---------------------------------------------------------------- çökme ve devam

def test_bir_isci_cokerse_digeri_tekrar_calismaz(world):
    llm = FakeLLM()
    llm.worker_error = "akademik"
    with pytest.raises(LLMError):
        world.start(llm)
    fresh = FakeLLM(yonetici=[plan(ok=True)])
    s = run(world.open(fresh), None, world.cfg)
    assert fresh.calls.count("isci:ansiklopedi") == 0 and fresh.calls.count("isci:akademik") == 3
    assert fresh.count("yonlendirici") == 0 and len(s["notlar"]) == 2


def test_gunluk_kota_elestirmende_biterse_yarin_oradan(world):
    with pytest.raises(DailyQuotaError):
        world.start(FakeLLM(elestirmen=[DailyQuotaError("x")]))
    fresh = FakeLLM()
    s = run(world.open(fresh), None, world.cfg)
    assert fresh.calls == ["elestirmen"] and s["denetim_etiketi"] == "kod+eleştirmen"


def test_yayindan_sonra_cokerse_cift_yayin_olmaz(world, monkeypatch):
    g, _ = world.start(FakeLLM())
    real = nodes.publish

    def crash(*a):
        real(*a)
        raise OSError("dosya yazıldı, kayıt yazılmadan elektrik gitti")

    monkeypatch.setattr(nodes, "publish", crash)
    with pytest.raises(OSError):
        decide(world, g)
    monkeypatch.setattr(nodes, "publish", real)
    s = run(world.open(FakeLLM()), None, world.cfg)
    assert s["sonuc"] == "yayinlandi" and len(world.files) == 1


def test_onaydan_sonra_degisen_metin_yayinlanmaz(world):
    g, s = world.start(FakeLLM())
    decide(world, g, "reddet")
    other = {**s["taslak"], "baslik": "Başka bir başlık"}
    cfg = g.update_state(world.cfg, {"karar": "onayla", "onay_ozeti": nodes.digest(nodes.render(s)), "taslak": other}, as_node="onay")
    with pytest.raises(PublishError):
        run(g, None, cfg | {"recursion_limit": 60})
    assert not world.files


def test_butce_dolunca_durur_butce_artinca_surer(world):
    with pytest.raises(BudgetError):
        world.start(FakeLLM(), max_requests=3)
    s = run(world.open(FakeLLM(yonetici=[plan(ok=True)]), max_requests=60), None, world.cfg)
    assert s["denetim_etiketi"] == "kod+eleştirmen"


def test_gecmise_donup_baska_dal_acilir(world):
    g, s = world.start(FakeLLM())
    before = next(h for h in g.get_state_history(world.cfg) if h.next == ("yazar",))
    g2 = world.open(FakeLLM(yazar=[draft("Çatal cümlesi.")]))
    cfg = g2.update_state(before.config, {"insan_notlari": ["çatal"]})
    s2 = run(g2, None, cfg | {"recursion_limit": 60})
    assert "Çatal" in s2["taslak"]["paragraflar"][0]["metin"] and "Çatal" not in s["taslak"]["paragraflar"][0]["metin"]


def test_durum_yalniz_duz_veri(world):
    g, _ = world.start(FakeLLM())
    json.dumps(g.get_state(world.cfg).values)
