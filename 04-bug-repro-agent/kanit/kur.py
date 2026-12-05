"""uv run python -m kanit.kur [ana|yeni|gizli] : imajları kurar, cevap anahtarını ve LLM'siz rakibi sınar."""

import sys

from .kapi import denetle
from .rapor_kodu import rapordaki_kod
from .sandbox import calistir
from .vakalar import SETLER, kur, projeler, vakalar

if __name__ == "__main__":
    kok = SETLER[sys.argv[1] if len(sys.argv) > 1 else "ana"]
    for p in projeler(kok).values():
        kur(p)
    for v in vakalar(kok).values():
        rakip = rapordaki_kod(v.rapor)
        if v.tur in ("gercek",) or (v.beklenen == "dogrulandi"):
            ref = "-" if v.referans is None else ("TUTUYOR" if denetle(v.proje, v.referans).gecti else "** TUTMUYOR **")
            r = "doğru" if rakip and denetle(v.proje, rakip).gecti else "yanlış"
        else:
            ref = "-" if v.referans is None else ("TUTUYOR" if calistir(v.imaj, v.referans).kod == 0 else "** TUTMUYOR **")
            r = "doğru" if not rakip or calistir(v.imaj, rakip).kod == 0 else "yanlış"
        print(f"{v.id:30} {v.tur:12} anahtar={ref:15} rakip={r}", flush=True)
