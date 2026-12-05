"""Aramanın sınavı. Model çağırmaz, kota harcamaz: önce bunu düzelt, sonra ajana bak.

    uv run python -m evals.arama [--model ADI]

isabet@k: doğru parça ilk k sonuçta mı?   MRR: 1 / doğru parçanın sırası (ortalama)
"""

import argparse
from pathlib import Path

from bilgi.chunks import load_chunks
from bilgi.search import DEFAULT_MODEL, Index, LocalEmbedder

DOCS = Path(__file__).parent.parent / "ornek" / "dokumanlar"

# tür: "tam" belgedeki kelimelerle, "anlam" başka kelimelerle, "ascii" Türkçe harfsiz yazılmış
CASES = [
    ("tam", "iade süresi kaç gün", "iade-politikasi#iade-suresi"),
    ("tam", "Ardahan teslim süresi", "kargo#teslim-suresi"),
    ("tam", "net ciro nasıl hesaplanır", "veri-sozlugu#net-ciro"),
    ("tam", "kritik stok eşiği", "stok-politikasi#kritik-stok-esigi"),
    ("tam", "toptan iskonto oranı", "toptan-satis#iskonto-ve-vade"),
    ("tam", "espresso demleme oranı", "kahve-rehberi#demleme-orani"),
    ("tam", "aktif müşteri tanımı", "veri-sozlugu#aktif-musteri"),
    ("anlam", "aldığım şeyi geri vermek istiyorum, ne kadar vaktim var", "iade-politikasi#iade-suresi"),
    ("anlam", "kutu ezik geldi ne yapmalıyım", "kargo#hasarli-paket"),
    ("anlam", "param ne zaman kartıma döner", "iade-politikasi#para-iadesi"),
    ("anlam", "cumartesi telefonla ulaşabilir miyim", "musteri-hizmetleri#calisma-saatleri"),
    ("anlam", "kafem için yüklü miktarda çekirdek almak istiyorum, en az ne kadar almalıyım", "toptan-satis#asgari-siparis"),
    ("anlam", "çekirdekleri buzlukta tutsam bozulur mu", "kahve-rehberi#saklama"),
    ("anlam", "fiyatlar lira mı tutuluyor", "veri-sozlugu#para-birimi"),
    ("anlam", "biriken puanlarım ne zaman yanar", "sadakat-programi#puanlarin-gecerliligi"),
    ("anlam", "bedava gönderim için ne kadarlık alışveriş lazım", "kargo#ucretsiz-kargo"),
    ("ascii", "musteri hizmetleri calisma saatleri", "musteri-hizmetleri#calisma-saatleri"),
    ("ascii", "acilmis kahve iade edilir mi", "iade-politikasi#iade-edilemeyen-urunler"),
    ("ascii", "SIRNAK KARGO KAC GUN", "kargo#teslim-suresi"),
]


def rank_of(index: Index, query: str, target: str, mode: str) -> int | None:
    ids = [h.chunk.id for h in index.search(query, limit=10, mode=mode)]
    return ids.index(target) + 1 if target in ids else None


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--detay", action="store_true")
    args = p.parse_args()
    chunks = load_chunks(DOCS)
    known = {c.id for c in chunks}
    assert all(t in known for _, _, t in CASES), [t for _, _, t in CASES if t not in known]
    index = Index(chunks, LocalEmbedder(args.model))
    print(f"{len(chunks)} parça, {len(CASES)} soru, model: {args.model}\n")
    print(f"{'yöntem':<10}{'tür':<8}{'isabet@1':>10}{'isabet@4':>10}{'MRR':>8}")
    for mode in ("keyword", "vector", "hybrid"):
        ranks = [(kind, q, rank_of(index, q, t, mode)) for kind, q, t in CASES]
        for kind in ("tam", "anlam", "ascii", "HEPSİ"):
            rs = [r for k, _, r in ranks if kind in (k, "HEPSİ")]
            hit = lambda k: sum(r is not None and r <= k for r in rs)
            print(f"{mode:<10}{kind:<8}{hit(1):>7}/{len(rs):<2}{hit(4):>7}/{len(rs):<2}"
                  f"{sum(1 / r for r in rs if r) / len(rs):>8.2f}")
        if args.detay:
            for _, q, r in ranks:
                if r is None or r > 1:
                    print(f"     sıra={r}  {q}")


if __name__ == "__main__":
    main()
