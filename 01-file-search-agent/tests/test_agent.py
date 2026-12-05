"""Döngüyü gerçek google-genai SDK'sıyla, sahte ağ üzerinden sınar."""

import json

import httpx
import pytest
from google import genai
from google.genai import types

from ajan.agent import AgentError, run_agent
from ajan.llm import GeminiLLM, LLMError
from ajan.tools import ToolContext

REPORT = {"title": "T", "summary": "S", "limitations": [],
          "findings": [{"statement": "x", "sources": [{"type": "dosya", "ref": "a.txt"}], "confidence": "yüksek"}]}


def call(name, args, **extra):
    return {"functionCall": {"name": name, "args": args, "id": f"id-{name}"}, **extra}


def reply(*parts):
    return 200, {"candidates": [{"content": {"role": "model", "parts": list(parts)}}],
                 "usageMetadata": {"totalTokenCount": 10}}


@pytest.fixture
def setup(tmp_path):
    (tmp_path / "a.txt").write_text("selam")

    def build(*script):
        script, sent, slept = list(script), [], []

        def handler(request):
            sent.append(json.loads(request.content))
            status, body = script.pop(0) if len(script) > 1 else script[0]
            return httpx.Response(status, json=body)

        client = genai.Client(api_key="test", http_options=types.HttpOptions(
            httpx_client=httpx.Client(transport=httpx.MockTransport(handler))))
        ctx = ToolContext(tmp_path, lambda url: False, httpx.Client())
        return GeminiLLM(client, "gemini-test", sleep=slept.append), ctx, sent, slept

    return build


def test_full_run_and_wire_format(setup):
    llm, ctx, sent, _ = setup(
        reply(call("read_file", {"path": "a.txt"}, thoughtSignature="c2ln")),
        reply(call("submit_report", REPORT)))
    r = run_agent("soru", llm, ctx)
    assert (r.report.title, r.requests, r.tokens) == ("T", 2, 20)
    model_turn, tool_turn = sent[1]["contents"][1:]
    assert model_turn["parts"][0]["thoughtSignature"] == "c2ln"
    fr = tool_turn["parts"][0]["functionResponse"]
    assert fr["id"] == "id-read_file" and "selam" in fr["response"]["result"]["content"]
    assert sent[0]["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
    assert len(sent[0]["tools"][0]["functionDeclarations"]) == 5


def test_model_recovers_from_rejected_report(setup):
    llm, ctx, sent, _ = setup(
        reply(call("submit_report", REPORT)),
        reply(call("read_file", {"path": "a.txt"})),
        reply(call("submit_report", REPORT)))
    assert run_agent("soru", llm, ctx).requests == 3
    assert "reddedildi" in json.dumps(sent[1], ensure_ascii=False)


def test_report_must_be_called_alone(setup):
    llm, ctx, sent, _ = setup(
        reply(call("read_file", {"path": "a.txt"}), call("submit_report", REPORT)),
        reply(call("submit_report", REPORT)))
    assert run_agent("soru", llm, ctx).requests == 2
    assert "tek başına" in json.dumps(sent[1], ensure_ascii=False)


def test_budget_forces_report_then_stops(setup):
    llm, ctx, sent, _ = setup(reply(call("list_files", {})))
    with pytest.raises(AgentError):
        run_agent("soru", llm, ctx, max_steps=2)
    forced = [s["toolConfig"]["functionCallingConfig"].get("allowedFunctionNames") for s in sent]
    assert forced == [None, None, ["submit_report"], ["submit_report"]]
    assert "aynen" in json.dumps(sent[2], ensure_ascii=False)


def test_empty_and_text_replies_do_not_crash(setup):
    llm, ctx, _, _ = setup(
        (200, {"candidates": [{"finishReason": "MALFORMED_FUNCTION_CALL"}]}),
        reply({"text": "hmm"}),
        reply(call("read_file", {"path": "a.txt"})),
        reply(call("submit_report", REPORT)))
    assert run_agent("soru", llm, ctx).requests == 4


def test_retries_rate_limit(setup):
    llm, ctx, _, slept = setup(
        (429, {"error": {"code": 429, "message": "PerMinute", "status": "RESOURCE_EXHAUSTED"}}),
        reply(call("read_file", {"path": "a.txt"})),
        reply(call("submit_report", REPORT)))
    run_agent("soru", llm, ctx)
    assert slept == [5]


def test_daily_quota_fails_fast(setup):
    llm, ctx, _, slept = setup((429, {"error": {"code": 429, "message": "q", "status": "RESOURCE_EXHAUSTED",
                               "details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProject"}]}]}}))
    with pytest.raises(LLMError, match="Günlük"):
        run_agent("soru", llm, ctx)
    assert slept == []
