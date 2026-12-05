"""DERS 4 - Ajan döngüsü. Projenin kalbi bu dosya.

    sohbet robotu:  soru -> model -> cevap
    ajan:           soru -> model -> araç -> sonuç -> model -> araç -> ... -> rapor

Fark: bir sonraki adıma MODEL karar verir, ama döngüye, bütçeye ve izinlere BİZ.
Modelin hafızası yoktur; "hafıza" her turda baştan gönderdiğimiz `contents` listesidir.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from google.genai import types
from pydantic import ValidationError

from .report import Report
from .tools import TOOLS, ToolContext, ToolError

FORCED_TRIES = 2  # araştırma bütçesi bitince rapor için verilen ek haklar


class AgentError(Exception):
    pass


class LLM(Protocol):
    def generate(self, contents: list[types.Content], force_report: bool) -> types.GenerateContentResponse: ...


@dataclass
class RunResult:
    report: Report
    requests: int
    tokens: int


def execute(ctx: ToolContext, name: str, args: dict[str, Any]) -> dict:
    """Tek bir araç çağrısı. Beklenen hatalar çökertmez, modele bilgi olarak döner.

    Böylece model kendini düzeltebilir: hatayı görür, argümanı değiştirir, tekrar dener.
    """
    tool = TOOLS.get(name)
    if tool is None:
        return {"error": f"'{name}' diye bir araç yok. Var olanlar: {list(TOOLS)}"}
    try:
        return {"result": tool.run(ctx, tool.args.model_validate(args))}
    except ValidationError as e:
        problems = [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]
        return {"error": f"Geçersiz argüman: {problems}"}
    except ToolError as e:
        return {"error": str(e)}
    except (OSError, ValueError) as e:
        return {"error": f"Araç çalışamadı: {type(e).__name__}"}


def run_agent(question: str, llm: LLM, ctx: ToolContext, max_steps: int = 10,
              on_event: Callable[[str, dict], None] = lambda kind, data: None) -> RunResult:
    contents = [types.Content(role="user", parts=[types.Part(text=question)])]
    done_calls: set[str] = set()
    tokens = 0

    for step in range(1, max_steps + FORCED_TRIES + 1):
        # 1) DÜŞÜN: tüm geçmişi gönder, modelin kararını al.
        response = llm.generate(contents, force_report=step > max_steps)
        tokens += (response.usage_metadata.total_token_count or 0) if response.usage_metadata else 0
        content = response.candidates[0].content if response.candidates else None
        if content is None or not content.parts:
            on_event("empty", {"step": step})
            contents.append(types.Content(role="user", parts=[types.Part(text="Geçerli bir araç çağrısı yap.")]))
            continue

        # Cevabı OLDUĞU GİBİ geçmişe ekle. İçindeki thought_signature'ı Gemini geri bekler;
        # mesajı elle yeniden kurarsak kaybolur.
        contents.append(content)
        calls = [p.function_call for p in content.parts if p.function_call]
        if not calls:
            contents.append(types.Content(role="user", parts=[types.Part(text="Araçla devam et ya da submit_report çağır.")]))
            continue

        # 2) YAP: istenen araçları çalıştır.
        replies = []
        for call in calls:
            name, args = call.name or "", dict(call.args or {})
            key = json.dumps([name, args], sort_keys=True, ensure_ascii=False)
            if name == "submit_report" and len(calls) > 1:
                outcome = {"error": "submit_report tek başına çağrılmalı; önce diğer sonuçları gör."}
            elif name != "submit_report" and key in done_calls:
                outcome = {"error": "Bu çağrıyı aynen yaptın; sonucu yukarıda. Farklı bir şey dene."}
            else:
                outcome = execute(ctx, name, args)
                done_calls.add(key)
            on_event("tool", {"step": step, "name": name, "args": args, "outcome": outcome})
            # id: aynı turda birden çok çağrı varsa hangi sonucun hangisine ait olduğu.
            replies.append(types.Part(function_response=types.FunctionResponse(
                id=call.id, name=name, response=outcome)))

        # 3) BİTTİ Mİ? Evetse çık; değilse sonuçları geçmişe ekle, başa dön.
        if ctx.report is not None:
            return RunResult(ctx.report, requests=step, tokens=tokens)
        contents.append(types.Content(role="user", parts=replies))

    raise AgentError(f"Ajan {max_steps} adımda geçerli bir rapor üretemedi. --max-steps değerini artır ya da soruyu daralt.")
