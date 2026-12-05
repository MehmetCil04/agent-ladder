# Orkestra

Araştıran → taslak yazan → kendi çıktısını **eleştirip düzelten** → yayından önce **insana soran** çok adımlı ajan.
Agentic AI yolunda 3. aşama. Python + LangGraph + Gemini. ([1: dosya ajanı](../01-file-search-agent), [2: bilgi ajanı](../02-knowledge-agent))

## Kurulum

```bash
uv sync
cp .env.example .env     # GEMINI_API_KEY; aşama 1 ve 2'deki anahtar olur
```

## Kullanım

```bash
uv run python -m orkestra.ham_graf          # LangGraph'ın içi, kütüphanesiz (kota yok). Buradan başla
uv run orkestra baslat "LLM'lerde öz-eleştiri işe yarıyor mu?"   # canlı akış 42 istek harcadı; günlük kota 500
uv run orkestra liste                       # onay bekleyen, yarıda kalan, biten akışlar
uv run orkestra karar ID                    # taslağı oku: onayla / düzelt / araştır / reddet
uv run orkestra devam ID                    # çökme ya da kota sonrası kaldığı yerden
uv run orkestra gecmis ID                   # kayıt noktaları
uv run orkestra catal ID 5 --not "daha kısa" # geçmişe dön, yeni dal aç
uv run orkestra --sabit baslat "..."        # internet yerine ornek/ (uydurma Derinsu dünyası)
uv run orkestra --hakem-model MODEL --elestirisiz baslat "..."   # seçenekler komuttan ÖNCE gelir

uv run pytest                               # kota yok, ağ yok
uv run python -m evals.elestirmen           # eleştirmenin sınavı (10 istek)
uv run python -m evals.run                  # uçtan uca (~80 istek, 6 vaka)
```

## Nasıl çalışır

Akışın tamamı tek dosyada: [graph.py](orkestra/graph.py). Çizim ve dersler: [docs/01-ders-kitabi.md](docs/01-ders-kitabi.md).
Ölçümler: [docs/02-orkestrasyon.md](docs/02-orkestrasyon.md).

Okuma sırası: `ham_graf` → `state` → `graph` → `nodes` → `worker` → `checks` → `publish` → `sources` → `llm` → `cli`.

| Kavram | Nerede |
|---|---|
| Workflow / ajan ayrımı | `graph.py` (sabit kenarlar) / `worker.py` (serbest döngü) |
| Router, Supervisor/Worker, Reflection | `nodes.py` |
| Checkpoint, devam, geçmişe dönüş | `graph.py`, `cli.py`, `var/kayit.db` |
| İnsan onayı | `nodes.py` → `onay` |
| Idempotent yan etki | `publish.py` → `yayin/` |

## Güvenlik ve sınırlar

- Yayına giden tek yol insan onayı; onay görülen metnin özetini taşır. Yayın = `yayin/` klasörüne dosya.
- İşçiler yalnız Wikipedia ve arXiv'e gider, adresi kod kurar. **Arama metni dışarı çıkar**: isteğe özel bilgi yazma.
- Alıntı kapısı cümlenin sayfada **geçtiğini** kanıtlar, **doğru olduğunu** değil. Yalan söyleyen sayfaya karşı son savunma insandır.
- Kod kapısı yalnız rakamla yazılan sayıları görür ("yüzde kırk" geçer).
- İstek, notlar ve taslaklar Gemini'ye gider; ücretsiz katmanda Google ürün geliştirmede kullanabilir. `var/` içindeki kayıt ve izler tam metin içerir.
- Aynı akışı iki terminalde birden sürdürme: kilit yok (çift yayın olmaz ama istek boşa gider).
