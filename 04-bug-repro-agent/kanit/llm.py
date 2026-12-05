"""DERS 5 - Model katmanı. Sağlayıcı değişir, sözleşme değişmez: mesajlar -> JSON eylem.

Araç çağrısını SDK'ya değil şemaya bağladık: küçük yerel model de aynı döngüyle çalışır.
Yeniden deneme geçici hata içindir; günlük kota dolduysa beklemek faydasızdır, hemen durur.
"""

import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

import httpx
from pydantic import BaseModel, Field

from .butce import GunlukDoldu, gunluk_say

Arac = Literal["ara", "oku", "dene", "teslim"]
KARAR = Field(default="yok", description="teslim: karar; diğer araçlarda yok")
KararTipi = Literal["yok", "dogrulandi", "uretilemedi", "bilgi_eksik"]


class EylemDuz(BaseModel):
    """Kontrolsüz kip: pilotun aynısı, karşılaştırma için durur."""
    dusunce: str = Field(description="Tek cümle: neden bu adım?")
    arac: Arac
    metin: str = Field(default="", description="ara: aranan düz metin")
    yol: str = Field(default="", description="oku: dosya yolu")
    satir: int = Field(default=1, description="oku: başlangıç satırı")
    betik: str = Field(default="", description="dene: çalıştırılacak tam Python betiği")
    karar: KararTipi = KARAR


class EylemBelirti(BaseModel):
    dusunce: str = Field(description="Tek cümle: neden bu adım?")
    arac: Arac
    metin: str = Field(default="", description="ara: aranan düz metin")
    yol: str = Field(default="", description="oku: dosya yolu")
    satir: int = Field(default=1, description="oku: başlangıç satırı")
    betik: str = Field(default="", description="dene: kütüphaneyi çağırıp gerçek sonucu print eden betik; assert yok")
    belirti: str = Field(default="", description="dene: raporda birebir geçen YANLIŞ çıktı ya da hata mesajı")
    karar: KararTipi = KARAR


class EylemKontrol(BaseModel):
    dusunce: str = Field(description="Tek cümle: neden bu adım?")
    arac: Arac
    metin: str = Field(default="", description="ara: aranan düz metin")
    yol: str = Field(default="", description="oku: dosya yolu")
    satir: int = Field(default=1, description="oku: başlangıç satırı")
    kurulum: str = Field(default="", description="dene: import'lar ve sınıf tanımları")
    beklenti: str = Field(default="", description="dene: `def beklenti(g):` fonksiyonu; kütüphaneyi çağırır ve DOĞRU davranışı assert eder")
    deney: str = Field(default="", description="dene: hatayı tetikleyen g değeri, tek Python ifadesi")
    kontrol: str = Field(default="", description="dene: hatanın görülmediği, aynı türden sağlıklı g değeri, tek Python ifadesi")
    karar: KararTipi = KARAR


@dataclass
class Kullanim:
    istek: int = 0
    girdi: int = 0
    cikti: int = 0
    saniye: float = 0

    def __iadd__(self, o):
        self.istek += o.istek
        self.girdi += o.girdi
        self.cikti += o.cikti
        self.saniye += o.saniye
        return self


class LLMHatasi(Exception):
    pass


class LLM(Protocol):
    ad: str
    def adim(self, sistem: str, mesajlar: list[dict], sema: type[BaseModel]) -> tuple[str, Kullanim]: ...


class Ollama:
    def __init__(self, model="qwen2.5-coder:7b", ctx=16384):
        self.ad, self.model, self.ctx = f"ollama/{model}", model, ctx

    def adim(self, sistem, mesajlar, sema):
        t = time.monotonic()
        try:
            r = httpx.post("http://127.0.0.1:11434/api/chat", timeout=300, json={
                "model": self.model, "stream": False, "format": sema.model_json_schema(),
                "messages": [{"role": "system", "content": sistem}, *mesajlar],
                "options": {"num_ctx": self.ctx, "temperature": 0.2, "num_predict": 1500}})
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise LLMHatasi(f"Ollama: {e}") from e
        d = r.json()
        return d["message"]["content"], Kullanim(1, d.get("prompt_eval_count", 0), d.get("eval_count", 0), time.monotonic() - t)


class Gemini:
    def __init__(self, model="gemini-3.5-flash-lite", istemci=None, uyu: Callable[[float], None] = time.sleep,
                 say: Callable[[], int] = gunluk_say):
        if istemci is None:
            from google import genai
            if not os.environ.get("GEMINI_API_KEY"):
                raise LLMHatasi("GEMINI_API_KEY yok (.env)")
            istemci = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        self.ad, self.model, self.istemci, self.uyu, self.say = f"gemini/{model}", model, istemci, uyu, say

    def adim(self, sistem, mesajlar, sema):
        from google.genai import errors, types
        icerik = [types.Content(role="model" if m["role"] == "assistant" else "user",
                                parts=[types.Part(text=m["content"])]) for m in mesajlar]
        k = Kullanim()
        for bekle in (5, 15, 40, None):
            self.say()
            t = time.monotonic()
            k.istek += 1
            try:
                r = self.istemci.models.generate_content(model=self.model, contents=icerik, config=types.GenerateContentConfig(
                    system_instruction=sistem, response_mime_type="application/json", response_schema=sema, temperature=0.2))
                u = r.usage_metadata
                if u:
                    g = u.prompt_token_count or 0
                    k += Kullanim(0, g, (u.total_token_count or 0) - g)
                k.saniye += time.monotonic() - t
                return r.text or "", k
            except errors.APIError as e:
                k.saniye += time.monotonic() - t
                if e.code == 429 and "PerDay" in json.dumps(e.details, default=str):
                    raise GunlukDoldu(f"{self.model}: günlük kota dolu") from e
                if bekle is None or e.code not in (429, 500, 502, 503, 504):
                    raise LLMHatasi(f"Gemini {e.code}: {e.message}") from e
                self.uyu(bekle)
        raise AssertionError("ulaşılamaz")


class Yedekli:
    """Birincisi geçici olarak düşerse sıradaki. Cevabı HANGİ modelin verdiği `son_ad`da kalır:
    eval'de iki modelin sonucu karışırsa ölçüm anlamsızlaşır."""

    def __init__(self, *modeller: LLM):
        self.modeller, self.ad, self.son_ad = modeller, modeller[0].ad, modeller[0].ad

    def adim(self, sistem, mesajlar, sema):
        hatalar = []
        for m in self.modeller:
            try:
                cevap = m.adim(sistem, mesajlar, sema)
                self.son_ad = m.ad
                return cevap
            except (LLMHatasi, GunlukDoldu) as e:
                hatalar.append(e)
        raise hatalar[0]
