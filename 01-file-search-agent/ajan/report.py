"""DERS 1 - Yapılandırılmış çıktı.

LLM serbest metin üretir; program ise öngörülebilir veri ister. Aradaki sözleşme
bu Pydantic modelleridir. Aynı model üç işe yarar:
  1. JSON şeması olarak Gemini'ye gider ("cevabın bu biçimde olsun"),
  2. dönen cevabı doğrular,
  3. geri kalan kod için tipli bir nesne olur.
"""

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class Source(BaseModel):
    """Bulgunun kanıtı.

    Kaynak önceleri düz metindi (dosya ya da URL). "X yok" bulgusunun kanıtı ise bir dosya değil,
    yapılan ARAMADIR; model bunu yazmaya çalışınca rapor reddediliyor, model de alakasız bir
    dosyayı kaynak gösteriyordu. Eksik olan talimat değil, şemada bunun yeriydi.
    """

    type: Literal["dosya", "arama", "api"] = Field(
        description="dosya: içeriği ya da adı görülen dosya. api: çağrılan URL. "
        "arama: yapılan bir arama, listeleme ya da sonuçsuz okuma denemesi; "
        "bir şeyin bulunamadığını veya okunamadığını göstermek için.")
    ref: str = Field(
        description="dosya için araç sonucundaki yol; api için tam URL; "
        "arama için aranan metin, ad kalıbı, klasör ya da denenen yol (araç adı değil).")
    lines: str = Field(default="", description="Yalnız dosya için satırlar, örn. '12' ya da '2,6-8'. Yoksa boş.")

    @model_validator(mode="before")
    @classmethod
    def _from_text(cls, value: Any) -> Any:
        # Eski kayıtlar ve modelin ara sıra ürettiği düz metin biçimi: 'a.py:2,6-8', 'https://...'
        if not isinstance(value, str):
            return value
        if value.startswith("https://"):
            return {"type": "api", "ref": value}
        m = re.fullmatch(r"(.+?):([\d,\s-]+)", value)
        return {"type": "dosya", "ref": m[1], "lines": m[2]} if m else {"type": "dosya", "ref": value}

    def label(self) -> str:
        if self.type == "arama":
            return f"arama: {self.ref}"
        return f"{self.ref}:{self.lines}" if self.lines else self.ref


class Finding(BaseModel):
    statement: str = Field(description="Tek ve somut bir bulgu.")
    sources: list[Source] = Field(min_length=1, description="Bulgunun dayandığı kanıtlar.")
    confidence: Literal["yüksek", "orta", "düşük"]


class Report(BaseModel):
    title: str
    summary: str = Field(description="Soruya 2-4 cümlelik doğrudan cevap.")
    findings: list[Finding] = Field(min_length=1)
    limitations: list[str] = Field(description="Bulunamayan veya emin olunmayan noktalar. Yoksa boş liste.")


def to_markdown(report: Report) -> str:
    lines = [f"# {report.title}", "", report.summary, "", "## Bulgular", ""]
    for i, f in enumerate(report.findings, 1):
        lines.append(f"{i}. {f.statement} *(güven: {f.confidence})*")
        lines += [f"   - Kaynak: `{s.label()}`" for s in f.sources]
    if report.limitations:
        lines += ["", "## Sınırlar", ""] + [f"- {x}" for x in report.limitations]
    return "\n".join(lines) + "\n"
