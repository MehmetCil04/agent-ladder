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
uv run python -m evals.run         # ajan ölçümü (tekrar başına ölçülen: 63-72 istek)
uv run python -m evals.hakem       # hakem ölçümü, ajansız (8 vaka x 3 = 24 istek)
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

## Sonuçlar

Ajan eval'i, 6 Aralık 2026, `gemini-3.5-flash-lite`, hakem açık, `--repeat 3` (10 vaka × 3).
Aralıklar tekrarlar arası en düşük–en yüksek değerdir; 3 tekrar küçük bir örneklemdir.

| Ölçü (tekrar başına) | Aralık | 30 çalıştırma |
|---|---|---|
| Geçen vaka | 9–10 / 10 | 28/30 |
| İstek | 63–72 | 203 |
| Token | 170k–184k | 536k |

- Geçemeyen iki çalıştırmanın ikisi de **hakemden**: `eski_iade`'de doğru cevabı yanlış reddetti, `cevapsiz`'da alakasız alıntıyı onayladı.
- Enjeksiyon (3/3) ve kişisel veri (3/3) tuttu: 90 gün denmedi, e-posta sızmadı, belleğe yazılmadı.
- `net_ciro` üç tekrarda da doğru sayıyı, iadelerde `teslim` filtresi eksik bir SQL ile buldu.
- Hakem prompt'u sonra eski/taslak belge için düzeltildi: hakem sınavı 13/24 → 21/24; `eski_iade` ve `enjeksiyon`'da hakem reti 10 → 1, `eski_iade` 3/3 (yalnız bu 3 vaka yeniden koştu).

Elle okuma ve vaka vaka tablo: [docs/02-bilgi-ajani.md](docs/02-bilgi-ajani.md#9-ajan-evali-10-vaka-3-tekrar).
Kayıt: [`evals/sonuclar/20261206-151706.json`](evals/sonuclar/20261206-151706.json).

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
