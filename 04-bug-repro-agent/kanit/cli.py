"""kanit liste | incele VAKA | karar VAKA"""

import argparse
import json
import sys

from dotenv import load_dotenv

from .ajan import calis
from .butce import GunlukDoldu
from .iz import baslat
from .llm import Gemini, LLMHatasi
from .onay import BEKLEYEN, OnayHatasi, beklet, temiz, yayinla
from .sandbox import SandboxHatasi
from .vakalar import KOK, SETLER, vakalar


def main(argv=None, sor=input):
    a = argparse.ArgumentParser(prog="kanit")
    a.add_argument("komut", choices=["liste", "incele", "karar"])
    a.add_argument("vaka", nargs="?")
    a.add_argument("--set", choices=["ana", "yeni", "gizli"], default="ana")
    a = a.parse_args(argv)
    if a.komut == "liste":
        for y in sorted(BEKLEYEN.glob("*.json")):
            d = json.loads(y.read_text())
            print(f"{d['vaka']:32} {d['karar']:12} {d['ozet']}")
        return 0
    hepsi = vakalar(SETLER[a.set])
    if a.vaka not in hepsi:
        print("bilinmeyen vaka", file=sys.stderr)
        return 2
    v = hepsi[a.vaka]
    if a.komut == "incele":
        load_dotenv(KOK / ".env")
        sp = baslat()
        try:
            k = calis(v, Gemini(), tracer=sp.get_tracer("kanit"))
            print(f"{k.karar}: {temiz(k.neden)}  (istek={k.kullanim.istek})")
            if k.karar != "butce_doldu":
                print("onay bekliyor:", beklet(v, k.karar, k.kanit))
        except (LLMHatasi, GunlukDoldu, SandboxHatasi) as h:
            print(f"altyapı: {h}", file=sys.stderr)
            return 3
        finally:
            sp.shutdown()
        return 0
    yol = BEKLEYEN / f"{v.id}.json"
    if not yol.exists():
        print("bekleyen yok; önce: kanit incele", file=sys.stderr)
        return 2
    d = json.loads(yol.read_text())
    print(f"=== RAPOR (güvenilmez)\n{temiz(v.rapor)[:3000]}\n=== KARAR: {d['karar']}\n=== YAYINLANACAK YORUM\n{temiz(d['yorum'])}\n")
    if sor(f"Yayınlamak için özeti yaz ({d['ozet']}), vazgeçmek için Enter: ").strip() != d["ozet"]:
        print("yayınlanmadı")
        return 1
    try:
        print("yazıldı:", yayinla(json.loads(yol.read_text()), d["ozet"]))
    except OnayHatasi as h:
        print(h, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
