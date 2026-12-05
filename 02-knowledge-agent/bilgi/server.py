"""DERS 4 - MCP sunucusu: araçları herhangi bir istemciye açan bağımsız süreç.

Ajanı tanımaz, model bilmez, API anahtarı görmez. Aynı sunucu Claude Code'a da bağlanır (README).
stdio taşımasında stdout PROTOKOLÜNDÜR: buraya print() yazmak bağlantıyı bozar, loglar stderr'e gider.

Araç açıklaması bir prompt'tur. İyi açıklama üç soruyu yanıtlar: ne yapar, ne zaman kullanılMAZ, ne döner?
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from .calc import CalcError, calculate as run_calc
from .chunks import Chunk, load_chunks
from .database import MAX_ROWS, Database, QueryError
from .search import Embedder, Index, LocalEmbedder

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


def _chunk_view(c: Chunk) -> dict[str, Any]:
    return {"parca_id": c.id, "baslik": c.title, "durum": c.status, "tarih": c.date, "metin": c.text}


def build_server(docs: Path, db_path: Path, embedder: Embedder | None) -> MCPServer:
    chunks = load_chunks(docs)
    index, database = Index(chunks, embedder), Database(db_path)
    mcp = MCPServer("bilgi-sunucusu", log_level="WARNING",
                    instructions="Şirket belgelerinde hibrit arama ve salt okunur SQL.")

    @mcp.tool(annotations=READ_ONLY)
    def search_docs(
        query: Annotated[str, Field(min_length=2, max_length=300, description="Aranan konu, tam cümle ya da anahtar kelimeler")],
        limit: Annotated[int, Field(ge=1, le=8)] = 4,
    ) -> dict[str, Any]:
        """Politika, kural ve TANIM belgelerinde anlam + kelime araması yapar.

        Kullan: "kural ne", "nasıl tanımlanıyor", "kaç gün" gibi sorularda; ayrıca SQL'den ÖNCE ciro gibi terimlerin tanımı için.
        Kullanma: sayım, toplam, sıralama gibi veri soruları için (query_sql).
        Döner: ilgili parçalar. 'durum' alanına bak: 'yürürlükten kalktı' ve 'taslak' güncel kural değildir.
        'benzerlik' düşük olsa da sonuç döner; sonuç gelmesi cevabın orada olduğu anlamına gelmez.
        """
        hits = index.search(query, limit)
        return {"sonuclar": [_chunk_view(h.chunk) | {"benzerlik": round(h.similarity, 2) if h.similarity is not None else None}
                             for h in hits]}

    @mcp.tool(annotations=READ_ONLY)
    def read_doc(
        doc: Annotated[str, Field(description="Belge adı: parca_id'nin # öncesi, ör. 'iade-politikasi'")],
    ) -> dict[str, Any]:
        """Bir belgenin bütün bölümlerini verir.

        Kullan: search_docs doğru belgeyi buldu ama parça yetmediyse.
        Kullanma: konuyu ararken; belgeleri sırayla okumak pahalıdır.
        """
        found = [c for c in chunks if c.id.split("#")[0] == doc]
        if not found:
            raise ToolError(f"'{doc}' yok. Belgeler: {sorted({c.id.split('#')[0] for c in chunks})}")
        kept, size = [], 0
        for c in found:
            size += len(c.text)
            if size > 6000:
                break
            kept.append(_chunk_view(c))
        return {"sonuclar": kept, "eksik_bolum": len(found) - len(kept)}

    @mcp.tool(annotations=READ_ONLY)
    def query_sql(
        sql: Annotated[str, Field(min_length=6, max_length=2000, description="Tek bir SQLite SELECT ya da WITH sorgusu")],
    ) -> dict[str, Any]:
        """Veritabanında tek bir salt okunur SQLite sorgusu çalıştırır.

        Kullan: sayım, toplam, ortalama, sıralama, oran. Hesabı SQL'de bitir; ham satır çekip kafadan toplama.
        Kullanma: tanım ve kural soruları için (search_docs). 'engelli' sütunlar okunamaz.
        Döner: sutunlar, satirlar (en çok 50), kesildi. Boş sonuç hata değildir ama filtre değerini kontrol et.
        """
        try:
            r = database.query(sql)
        except QueryError as e:
            raise ToolError(str(e)) from e
        return {"sutunlar": r.columns, "satirlar": r.rows, "satir_sayisi": len(r.rows),
                "kesildi": r.truncated, "tablolar": r.tables,
                **({"not": f"İlk {MAX_ROWS} satır; tamamı için SQL'de grupla."} if r.truncated else {})}

    @mcp.tool(annotations=READ_ONLY)
    def calculate(
        expression: Annotated[str, Field(description="Ör. (12345.5 - 1200) / 100")],
    ) -> dict[str, Any]:
        """Dört işlem yapar. Kanıtlardaki sayılar arasında fark, oran, birim çevirme gerekirse kullan.

        Kullanma: SQL'de yapılabilecek hesap için. İfadedeki her sayı daha önce gördüğün bir kanıttan gelmeli.
        """
        try:
            value, operands = run_calc(expression)
        except CalcError as e:
            raise ToolError(str(e)) from e
        return {"ifade": expression, "sonuc": value, "sayilar": operands}

    # Resource: her soruda gerekli, küçük ve sabit bilgi. Model istemez, UYGULAMA baştan bağlama koyar.
    @mcp.resource("katalog://ozet", mime_type="application/json")
    def catalog() -> str:
        """Belge listesi ve veritabanı şeması."""
        docs_list = {c.id.split("#")[0]: {"baslik": c.title.split(" > ")[0], "durum": c.status, "tarih": c.date} for c in chunks}
        return json.dumps({"belgeler": docs_list, "veritabani": database.schema()}, ensure_ascii=False)

    return mcp


def main() -> None:
    p = argparse.ArgumentParser(prog="bilgi-sunucusu")
    p.add_argument("--docs", type=Path, required=True)
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--no-vector", action="store_true", help="Yalnız anahtar kelime araması (model indirmez)")
    args = p.parse_args()
    if not args.docs.is_dir() or not args.db.is_file():
        print(f"Klasör ya da veritabanı yok: {args.docs}, {args.db}", file=sys.stderr)
        raise SystemExit(2)
    build_server(args.docs, args.db, None if args.no_vector else LocalEmbedder()).run("stdio")


if __name__ == "__main__":
    main()
