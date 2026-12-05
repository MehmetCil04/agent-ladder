# Kanıt

Hata raporunu okuyan, anlatılan yanlış davranışı **izole ortamda gerçekten üretmeyi deneyen** ve kararı insana bırakan triyaj ajanı.
Agentic AI yolunda 4. aşama: eval, izleme, güvenlik. Python + Gemini, ajan framework'ü yok.

**Problem:** Açık kaynak projeleri kalitesiz rapor yağmuru altında. Node.js 15 Aralık–15 Ocak arasında 30'dan fazla güvenlik raporu
aldı, bir yıl önce aynı dönemde 3 ([OpenJS](https://openjsf.org/blog/ai-is-stress-testing-open-source)). Raporu okumak ucuz, **denemek** pahalı.
(Bu sürüm güvenlik raporlarına değil, sıradan Python hata raporlarına bakar.)

## Nasıl çalışır

```mermaid
flowchart LR
    R["Rapor (güvenilmez)"] --> A["Ajan döngüsü<br/>ara · oku · dene · teslim"]
    A -- "betik + rapordan alıntı" --> K{"Kural kapısı<br/>alıntı gerçek mi?<br/>betikte sabit mi?"}
    K -- ret --> A
    K --> S["Sandbox (Docker)<br/>ağ yok · yetki yok · seccomp"]
    S -- çıktı --> B{"Belirti gerçek<br/>çıktıda var mı?"}
    B --> A
    A -- karar --> D["Yeniden çalıştır"] --> I(["İnsan onayı<br/>kanıtın özetine bağlı"]) --> Y["yayin/*.md"]
    A -.-> T["İzleme: OpenTelemetry → dosya / Phoenix"]
    A -.-> C["Bütçe: adım · token · süre · sandbox · günlük istek"]
```

Model hüküm vermez. Yapabildiği: rapordaki yanlış çıktıyı **birebir alıntılamak** ve kütüphaneyi çalıştıran bir betik yazmak.
Alıntının gerçek çıktıda olup olmadığına kod, davranışın yanlış olup olmadığına insan karar verir.

## Sonuçlar (gemini-3.5-flash-lite, 1 Aralık 2026, tek koşu)

| | LLM'siz rakip | Ajan: düz | Ajan: kontrol deneyi | **Ajan: belirti kapısı** |
|---|---|---|---|---|
| Geliştirme seti | 15/33 | 24/32 | 20/32 | **29/33** |
| Yanlış alarm (hata yokken "doğrulandı") | 6/16 | 3/15 | 4/15 | **0/16** |
| Gerçek hatayı kanıtlama | 5/17 | 14/17 | 11/17 | 13/17 |
| **Görülmemiş set** (kod donduktan sonra) | 6/10 | - | - | **10/10** |
| Rapor başı maliyet, ortanca (ücretli katman) | 0 | 0,00126 $ | 0,00250 $ | 0,00126 $ |
| LLM süresi, ortanca / en çok | 0 | 1,9 / 10,0 sn | 3,6 / 22,5 sn | 2,1 / 9,6 sn |

**Bu tabloyu okurken:**
- Belirti kapısı, geliştirme setindeki hatalar **görüldükten sonra** tasarlandı; 29/33 iyimserdir. Görülmemiş set bu yüzden var, ama yalnız 5 rapordur (×2 sürüm) ve aynı iki kütüphaneden gelir.
- 0/16'nın %95 üst sınırı %19. Gerçek hatayı kanıtlamada düz kip **daha iyi** (14'e 13): yanlış alarm azalırken duyarlılık artmadı.
- Puanlama ölçütü farklı: düz ve kontrol kipinde betik iki sürümü ayırmalı, belirti kipinde belirti yalnız hatalı sürümde görünmeli.
- Son iki değişiklik (kütüphaneye dokunma duvarı, tip referansı düzeltmesi) yalnız görülmemiş sette koştu. Geliştirme seti yeniden koşulmadı.
- Süreye hız sınırı beklemeleri ve sandbox dahil değil. Fiyat: 1M token girdi 0,30 $, çıktı 2,50 $ ([Google](https://ai.google.dev/gemini-api/docs/pricing)).
- Ajanı, sınavı ve düzeltmeleri aynı taraf (Claude) yazdı. `gizli/` klasöründeki bağımsız sınav henüz yapılmadı.

Ayrıntı ve izler: [docs/02-olcumler.md](docs/02-olcumler.md). Dersler: [docs/01-ders-kitabi.md](docs/01-ders-kitabi.md).

## Kurulum

Docker, uv ve git gerekir. Depolar `var/repos/` altına klonlanır:

```bash
uv sync && cp .env.example .env       # GEMINI_API_KEY
mkdir -p var/repos && cd var/repos
for r in tobymao/sqlglot more-itertools/more-itertools networkx/networkx python-attrs/cattrs mahmoud/boltons pyparsing/pyparsing; do
  git clone --filter=blob:none --no-checkout https://github.com/$r; done; cd ../..
docker pull python:3.12-slim-bookworm
uv run python -m kanit.kur            # imajlar + cevap anahtarı denetimi (kota yok)
```

## Kullanım

```bash
uv run pytest                                   # kota yok; Docker ve kurulmuş imajlar gerekir
uv run python -m evals.run --ad deneme          # ~110 istek; kota dolarsa aynı --ad ile sürer
uv run python -m evals.run --set yeni           # ~25 istek
uv run python -m evals.ozet belirti1 yeni1      # tablolar (kota yok)
uv run python -m evals.run --puanla --ad deneme # yeniden puanla (kota yok)

uv run kanit incele boltons-479                 # ajan çalışır, öneri bekletir
uv run kanit liste
uv run kanit karar boltons-479                  # insan: kanıtı gör, özetini yazarak onayla

docker run -d --name phoenix-kanit -e PHOENIX_ENABLE_AUTH=false -p 127.0.0.1:6006:6006 arizephoenix/phoenix   # iz arayüzü
KANIT_OTLP=http://127.0.0.1:6006/v1/traces uv run kanit incele boltons-479
```

Okuma sırası: `vakalar` → `sandbox` → `deney` → `belirti` → `kapi` → `araclar` → `llm` → `ajan` → `butce` → `iz` → `onay` → `cli`.

## Güvenlik ve sınırlar

- Sandbox: ağ yok, root yok, yetki yok, salt okunur kök, seccomp, bellek/süreç/süre/çıktı sınırı, bizden ortam değişkeni ve klasör geçmez. Her duvar saldırıyla sınandı.
- Docker tam bir güvenlik sınırı değildir; bilinçli zararlı yazılım için tasarlanmadı.
- **Bilinen açık:** belirtiyi parça parça kurup yazdıran betik kapıyı kandırabilir (testte kayıtlı). Dokunma sayacı da betikle aynı süreçtedir. Son duvar insandır.
- Raporda yanlış çıktı yazmıyorsa (yalnız kod varsa) ajan hatayı kanıtlayamaz ve `bilgi_eksik` der.
- "Üretilemedi", "rapor geçersiz" demek değildir. Ajan GitHub'a yazmaz; yayın = `yayin/` klasörüne dosya.
- Rapor ve okunan kod Gemini'ye gider (ücretsiz katmanda Google ürün geliştirmede kullanabilir); izler tam metin içerir. Özel kodla kullanma.
- Phoenix komutu kimlik doğrulamasını kapatır; yalnız 127.0.0.1'e bağlıdır, dışarı açma.
