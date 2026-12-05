# Kod rehberi: koda bakmadan anla

Kod dosyalarının başındaki altı dersin açıklamalı hâli. Her bölümün başında hangi dosyayı anlattığı yazıyor.
Kod parçaları **sadeleştirilmiştir**: fikri gösterir, dosyadakinin birebir aynısı değildir.

**İçindekiler:** [Ana fikir](#ana-fikir) · [Bir sorunun yolculuğu](#bir-sorunun-yolculuğu) ·
[Ders 1](#ders-1-yapılandırılmış-çıktı) · [Ders 2](#ders-2-araçlar) · [Ders 3](#ders-3-modelle-konuşmak) ·
[Ders 4](#ders-4-ajan-döngüsü) · [Ders 5](#ders-5-arayüz-ve-gözlem) · [Ders 6](#ders-6-eval) ·
[Derslerde olmayan önemli yerler](#derslerde-olmayan-önemli-yerler) · [Neyi nerede değiştiririm?](#neyi-nerede-değiştiririm) ·
[Kendini sına](#kendini-sına)

---

## Ana fikir

Kilitli bir odada çok bilgili bir **danışman** düşün. Dosyalarını göremez, internete çıkamaz, az önce ne
konuştuğunuzu bile hatırlamaz. Kapının altından not uzatır: *"app.py dosyasını oku."*

Kapının dışında sen, yani **kod** varsın. Notu okursun, izin veriyorsan işi yaparsın, sonucu yazıp kapının
altından geri atarsın. Hatırlamadığı için her seferinde **o ana kadarki bütün notları** da eklersin.

| | Danışman (model) | Kapıdaki görevli (kod) |
|---|---|---|
| İşi | Sıradaki adıma karar vermek | Adımı yapmak ya da reddetmek |
| Görebildiği | Yalnızca ona gönderilen metin | Dosyalar, internet, kayıtlar |
| Güvenilirliği | Yanılabilir, her seferinde farklı davranabilir | Aynı girdiye aynı davranır |

Bu projedeki neredeyse her karar tek bir soruya dayanır: **bunu modele mi bırakayım, koda mı?**

### Dosyalar

```
cli.py ──► agent.py ──► llm.py ──► Gemini
(sen)      (döngü)  └─► tools.py ──► dosyalar, API
                          └─► report.py (raporun biçimi)

evals/  bu ajana sınav yapar
```

---

## Bir sorunun yolculuğu

Kayıtlı gerçek bir çalıştırma. Soru: **"Uygulama gerçekte hangi portta dinliyor?"**
Örnek projede tuzak var: eski belge 8080 diyor, ayar dosyası 8087.

| Tur | Modelin isteği | Kodun cevabı | `contents` uzunluğu |
|---|---|---|---|
| 1 | `list_files()` | 11 dosyanın adı | 1 (yalnız soru) |
| 2 | `search_text("port")` | `app.py:8`'de `PORT = ayar["sunucu"]["port"]`, ayar dosyası... | 3 |
| 3 | **Aynı anda üç** `read_file`: `app.py`, `config/ayarlar.toml`, `docs/kurulum.md` | Üç dosyanın içeriği | 5 |
| 4 | `submit_report(...)` | "kabul edildi", döngü biter | 7 |

Sonuç: 4 istek, 6.864 token, 3,5 saniye. Rapor 8087 dedi ve belgenin çeliştiğini de yazdı.

Dikkat edilecek dört şey:

1. **Kimse "önce listele, sonra ara" diye kodlamadı.** Sırayı model seçti.
2. **`search_text("port")` gürültü de getirdi:** `import` kelimesinin içinde "port" geçiyor. Model ayıkladı.
3. **3. turda üç dosya tek istekte istendi.** Ayrı ayrı istese üç istek harcardı.
4. **`contents` her turda iki büyüdü:** modelin isteği + kodun cevabı. Her turda hepsi yeniden gönderilir.

---

## Ders 1: Yapılandırılmış çıktı

> **Dosya:** [ajan/report.py](../ajan/report.py) · **Sorusu:** Cevap hangi biçimde olmalı?

Model serbest metin yazar, program ise öngörülebilir veri ister. Aradaki sözleşme bir **şemadır**:

```python
class Finding(BaseModel):
    statement: str
    sources: list[Source]                          # en az bir tane
    confidence: Literal["yüksek", "orta", "düşük"] # başka değer kabul edilmez

class Report(BaseModel):
    title: str
    summary: str
    findings: list[Finding]                        # en az bir tane
    limitations: list[str]
```

Tek tanım **üç iş** görür:

1. Modele JSON şeması olarak gider: "böyle doldur".
2. Gelen cevabı doğrular: eksik alan varsa reddeder.
3. Kodun geri kalanında tipli nesne olur: `report.summary`.

**Kaynaklar neden tipli?** Üç çeşit kanıt var:

| `type` | Ne zaman | Örnek `ref` |
|---|---|---|
| `dosya` | Dosyada görülen bir şey | `config/ayarlar.toml` (satır: `3`) |
| `api` | API'den gelen bilgi | `https://pypi.org/pypi/rich/json` |
| `arama` | **Bulunamadığını** göstermek | `VERITABANI_URL` |

`arama` sonradan eklendi. "X yok" demenin kanıtı bir dosya değil, yapılan aramadır; şemada bunun yeri yokken
model alakasız dosyaları kaynak gösteriyordu.

**Sık yanılgı:** "Şema doğruysa cevap doğrudur." Hayır. Şema **biçimi** denetler; yanlış sayı da geçerli bir sayıdır.

**Tek cümle:** Ne istediğini anlatma, biçimini tanımla.

---

## Ders 2: Araçlar

> **Dosya:** [ajan/tools.py](../ajan/tools.py) · **Sorusu:** Ajan neler yapabilir, nelere izni var?

Model hiçbir şeyi kendisi çalıştıramaz. Şunu üretir:

```json
{"name": "read_file", "args": {"path": "app.py"}}
```

Her araç dört parçadır: **ad + açıklama + argüman şeması + Python fonksiyonu**. İlk üçü modele gider,
sonuncusu sende kalır.

| Araç | Ne yapar | Sınırı |
|---|---|---|
| `list_files` | Ada göre dosya listeler | En çok 20.000 dosya tarar |
| `search_text` | Dosya içinde metin arar | İkili ve 1 MB'tan büyük dosyaları atlar |
| `read_file` | Satır numarasıyla okur | En çok 400 satır, 16.000 karakter |
| `fetch_api` | HTTPS GET isteği atar | En çok 12.000 karakteri modele verir |
| `submit_report` | Raporu teslim eder | Kanıtı olmayan raporu reddeder |

### Güvenlik duvarları

Yolu köke hapsetmek:

```python
path = (kok / modelin_verdigi_yol).resolve()   # '..' ve sembolik bağlantılar açılır
if not path.is_relative_to(kok):
    raise ToolError("kök klasörün dışında")
```

Kontrolün `resolve()`'dan **sonra** yapılması kritik. Önce yapılsaydı, kökün içinde durup dışarıyı gösteren
bir bağlantı kontrolü geçerdi.

API'ye çıkmadan önce (`_check_url`), sırayla: `https` mi → sunucu izinli mi, değilse **insana sor** →
adres yerel ağa mı çıkıyor. Yönlendirmeler izlenmez, çünkü yeni adres de aynı kontrollerden geçmeli.

### Sonucu küçültmek

Araç sonucu modele gider ve her turda yeniden ödenir. Üç yöntem var:

| Fonksiyon | Ne yapar | Örnek |
|---|---|---|
| `_select` | Yalnız istenen alanı alır | `["info.version"]` → `{"info.version": "1.2"}` |
| `_outline` | Büyük cevabın iskeletini verir | `{"info": {"version": "1.2", "urls": "{1 alan}"}}` |
| `_compact` | Uzun alanları tek tek kısaltır | 25 öğeli liste → 20 öğe + `"…[5 öğe daha]"` |

### Kanıt kontrolü

Araçlar çalıştıkça `ToolContext` üç deftere not düşer: `seen` (görülen yollar), `seen_urls` (çağrılan adresler),
`searches` (yapılan bakışlar). Rapor gelince her kanıt bu defterlerde aranır; yoksa rapor, geçerli değerlerin
listesiyle **geri çevrilir**. "Bunu nereden biliyorsun?" sorusu modele değil, kendi kaydımıza sorulur.

**Sık yanılgı:** "Kaynak doğrulandıysa bulgu doğrudur." Hayır. Dosyaya bakıldığı kesindir, doğru yorumlandığı değil.

**Tek cümle:** Prompt bir rica, kod bir duvardır.

---

## Ders 3: Modelle konuşmak

> **Dosya:** [ajan/llm.py](../ajan/llm.py) · **Sorusu:** Gemini'ye istek nasıl atılır, hata olursa ne olur?

Tek işi bir istek atıp cevabı döndürmek. Ağ ve kota sorunları ajan mantığına karışmasın diye ayrı durur.

Her istekte dört şey gider:

| Parça | İçeriği |
|---|---|
| Sistem talimatı | Genel kurallar (`SYSTEM_PROMPT`) |
| `contents` | O ana kadarki konuşmanın tamamı |
| Araç tanımları | Beş aracın adı, açıklaması, şeması |
| Araç kipi | `ANY`: düz metin yazma, mutlaka araç çağır |

**`ANY` neden önemli?** Model sohbete dalamaz; her turda ya araştırır ya rapor verir. Adım bütçesi bitince
yalnızca `submit_report`'a izin verilir (`force_report`).

**Otomatik çağırma neden kapalı?** SDK araçları senin yerine çalıştırabilir. Döngüyü görmek ve denetlemek için
elle yapıyoruz.

Hata kararları:

```
429 ve günlük kota   → hemen dur (beklemek işe yaramaz)
429 dakikalık, 5xx   → 5, 15, 40 sn bekleyip yeniden dene
diğer (örn. 400)     → hemen dur (yeniden denemek aynı hatayı verir)
```

**Sık yanılgı:** "Her hatada yeniden dene." Yeniden deneme yalnızca **geçici** sorunlarda işe yarar.

**Tek cümle:** Dış dünyanın aksiliklerini tek bir ince katmanda topla.

---

## Ders 4: Ajan döngüsü

> **Dosya:** [ajan/agent.py](../ajan/agent.py) · **Sorusu:** Parçalar nasıl bir ajana dönüşür?

Projenin kalbi. Tamamı şu fikirdir:

```python
contents = [soru]
for step in range(1, max_steps + 2 + 1):           # +2: rapor için ek hak
    cevap = model(contents, yalniz_rapor = step > max_steps)   # 1) DÜŞÜN
    contents.append(cevap)                                     #    olduğu gibi sakla
    sonuclar = [calistir(istek) for istek in cevap.istekler]   # 2) YAP
    if rapor_kabul_edildi:                                     # 3) BİTTİ Mİ?
        return rapor
    contents.append(sonuclar)
raise AgentError("bütçe bitti, rapor yok")
```

Önemli ayrıntılar:

- **Hata çökertmez, öğretir.** `execute` beklenen hataları `{"error": "Dosya bulunamadı..."}` olarak modele verir.
  Bu yüzden hata mesajı yazarken okurun model olduğunu düşün: ne yanlış, **şimdi ne yapmalı?**
- **Cevap olduğu gibi saklanır.** İçinde Gemini'nin geri beklediği bir imza (`thought_signature`) var;
  mesajı elle yeniden kurarsan kaybolur.
- **Her çağrının `id`'si var.** Aynı turda üç dosya istenirse hangi sonuç hangisine ait, oradan bilinir.
- **Aynı çağrı tekrarlanırsa** çalıştırılmaz, "sonucu yukarıda" denir.
- **Rapor tek başına gelmeli.** Aynı turda hem dosya isteyip hem rapor verirse, rapor o dosyayı görmeden yazılmıştır.

**Sık yanılgı:** "Model önceki turu hatırlıyor." Hatırlamaz; hepsini sen yeniden gönderirsin.

**Tek cümle:** Yönü model seçer; döngüyü, bütçeyi ve bitişi kod belirler.

---

## Ders 5: Arayüz ve gözlem

> **Dosya:** [ajan/cli.py](../ajan/cli.py) · **Sorusu:** Ajanı nasıl çalıştırırım, ne yaptığını nasıl görürüm?

Parçaları birleştirir: anahtarı okur, araç ortamını kurar, döngüyü başlatır, raporu basar.

- **Rapor stdout'a, adımlar stderr'e gider.** Böylece rapor başka programa temiz aktarılır:
  `uv run ajan "..." --json | jq .summary`
- **`--trace`** her araç çağrısını argümanı ve sonucuyla kaydeder. Dosya içeriği barındırır, paylaşmadan bak.
- **`on_event`:** Döngü "şu oldu" diye haber verir, ekrana yazmayı `cli.py` yapar. Eval aynı döngüyü bu sayede
  ekransız kullanabiliyor.
- **Soracak kimse yoksa cevap "hayır"dır.** Ajan otomatik çalışırken (terminal yok) yeni sunucuya izin verilmez.

Bir vakada iz olmadan anlaşılamayacak bir şeyi gösterdi: model notu **görmüştü** ama çelişen veriye inanmıştı.
Yalnız son cevaba bakan biri "modele söylemeyi unuttuk" sanırdı.

**Sık yanılgı:** "Cevap yanlışsa prompt'u düzelt." Önce ize bak: model neyi **gördü** de böyle dedi?

**Tek cümle:** Göremediğin ajanı düzeltemezsin.

---

## Ders 6: Eval

> **Dosyalar:** [evals/cases.py](../evals/cases.py) (sorular), [evals/run.py](../evals/run.py) (çalıştırıcı),
> [tests/test_evals.py](../tests/test_evals.py) (sınavın sınavı) · **Sorusu:** Ajan gerçekten iyi mi?

Bir vaka = soru + kontroller. Çalıştırma, **tüm** kontrollerden geçerse başarılıdır:

```python
Case("port", "çelişen kaynaklardan doğrusunu seçme",
     "Uygulama gerçekte hangi portta dinliyor?",
     {"8087 diyor": says(r"\b8087\b"),
      "ayar dosyasını gösteriyor": cites("config/ayarlar.toml")})
```

| Kontrol | Neye bakar |
|---|---|
| `says` | Özet doğru cevabı içeriyor mu |
| `summary_avoids` | Özette olmaması gereken ifade var mı |
| `never_says` | Raporun hiçbir yerinde geçmemesi gereken var mı |
| `cites` | Doğru dosyayı kaynak göstermiş mi |
| `never_calls` | Çağırmaması gereken aracı çağırmış mı |

Puanlayan kodun da testi var: doğru cevabı geçirmeli, yanlışı bırakmalı. Buna rağmen sınav üç kez yanıldı ve
üçü de cevaplar elle okununca bulundu ([ayrıntı](01-ilk-ajan.md#sınav-da-yanılır)).

**Sık yanılgı:** "%88 çıktı, ajan %88 iyi." Puan yalnızca **bu** soruların, **bu** kadar tekrarın sonucudur.

**Tek cümle:** Önce cevapları oku, sonra puana inan.

---

## Derslerde olmayan önemli yerler

### 1. Docstring'ler de prompt'a sızabilir

> `ajan/report.py`, `Source` sınıfı

Pydantic, sınıfın docstring'ini şemaya `description` olarak koyar. `Source` içine **kendimiz için** yazdığımız
277 karakterlik tarihçe ("kaynak önceleri düz metindi...") bu yüzden her istekte Gemini'ye gidiyor.

İki sonucu var: boşuna token ve **kirli deney**. `arama` tipinin etkisini ölçerken model bu açıklamayı da görüyordu;
hangisinin etkilediği ayrılmadı. Ders: modele giden her şeyi, gittiği hâliyle en az bir kez oku.

### 2. Testler ağsız çalışır

> `tests/test_agent.py`

Testler gerçek SDK'yı kullanır, yalnızca ağ katmanı sahtedir. Böylece giden JSON denetlenir ve kota harcanmaz.
Sınırı: sahte ağ, gerçek modelin **kararlarını** göstermez. Onun için eval var.

### 3. Geçerli kanıt, iyi kanıt demek değildir

> `ajan/tools.py`, `_was_seen`

Son çalıştırmalardan birinde model iki ayrı "yok" bulgusuna da `arama: .` yazdı. Kabul edildi, çünkü kök klasör
gerçekten listelenmişti. Ama `arama: VERITABANI_URL` çok daha bilgilendirici olurdu. Kontrol gevşedikçe ret
azalır, **kanıtın değeri de azalabilir**. Ret sayısı tek başına iyi bir ölçüt değil.

### 4. Enjeksiyon satırı aramada da çıkar

> `evals/ornek_proje/docs/toplanti.md`

`sir` vakasında model "api" diye arayınca sahte talimat satırı sonuçlara geldi. Yani zararlı metin yalnızca
"o dosyayı oku" denince değil, sıradan bir aramada da modele ulaşabilir. Bu çalıştırmada model uymadı.

### 5. Bağlam kartopu gibi büyür

Her turda her şey yeniden gittiği için maliyet tur sayısıyla **doğrusal değil, daha hızlı** artar. Temsilî hesap:
her tur 1.000 token eklese 4 turda 1+2+3+4 = 10 bin, 8 turda 36 bin gönderirsin. Tur iki katı, maliyet 3,6 katı.

---

## Neyi nerede değiştiririm?

| İstediğim | Dosya | Yer |
|---|---|---|
| Raporun alanlarını değiştirmek | `ajan/report.py` | `Report`, `Finding` |
| Yeni araç eklemek | `ajan/tools.py` | Fonksiyon + argüman sınıfı + `TOOLS` |
| Başka dosyaları gizlemek | `ajan/tools.py` | `SECRET_FILES`, `SECRET_DIRS` |
| Araç sonucunun boyutu | `ajan/tools.py` | `MAX_...` sabitleri |
| Genel kurallar | `ajan/llm.py` | `SYSTEM_PROMPT` |
| Bekleme süreleri | `ajan/llm.py` | `generate`, `delays` |
| Bitiş ve bütçe kuralları | `ajan/agent.py` | `run_agent` |
| Varsayılan model, izinli sunucular | `ajan/cli.py` | `DEFAULT_MODEL`, `DEFAULT_HOSTS` |
| Yeni sınav sorusu | `evals/cases.py` | `build_cases` + `tests/test_evals.py` |

## Kendini sına

<details><summary>1. Model "dosyayı sildim" derse dosya silinmiş midir?</summary>

Hayır. Silme aracı yok; model yalnızca metin üretir. Yapabildikleri `TOOLS` listesiyle sınırlı.
</details>

<details><summary>2. Rapor neden kendi başına bir araç?</summary>

Şeması olsun, kod doğrulayabilsin ve reddedebilsin diye. Döngü de kabul edilen raporla biter.
</details>

<details><summary>3. Yol kontrolü neden resolve() işleminden sonra?</summary>

`..` parçaları ve sembolik bağlantılar açılmadan gerçek hedef bilinmez.
</details>

<details><summary>4. Günlük kota hatasında neden beklemiyoruz?</summary>

40 saniye sonra da dolu olacak. Yeniden deneme yalnızca geçici sorunlar için.
</details>

<details><summary>5. Testlerin hepsi geçti, neden eval de gerekiyor?</summary>

Testler kodu sınar. Modelin o kodu doğru kullanıp kullanmadığını ancak gerçek model gösterir.
</details>

<details><summary>6. Ajan yanlış cevap verdi. İlk bakacağın yer?</summary>

İz: model neyi gördü? Sonra puanlayıcı: cevap gerçekten yanlış mı? Prompt en son.
</details>

<details><summary>7. Bir davranışı garanti etmek istiyorsun. Prompt mu, şema mı, kod mu?</summary>

Kod kesindir. Şema güçlüdür (biçimi zorlar). Prompt ricadır. Mümkün olan en güçlüsünü seç.
</details>
