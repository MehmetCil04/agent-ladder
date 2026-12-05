"""MCP'nin içi: SDK'sız istemci. Sunucuyla elle JSON-RPC konuşur, giden gelen her satırı basar.

    uv run python -m bilgi.ham_mcp

MCP sihir değil: bir alt süreç, satır satır JSON. SDK'nın yaptığı da bu (artı hata, zaman aşımı, sürüm uyumu).
"""

import json
import subprocess
import sys
from pathlib import Path

ORNEK = Path(__file__).parent.parent / "ornek"


def main() -> None:
    proc = subprocess.Popen(
        [sys.executable, "-m", "bilgi.server", "--docs", str(ORNEK / "dokumanlar"), "--db", str(ORNEK / "poyraz.db"), "--no-vector"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", cwd=ORNEK.parent)

    def send(message: dict) -> None:
        line = json.dumps(message, ensure_ascii=False)
        print(f"\n--> {line}")
        proc.stdin.write(line + "\n")
        proc.stdin.flush()

    def request(id: int, method: str, params: dict) -> dict:
        send({"jsonrpc": "2.0", "id": id, "method": method, "params": params})
        while line := proc.stdout.readline():
            message = json.loads(line)
            if message.get("id") == id:  # araya bildirim girebilir
                print(f"<-- {line[:700].rstrip()}{'…' if len(line) > 700 else ''}")
                return message
        raise RuntimeError("sunucu kapandı")

    try:
        # 1) El sıkışma: sürüm ve yetenek pazarlığı
        request(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                  "clientInfo": {"name": "ham-istemci", "version": "0"}})
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})  # id yok = cevap beklenmez
        # 2) Keşif: hangi araçlar var?
        tools = request(2, "tools/list", {})["result"]["tools"]
        print("\nAraçlar:", [t["name"] for t in tools])
        # 3) Çağrı
        request(3, "tools/call", {"name": "query_sql", "arguments": {"sql": "SELECT durum, COUNT(*) FROM siparisler GROUP BY 1"}})
        # 4) Araç hatası protokol hatası değildir: isError=true olan normal bir cevaptır, model okuyup düzeltir
        request(4, "tools/call", {"name": "query_sql", "arguments": {"sql": "SELECT eposta FROM musteriler"}})
    finally:
        proc.stdin.close()
        proc.wait(timeout=10)


if __name__ == "__main__":
    main()
