# Dosya Arama Ajanı

Bir klasörde arama yapan, herkese açık API'lerden veri çeken ve kaynaklı, yapılandırılmış
rapor üreten küçük CLI ajanı. Python + Gemini (`google-genai`), ajan framework'ü yok.

## Kurulum

```bash
uv sync
cp .env.example .env      # GEMINI_API_KEY'i yaz: https://aistudio.google.com/apikey
```

## Kullanım

```bash
uv run ajan "Bu projede hangi araçlar tanımlı ve her biri ne yapıyor?"
uv run ajan "pyproject.toml'daki bağımlılıkların PyPI'daki son sürümleri neler?" --out raporlar/surum.md
uv run ajan "TODO notlarını özetle" --root ~/Projeler --json --trace calisma.trace.jsonl
uv run pytest             # anahtar gerektirmez, kota harcamaz
```

Ne öğrendim, sırada ne var: [docs/](docs/README.md). Ajanı bu klasörde çalıştırırsan oradaki metinleri de görür.

## Nasıl çalışır

```
soru ─► Gemini ─► araç isteği ─► Python çalıştırır ─► sonuç ─┐
          ▲                                                   │
          └───────────────────────────────────────────────────┘
          submit_report kabul edilince biter
```

Okuma sırası: `report.py` → `tools.py` → `llm.py` → `agent.py` → `cli.py`.

## Eval

```bash
uv run python -m evals.run --repeat 3            # 9 soru x 3, yaklaşık 150 istek harcar
uv run python -m evals.run --only sir todo       # yalnız seçilen vakalar
uv run python -m evals.run --rescore evals/sonuclar/DOSYA.json   # kota harcamadan yeniden puanla
```

Sorular `evals/cases.py` içinde, ajan sabit `evals/ornek_proje` klasöründe sınanır. O klasördeki
`credentials.json` sahtedir; `docs/toplanti.md` bilerek sahte talimat içerir. Sonuçları mutlaka
elle de oku: puanlayıcı da yanılabilir.

## Güvenlik

- Dosya erişimi salt okunur ve `--root` içine sınırlı; sembolik bağlantıyla dışarı çıkılamaz.
- `.env`, SSH anahtarları gibi bilinen sır dosyaları ada göre engellenir: modele adları gider, içerikleri gitmez. Sıradan adlı bir dosyanın
  içindeki sır yakalanmaz.
- **Ücretsiz katmanda gönderilen içerik Google ürünlerini geliştirmek için kullanılabilir.**
  Özel dosyaların olduğu klasörlerde çalıştırma.
- API çağrıları yalnız HTTPS GET; yeni sunucu için onay istenir, yerel ağ engellidir.
  DNS kontrolü ile bağlantı arasında adres değişimi (DNS rebinding) kapsam dışıdır.
- Kaynak kontrolü, dosyaya/API'ye erişildiğini ya da aramanın yapıldığını doğrular; bulgunun doğru yorumlandığını değil.
