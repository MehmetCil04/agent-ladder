# Bilgi / Analiz Ajanı

Belgeleri ve SQL veritabanını **MCP üzerinden** sorgulayan, cevabını **kanıtla doğrulayan** ajan.
Agentic AI yolunda 2. aşama. Python + Gemini, ajan framework'ü yok.

## Kurulum

```bash
uv sync
cp .env.example .env               # GEMINI_API_KEY; aşama 1'deki anahtar olur
uv run python -m ornek.olustur     # örnek veritabanı
```

## Kullanım

```bash
uv run bilgi "Mart 2026 net ciromuz kaç TL?"
uv run bilgi                                        # sohbet: /bellek /unut N /yeni /cik
uv run bilgi "soru" --docs ~/notlar --db ~/veri.db  # kendi verin
uv run bilgi "soru" --trace var/x.trace.jsonl       # her adımın kaydı

uv run python -m bilgi.ham_mcp     # MCP'nin içi: SDK'sız, elle JSON-RPC (kota yok)
uv run pytest                      # kota yok
uv run python -m evals.arama       # arama ölçümü (kota yok)
uv run python -m evals.run         # ajan ölçümü (tahminen 50-70 istek)
```

## Nasıl çalışır

```
            ┌────────────── ajan süreci ──────────────┐        ┌──── MCP sunucusu ────┐
 soru ────► │ bağlam ─► Gemini ─► araç isteği ────────┼─stdio─►│ search_docs (hibrit) │
            │   ▲                                     │ JSON-  │ query_sql (korumalı) │
            │   └── K1, K2... kanıt defteri ◄─────────┼─RPC───◄│ read_doc, calculate  │
            │                  │                      │        └──────────────────────┘
            │  submit_answer ─►│ 1. kapı: kod  2. kapı: hakem  ─► cevap ya da çekimser  │
            └─────────────────────────────────────────┘
```

Okuma sırası: `chunks` → `search` → `database` → `server` → `ham_mcp` → `mcp_client` → `evidence` → `context` → `memory` → `agent`.
Koda bakmadan öğrenmek için: [docs/00-ders-kitabi.md](docs/00-ders-kitabi.md). Ölçümler: [docs/02-bilgi-ajani.md](docs/02-bilgi-ajani.md).

## Sunucuyu başka istemciye bağlamak

```bash
claude mcp add bilgi -- uv run --directory "$PWD" python -m bilgi.server \
  --docs "$PWD/ornek/dokumanlar" --db "$PWD/ornek/poyraz.db"
```

(Bu komut henüz denenmedi; sunucu kendi istemcimizle ve elle JSON-RPC ile sınandı.)

## Güvenlik ve sınırlar

- SQL: salt okunur bağlantı, authorizer, 3 saniye, 50 satır. `eposta`, `telefon` gibi sütunlar **ada göre** engelli;
  kendi veritabanında başka adla duran kişisel veriyi yakalamaz (`DEFAULT_BLOCKED`).
- MCP sunucusu API anahtarını görmez; istemci yalnız izin listesindeki araçları gösterir.
- Bellek yalnız kullanıcının kendi cümlesine dayanarak yazılır. Kaydın **özeti** modelindir, dayanağını aşabilir: `/bellek` ile bak.
- Kod kapısı sayıyı ve alıntıyı denetler, **yorumu denetlemez**; sayısız bir iddiayı yalnız hakem sınar, hakem de yanılabilir.
  SQL metnindeki tırnaklı değerler (tarih filtresi gibi) kanıt sayılır.
- Seçilen sorular ve bulunan veriler Gemini'ye gider. Ücretsiz katmanda Google ürün geliştirmede kullanabilir.
