"""DERS 7a - Bağlam penceresi bir ÖNBELLEKTİR. Gerçek, kanıt defterinde durur.

Her turda bütün geçmiş yeniden gönderilir: 1. turdaki 3.000 token'lık sonuç 8. turda sekizinci kez ödenir.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from google.genai import types

KEEP_LAST = 2      # son iki araç turu her zaman tam kalır
LOW_WATER = 0.6    # bütçe aşılınca %60'a in: her turda azar azar kırpmak önek önbelleğini (prompt cache) hep bozar


def estimate_tokens(value) -> int:
    """Kaba tahmin: Türkçede ~3 karakter 1 token. Karar için yeter; gerçek sayı usage_metadata'dan gelir."""
    if isinstance(value, types.Content):
        return sum(estimate_tokens(p) for p in value.parts or [])
    if isinstance(value, types.Part):
        if value.text:
            return len(value.text) // 3
        if value.function_call:
            return len(json.dumps(value.function_call.args or {}, ensure_ascii=False, default=str)) // 3
        if value.function_response:
            return len(json.dumps(value.function_response.response or {}, ensure_ascii=False, default=str)) // 3
        return 0
    return sum(estimate_tokens(v) for v in value)


def _stub(response: dict) -> dict:
    """Sonucun yerine geçen kısa not: ne olduğu ve nasıl geri alınacağı."""
    kid = response["kanit_id"]
    if "satirlar" in response:
        hint = f"SQL sonucu, {response.get('satir_sayisi')} satır, sütunlar: {response.get('sutunlar')}"
    elif "sonuclar" in response:
        hint = "belge parçaları: " + ", ".join(c["parca_id"] for c in response["sonuclar"])
    else:
        hint = "araç sonucu"
    return {"kanit_id": kid, "kisaltildi": hint, "geri_al": f"read_evidence('{kid}')"}


def compact(contents: list[types.Content], budget: int) -> tuple[list[types.Content], int]:
    """Bütçe aşıldıysa en eski araç sonuçlarını nota çevirir. (yeni liste, kısaltılan sayısı)

    Model mesajlarına dokunulmaz: içlerindeki thought_signature geri gitmeli.
    """
    total = estimate_tokens(contents)
    if total <= budget:
        return contents, 0
    tool_turns = [i for i, c in enumerate(contents) if any(p.function_response for p in c.parts or [])]
    out, count = list(contents), 0
    for i in tool_turns[:-KEEP_LAST]:
        parts = []
        for part in out[i].parts:
            fr = part.function_response
            data = fr.response if fr else None
            if not data or "kanit_id" not in data or "kisaltildi" in data:
                parts.append(part)
                continue
            new = types.Part(function_response=types.FunctionResponse(id=fr.id, name=fr.name, response=_stub(data)))
            saved = estimate_tokens(part) - estimate_tokens(new)
            if saved <= 0:
                parts.append(part)
                continue
            total, count = total - saved, count + 1
            parts.append(new)
        out[i] = types.Content(role=out[i].role, parts=parts)
        if total <= budget * LOW_WATER:
            break
    return out, count


@dataclass
class Session:
    """Kısa süreli bellek: yalnız bu sohbet. Araç trafiği girmez; soru ve doğrulanmış cevap girer."""
    max_turns: int = 6
    keep_turns: int = 3
    summary: str = ""
    turns: list[tuple[str, str]] = field(default_factory=list)

    def render(self) -> str:
        parts = []
        if self.summary:
            parts.append(f"Önceki konuşmanın özeti:\n{self.summary}")
        parts += [f"Kullanıcı: {q}\nSen: {a}" for q, a in self.turns]
        return "\n\n".join(parts)

    async def add(self, question: str, answer: str, summarize: Callable[[str], Awaitable[str]]) -> bool:
        """Sohbet uzadıysa eski turları özete indirir. Özet başarısızsa veri kaybetmez, sonra yine dener."""
        self.turns.append((question, answer))
        if len(self.turns) <= self.max_turns:
            return False
        old = self.turns[:-self.keep_turns]
        text = (f"Eski özet: {self.summary}\n\n" if self.summary else "") + "\n\n".join(f"K: {q}\nA: {a}" for q, a in old)
        self.summary = await summarize(text)
        self.turns = self.turns[-self.keep_turns:]
        return True
