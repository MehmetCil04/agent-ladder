"""DERS 8 - İzleme (tracing). OpenTelemetry: satıcıya bağlı olmayan standart.

Her koşu bir ağaç: kosu -> (llm, arac) -> ... Dosyaya her zaman yazılır (var/iz/). KANIT_OTLP verilirse
aynı izler bir arayüze (örn. Phoenix) de gider. İz RAPORUN TAM METNİNİ içerir; özel raporlarda buna dikkat.
"""

import json
import os
import threading
import time

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter, SpanExportResult

from .vakalar import KOK


class DosyaYazici(SpanExporter):
    def __init__(self, yol):
        self.yol, self.kilit = yol, threading.Lock()
        yol.parent.mkdir(parents=True, exist_ok=True)

    def export(self, spans):
        with self.kilit, open(self.yol, "a") as f:
            for s in spans:
                f.write(json.dumps({
                    "iz": f"{s.context.trace_id:032x}", "id": f"{s.context.span_id:016x}",
                    "ust": f"{s.parent.span_id:016x}" if s.parent else None, "ad": s.name,
                    "ms": round((s.end_time - s.start_time) / 1e6, 1), "bas": s.start_time, "durum": s.status.status_code.name,
                    "nitelik": dict(s.attributes)}, ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS


def baslat(dosya=None, otlp: str | None = None):
    sp = TracerProvider(resource=Resource.create({"service.name": "kanit", "openinference.project.name": "kanit"}))
    sp.add_span_processor(SimpleSpanProcessor(DosyaYazici(dosya or KOK / "var/iz" / f"{time.strftime('%Y%m%d-%H%M%S')}.jsonl")))
    otlp = otlp or os.environ.get("KANIT_OTLP")
    if otlp:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        sp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp)))
    return sp


def llm_nitelik(model: str, kul, mesajlar, ham) -> dict:
    """OTel gen_ai.* adları + Phoenix'in (OpenInference) okuduğu adlar."""
    return {"openinference.span.kind": "LLM", "gen_ai.request.model": model, "llm.model_name": model,
            "gen_ai.usage.input_tokens": kul.girdi, "gen_ai.usage.output_tokens": kul.cikti,
            "llm.token_count.prompt": kul.girdi, "llm.token_count.completion": kul.cikti,
            "llm.token_count.total": kul.girdi + kul.cikti, "kanit.istek": kul.istek,
            "input.value": mesajlar[-1]["content"], "output.value": ham}
