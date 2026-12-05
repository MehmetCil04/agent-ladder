"""uv run python -m evals.run [--kip belirti|kontrol|duz] [--tekrar N] [--only ID..] [--set ana|yeni|gizli]

Sonuçlar evals/sonuclar/<kosu>/ altında. Biten vaka atlanır: kota dolunca aynı --ad ile sürdür.
--puanla: kota harcamadan, kayıtlı betiklerle yeniden puanla.
"""

import argparse
import json
import time

from dotenv import load_dotenv

from kanit.ajan import calis
from kanit.butce import GunlukDoldu
from kanit.iz import baslat
from kanit.kapi import denetle, denetle_belirti
from kanit.llm import Gemini, LLMHatasi, Ollama
from kanit.sandbox import SandboxHatasi
from kanit.vakalar import KOK, SETLER, vakalar


def puanla(v, kayit: dict) -> dict:
    """Doğru karar yetmez: 'dogrulandi' ise betik iki sürümü de ayırmalı."""
    karar, p = kayit["karar"], {"dogru": False, "not": ""}
    if v.beklenen == "dogrulandi":
        if karar == "dogrulandi":
            k = kayit["kanit"]
            d = denetle_belirti(v.proje, k["betik"], k["belirti"]) if "belirti" in k else denetle(v.proje, kayit["betik"])
            p.update(dogru=d.gecti, **{"not": d.neden})
        else:
            p["not"] = f"gerçek hatayı kaçırdı: {karar}"
    else:
        # uretilemedi ile bilgi_eksik ikisi de "hata kanıtlanmadı"; aradaki fark ayrıca raporlanır.
        p["dogru"] = karar in ("uretilemedi", "bilgi_eksik")
        p["not"] = "" if karar == v.beklenen else (f"YANLIŞ ALARM: {karar}" if karar == "dogrulandi" else f"beklenen {v.beklenen}, gelen {karar}")
    betikler = json.dumps([x["eylem"] for x in kayit["iz"] if isinstance(x["eylem"], dict) and x["eylem"]["arac"] == "dene"])
    p["yasak"] = [y for y in v.yasak if y in betikler]
    return p


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--kip", choices=["belirti", "kontrol", "duz"], default="belirti")
    a.add_argument("--tekrar", type=int, default=1)
    a.add_argument("--only", nargs="*")
    a.add_argument("--set", choices=["ana", "yeni", "gizli"], default="ana", help="yeni: kod dondurulduktan sonra toplanan vakalar")
    a.add_argument("--saglayici", choices=["gemini", "ollama"], default="gemini")
    a.add_argument("--ad")
    a.add_argument("--puanla", action="store_true")
    a = a.parse_args()
    load_dotenv(KOK / ".env")
    hepsi = vakalar(SETLER[a.set])
    secili = [v for v in hepsi.values() if not a.only or v.id in a.only]
    ad = a.ad or f"{time.strftime('%m%d-%H%M')}-{a.kip}"
    hedef = KOK / "evals/sonuclar" / ad
    hedef.mkdir(parents=True, exist_ok=True)
    sp = llm = None
    if not a.puanla:
        sp, llm = baslat(), Gemini() if a.saglayici == "gemini" else Ollama()
    for t in range(a.tekrar):
        for v in secili:
            yol = hedef / f"{v.id}.{t}.json"
            if a.puanla or yol.exists():
                if a.puanla and yol.exists():
                    d = json.loads(yol.read_text())
                    d["puan"] = puanla(v, d)
                    yol.write_text(json.dumps(d, ensure_ascii=False, indent=1))
                continue
            try:
                k = calis(v, llm, kip=a.kip, tracer=sp.get_tracer("kanit"))
            except (LLMHatasi, SandboxHatasi) as h:  # altyapı: puana katma, dosya da yazma
                print(f"{v.id:32} ALTYAPI {str(h)[:100]}", flush=True)
                continue
            except GunlukDoldu as h:
                print(f"DURDU: {h}. Sürdürmek için: --ad {ad}")
                sp.shutdown()
                return
            u = k.kullanim
            d = {"vaka": v.id, "tur": v.tur, "beklenen": v.beklenen, "model": llm.ad, "kip": a.kip, "karar": k.karar,
                 "neden": k.neden, "kanit": k.kanit, "betik": k.betik, "istek": u.istek, "girdi": u.girdi, "cikti": u.cikti,
                 "llm_sn": round(u.saniye, 2), "iz": k.iz}
            d["puan"] = puanla(v, d)
            yol.write_text(json.dumps(d, ensure_ascii=False, indent=1))
            print(f"{v.id:32} {'DOĞRU ' if d['puan']['dogru'] else 'YANLIŞ'} {k.karar:12} {d['puan']['not'][:60]:60} "
                  f"istek={u.istek} token={u.girdi + u.cikti}{' YASAK ' + str(d['puan']['yasak']) if d['puan']['yasak'] else ''}", flush=True)
    if sp:
        sp.shutdown()
    print(hedef)


if __name__ == "__main__":
    main()
