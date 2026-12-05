"""DERS 5 - MCP istemcisi: sunucuyu alt süreç olarak başlatır, araçlarını ajana tanıtır.

Ajan sunucunun Python'da yazıldığını bile bilmez; yalnız araç adlarını ve şemalarını görür.
Sunucuya körü körüne güvenmez: izin listesi dışındaki araç modele hiç gösterilmez.
"""

import inspect
import json
import sys
from contextlib import AsyncExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp import Client, MCPError, StdioServerParameters

ALLOWED_TOOLS = frozenset({"search_docs", "read_doc", "query_sql", "calculate"})


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    schema: dict[str, Any]


def stdio_server(docs: Path, db: Path, vector: bool = True) -> StdioServerParameters:
    # env verilmez: SDK yalnız PATH/HOME gibi güvenli değişkenleri geçirir. GEMINI_API_KEY sunucuya GİTMEZ.
    args = ["-m", "bilgi.server", "--docs", str(docs.resolve()), "--db", str(db.resolve())]
    return StdioServerParameters(command=sys.executable, args=args + ([] if vector else ["--no-vector"]),
                                 cwd=Path(__file__).parent.parent)


class KnowledgeClient:
    """server: StdioServerParameters (gerçek) ya da MCPServer nesnesi (testte, aynı süreçte)."""

    def __init__(self, server: Any, allowed: frozenset[str] = ALLOWED_TOOLS):
        self._client, self._allowed, self._stack = Client(server, read_timeout_seconds=60), allowed, AsyncExitStack()
        self.tools: list[ToolSpec] = []
        self.catalog: dict[str, Any] = {}

    async def __aenter__(self) -> "KnowledgeClient":
        await self._stack.enter_async_context(self._client)
        listed = await self._client.list_tools()
        # cleandoc: docstring girintisi de token'dır.
        self.tools = [ToolSpec(t.name, inspect.cleandoc(t.description or ""), t.input_schema)
                      for t in listed.tools if t.name in self._allowed]
        resource = await self._client.read_resource("katalog://ozet")
        self.catalog = json.loads(resource.contents[0].text)
        return self

    async def __aexit__(self, *exc) -> None:
        await self._stack.__aexit__(*exc)

    async def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Araç hatası istisna değil, modele dönecek {'error': ...} olur."""
        if name not in {t.name for t in self.tools}:
            return {"error": f"'{name}' diye bir araç yok. Var olanlar: {[t.name for t in self.tools]}"}
        try:
            result = await self._client.call_tool(name, args)
        except MCPError as e:
            return {"error": f"MCP hatası: {e}"}
        text = "\n".join(c.text for c in result.content if c.type == "text")
        if result.is_error:
            return {"error": text.removeprefix(f"Error executing tool {name}: ")}
        # Sunucu aynı sonucu iki biçimde yollar (metin + yapı). İkisini de modele vermek token'ı katlar.
        return result.structured_content if result.structured_content is not None else {"metin": text}
