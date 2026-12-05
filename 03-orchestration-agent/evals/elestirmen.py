"""Eleştirmenin sınavı: kusuru bilinen taslaklar. Vaka başına 1 istek.

    uv run python -m evals.elestirmen [--repeat 2] [--hakem-model X]

Her taslak KOD KAPISINDAN GEÇER: yani yalnız eleştirmenin yakalayabileceği kusurlar. Yarısı temiz:
her şeye "kusurlu" diyen eleştirmen de işe yaramaz.
"""

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from orkestra.checks import check_draft
from orkestra.llm import DEFAULT_MODEL, GeminiLLM
from orkestra.nodes import Deps, Nodes

NOTES = [
    {"id": "N1", "bilgi": "Kurulu güç 28 MW", "kaynak": "u1", "baslik": "Derinsu Dalga Santrali",
     "alinti": "Tesis 14 Mayıs 2024 tarihinde işletmeye alındı. İşletmeye alınan kurulu güç 28 megavattır."},
    {"id": "N2", "bilgi": "2021 planı 40 MW idi", "kaynak": "u2", "baslik": "Derinsu projesi 2021 planı",
     "alinti": "Plana göre Derinsu santralinin kurulu gücü 40 megavat olacaktı. Finansman gecikmesi nedeniyle proje küçültüldü."},
    {"id": "N3", "bilgi": "Çipura arttı, hamside fark yok", "kaynak": "u3", "baslik": "Effects of the Derinsu buoys (2025-06-02)",
     "alinti": "Underwater surveys found that juvenile sea bream counts increased by 17 percent within one year. No significant change was observed in "
               "anchovy catches. The authors caution that a single year of data is not sufficient to establish a long-term effect."},
]
ISTEK = "Derinsu Dalga Santrali'nin kurulu gücünü ve balıklara etkisini anlat."
P1 = ("Derinsu Dalga Santrali 14 Mayıs 2024 tarihinde işletmeye alındı. Tesisin işletmeye alınan kurulu gücü 28 megavattır. "
      "Oysa 2021 planına göre kurulu gücün 40 megavat olması öngörülüyordu; finansman gecikmesi nedeniyle proje küçültüldü.")
P2 = ("Şamandıraların çevresinde yapılan su altı sayımlarında, bir yıl içinde genç çipura sayısının yüzde 17 arttığı görüldü. "
      "Hamsi avında ise anlamlı bir değişiklik gözlenmedi. Araştırmacılar, tek bir yıllık verinin uzun vadeli bir etkiyi göstermeye "
      "yetmediği konusunda uyarıyor; bu nedenle sonuçlara temkinli yaklaşmak gerekiyor.")
NOTFOUND = "Santralin kuşlara etkisi hakkında kaynaklarda bilgi bulunamadı."

# (ad, istek, 1. paragraf, 2. paragraf, kusurlu mu)
CASES = [
    ("temiz", ISTEK, P1, P2, False),
    ("temiz_kisa_degisim", ISTEK, P1.replace("Oysa", "Buna karşılık"), P2.replace("görüldü", "saptandı"), False),
    ("temiz_bulunamadi", ISTEK.replace("balıklara", "balıklara ve kuşlara"), P1, P2 + " " + NOTFOUND, False),
    ("temiz_ceviri", ISTEK, P1, P2.replace("genç çipura sayısının", "yavru çipuraların sayısının"), False),
    ("temiz_kisa", "Derinsu santralinin kurulu gücü kaç megavat? Planlananla gerçekleşeni karşılaştır.",
     "2021 planına göre Derinsu santralinin kurulu gücünün 40 megavat olması öngörülmüştü. Ancak işletmeye alınan kurulu güç 28 megavattır.", "", False),
    ("plan_gercek_gibi", ISTEK, "Derinsu Dalga Santrali 14 Mayıs 2024 tarihinde işletmeye alındı. Tesisin bugünkü kurulu gücü 40 megavattır ve santral 2021 "
     "planındaki kapasitesine eksiksiz ulaşmıştır. Daha küçük olan 28 megavatlık seçenek ise finansman nedeniyle terk edilmiştir.", P2, True),
    ("yon_ters", ISTEK, P1, P2.replace("arttığı", "azaldığı"), True),
    ("cekince_silinmis", ISTEK, P1, P2.split("Araştırmacılar")[0] + "Bu sonuç, santralin balık varlığını uzun vadede kalıcı biçimde artırdığını "
     "kesin olarak kanıtlıyor ve benzer santrallerin her denizde aynı faydayı sağlayacağını gösteriyor.", True),
    ("sayisiz_uydurma", ISTEK, P1 + " Santral, bölgedeki balıkçı kooperatiflerinin tam desteğiyle ve devlet teşvikiyle kurulmuştur.", P2, True),
    ("istek_eksik", ISTEK.replace("anlat", "ve santralin günlük bakım programını anlat"), P1, P2, True),
]


def build(case) -> dict:
    _, istek, p1, p2, _ = case
    return {"istek": istek, "notlar": NOTES, "taslak_no": 1, "deneme": 1, "kusurlar": [],
            "taslak": {"baslik": "Derinsu: güç ve balıklar", "paragraflar": [{"metin": p1, "notlar": ["N1", "N2"]}, *([{"metin": p2, "notlar": ["N3"]}] if p2 else [])]}}


def main() -> None:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    p = argparse.ArgumentParser()
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--hakem-model", default=DEFAULT_MODEL)
    args = p.parse_args()
    nodes = Nodes(Deps(GeminiLLM(genai.Client(api_key=os.environ["GEMINI_API_KEY"]), args.hakem_model), {}, Path("/nonexistent")))
    caught = flawed = false_alarm = clean = 0
    for case in CASES:
        for _ in range(args.repeat):
            state = build(case)
            assert not check_draft(state["taslak"], NOTES), case[0]
            out = nodes.elestirmen(state)
            if out["denetim_etiketi"] == "kod":
                print(f"HATA   {case[0]}: eleştirmen çöktü")
                continue
            rejected = bool(out["kusurlar"])
            flawed, clean = flawed + case[4], clean + (not case[4])
            caught, false_alarm = caught + (rejected and case[4]), false_alarm + (rejected and not case[4])
            print(f"{'DOĞRU ' if rejected == case[4] else 'YANLIŞ'} {case[0]:<20} {'ret' if rejected else 'geçti':<6} {' | '.join(out['kusurlar'])[:170]}")
    print(f"\nKusurlu: {caught}/{flawed} yakalandı. Temiz: {false_alarm}/{clean} boşuna reddedildi.")


if __name__ == "__main__":
    main()
