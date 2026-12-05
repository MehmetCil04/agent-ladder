"""DERS 2 - Durum (state): grafın ortak masası.

Düğümler birbirini çağırmaz; durumu okur, GÜNCELLEME döndürür. Her alanın bir birleştirme kuralı var:
    düz alan                 -> son yazan kazanır   (taslak)
    Annotated[..., reducer]  -> reducer birleştirir (paralel işçilerin notları)

Durumda yalnız düz veri (dict, str, int) durur: diske yazılır, yarın başka bir süreç okur.
LLM çıktıları Pydantic ile sınırda doğrulanır, sonra model_dump() ile düzleşir.
"""

import operator
from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, Field

# ---------------------------------------------------------------- reducer'lar


def merge_notes(old: list[dict], new: list[dict]) -> list[dict]:
    """Paralel işçiler numara veremez (ikisi de N1 derdi). Numarayı burası verir, tekrarı eler."""
    merged = list(old)
    seen = {(n["kaynak"], n["alinti"]) for n in merged}
    for note in new:
        key = (note["kaynak"], note["alinti"])
        if key not in seen:
            seen.add(key)
            merged.append({**note, "id": f"N{len(merged) + 1}"})
    return merged


class State(TypedDict, total=False):
    istek: str
    rota: str
    rota_nedeni: str
    gorevler: list[dict]                             # yalnız bu turun görevleri
    gecmis_gorevler: Annotated[list[dict], operator.add]
    tur: int                                         # araştırma turu
    notlar: Annotated[list[dict], merge_notes]       # kanıt defteri: {id, bilgi, alinti, kaynak, baslik}
    raporlar: Annotated[list[dict], operator.add]    # işçi raporları
    taslak: dict | None
    deneme: int                                      # bu eleştiri döngüsünde kaçıncı taslak
    taslak_no: int                                   # toplam kaçıncı taslak
    kusurlar: list[str]                              # son denetimin buldukları; boş = temiz
    denetimler: Annotated[list[dict], operator.add]  # bütün denetimlerin tarihi
    denetim_etiketi: str                             # kod+eleştirmen | kod | kusurlu
    insan_notlari: Annotated[list[str], operator.add]
    karar: str
    onay_ozeti: str                                  # insanın onayladığı metnin özeti
    sonuc: str                                       # yayinlandi | reddedildi | cevaplandi | kapsam_disi | vazgecildi
    cikti: str
    dosya: str
    istek_sayisi: Annotated[int, operator.add]
    token: Annotated[int, operator.add]


# ---------------------------------------------------------------- LLM çıktılarının şemaları


class Route(BaseModel):
    gerekce: str = Field(description="Tek cümle. Önce gerekçe, sonra rota.")
    rota: Literal["arastirma", "dogrudan", "kapsam_disi"]


class Task(BaseModel):
    isci: Literal["ansiklopedi", "akademik"]
    soru: str = Field(description="İşçinin başka bağlam görmeden anlayacağı, kendi başına yeterli tek soru")


class Plan(BaseModel):
    gerekce: str = Field(description="Eldeki notlar isteği karşılıyor mu, ne eksik? En çok iki cümle.")
    yeterli: bool
    gorevler: list[Task] = Field(description="yeterli ise boş; değilse 1-3 görev")


class Note(BaseModel):
    bilgi: str = Field(description="Türkçe tek cümle bulgu")
    alinti: str = Field(description="Okunan metinden birebir, kısaltmadan ve çevirmeden kopyalanmış 1-2 cümle")
    kaynak_id: str = Field(description="Aracın döndürdüğü kaynak_id")


class WorkerReport(BaseModel):
    """İşi bitirir. Bulunamadıysa notlar boş kalır ve ozet neden bulunamadığını söyler."""
    ozet: str = Field(description="Ne bulundu, ne bulunamadı; en çok iki cümle")
    notlar: list[Note]


class Paragraph(BaseModel):
    metin: str
    notlar: list[str] = Field(description="Bu paragrafın dayandığı not numaraları, ör. ['N1','N3']")


class Draft(BaseModel):
    baslik: str
    paragraflar: list[Paragraph]


class ParagraphVerdict(BaseModel):
    no: int
    gerekce: str
    dayanak: Literal["tam", "kismi", "yok"]


class RequestPart(BaseModel):
    parca: str = Field(description="İsteğin sorduğu tek şey, ör. 'kurulu güç'")
    durum: Literal["yanitlandi", "kaynakta_yok_denmis", "eksik"] = Field(description="Metinde bu parçanın karşılığı; hiç değinilmemişse eksik")


class Critique(BaseModel):
    istek_parcalari: list[RequestPart] = Field(description="İsteğin sorduğu HER şey ayrı ayrı; önce bunu doldur")
    paragraflar: list[ParagraphVerdict]
    istegi_karsilama: int = Field(description="1-5")
    anlatim: int = Field(description="1-5")
    sorunlar: list[str] = Field(description="Somut, uygulanabilir düzeltmeler. Sorun yoksa boş.")
