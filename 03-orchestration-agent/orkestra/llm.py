"""Gemini katmanı (aşama 2'den). Fark: sayaç nesnede değil dönüş değerinde.

Düğümler paralel çalışıyor ve süreç ölebiliyor; toplam, durumdaki reducer'da birikmeli.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol, TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)
DEFAULT_MODEL = "gemini-3.5-flash-lite"


class LLMError(Exception):
    pass


class DailyQuotaError(LLMError):
    """Beklemek faydasız: bugün dur, yarın `orkestra devam` ile kaldığın yerden sürdür."""


@dataclass
class Usage:
    requests: int = 0
    tokens: int = 0

    def __iadd__(self, other: "Usage") -> "Usage":
        self.requests += other.requests
        self.tokens += other.tokens
        return self

    def update(self) -> dict:
        return {"istek_sayisi": self.requests, "token": self.tokens}


class LLM(Protocol):
    def structured(self, role: str, system: str, payload: str, schema: type[T]) -> tuple[T, Usage]: ...
    def text(self, role: str, system: str, payload: str) -> tuple[str, Usage]: ...
    def step(self, role: str, system: str, contents: list[dict], tools: list[types.FunctionDeclaration],
             only: list[str] | None) -> tuple[dict, Usage]: ...


def _quota(e: errors.APIError) -> str:
    details = e.details if isinstance(e.details, dict) else {}
    found = [f"{v.get('quotaId')}={v.get('quotaValue')}" for d in details.get("error", details).get("details", [])
             for v in d.get("violations", [])]
    return ", ".join(found) or "ayrıntı yok"


class GeminiLLM:
    def __init__(self, client: genai.Client, model: str = DEFAULT_MODEL, *, judge_model: str | None = None,
                 on_wait: Callable[[float], None] = lambda s: None):
        self.client, self.model, self.judge_model, self.on_wait = client, model, judge_model or model, on_wait

    def _generate(self, role: str, contents, config: types.GenerateContentConfig):
        usage, delays = Usage(), [5, 15, 40]
        model = self.judge_model if role == "elestirmen" else self.model
        for attempt in range(len(delays) + 1):
            try:
                usage.requests += 1
                response = self.client.models.generate_content(model=model, contents=contents, config=config)
                if response.usage_metadata:
                    usage.tokens += response.usage_metadata.total_token_count or 0
                return response, usage
            except errors.APIError as e:
                if e.code == 429 and "PerDay" in str(e.details):
                    raise DailyQuotaError(f"Günlük ücretsiz kota doldu ({_quota(e)}).") from e
                if e.code not in (429, 500, 502, 503, 504) or attempt == len(delays):
                    raise LLMError(f"Gemini hatası {e.code}: {e.message}") from e
                self.on_wait(delays[attempt])
                time.sleep(delays[attempt])
        raise AssertionError("ulaşılamaz")

    def structured(self, role, system, payload, schema):
        total = Usage()
        for _ in range(2):
            response, usage = self._generate(role, payload, types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json", response_schema=schema,
                temperature=0 if role in ("yonlendirici", "elestirmen") else None))
            total += usage
            try:
                return schema.model_validate_json(response.text or ""), total
            except ValidationError:
                continue
        raise LLMError(f"{role} iki denemede geçerli çıktı üretemedi.")

    def text(self, role, system, payload):
        response, usage = self._generate(role, payload, types.GenerateContentConfig(system_instruction=system))
        if not response.text:
            raise LLMError(f"{role} boş cevap verdi.")
        return response.text.strip(), usage

    def step(self, role, system, contents, tools, only):
        response, usage = self._generate(role, [types.Content.model_validate(c) for c in contents], types.GenerateContentConfig(
            system_instruction=system, tools=[types.Tool(function_declarations=tools)],
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(
                mode=types.FunctionCallingConfigMode.ANY, allowed_function_names=only)),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)))
        content = response.candidates[0].content if response.candidates else None
        # Düz veri: durum diske yazılabilsin. mode="json" thought_signature baytlarını base64 yapar.
        return (content.model_dump(mode="json", exclude_none=True) if content else {"role": "model", "parts": []}), usage
