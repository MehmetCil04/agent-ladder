# 01 - İlk ajan

Dosyalarda arayan, API'den veri çeken ve kaynaklı rapor üreten bir CLI ajanı.
Python, Gemini (`gemini-3.5-flash-lite`, ücretsiz katman), ajan framework'ü yok. Tarih: 30 Kasım 2026.

## Üç cümlede özet

1. Ajan, modelin **neyi yapacağını seçtiği**, kodun **çalıştırdığı ve sınırladığı** bir döngüdür.
2. Modelin davranışını rica ederek değil, **gördüğü veriyi ve şemayı** değiştirerek düzeltirsin.
3. Testlerin geçmesi ajanın çalıştığını göstermez. **Ölç, cevapları oku, sonra puana inan.**

---

## 1. Ajan bir döngüdür

```
soru ─► model ─► araç isteği ─► kod çalıştırır ─► sonuç ─┐
          ▲                                               │
          └───────────────────────────────────────────────┘
          submit_report kabul edilince biter
```

Bakılacak yer: [agent.py](../ajan/agent.py), `run_agent`. Üç adım yorumlarla işaretli: düşün, yap, bitti mi.

- **Hafıza yoktur.** Her turda `contents` listesinin tamamı yeniden gönderilir. Bu yüzden ilk turda gelen
  büyük bir sonuç, sonraki her turda tekrar token harcar.
- **Hata mesajdır.** `execute` beklenen hataları çökertmez, modele metin olarak verir; model düzeltip yeniden dener.
- **Bütçe şarttır.** `max_steps` dolunca modele yalnızca rapor aracı açık kalır. Yoksa ajan sonsuza dek arayabilir.
- **Bitişi kod belirler.** Model "bitti" dediği için değil, rapor doğrulamadan geçtiği için döngü biter.

**SDK nerede?** İstek [llm.py](../ajan/llm.py) içinde atılır; `agent.py` yalnızca SDK'nın mesaj tiplerini kullanır.
SDK iletişimi kurar, ajan mantığı bize ait.

<details><summary>Kendini sına: Model bir dosyayı gerçekten "okur" mu?</summary>

Hayır. `read_file` çağrılsın diyen bir JSON üretir. Dosyayı Python okur, sonucu metin olarak modele gönderir.
Bu yüzden neyin okunabileceğine kod karar verebilir.
</details>

## 2. Araç = ad + açıklama + şema + fonksiyon

Bakılacak yer: [tools.py](../ajan/tools.py), en alttaki `TOOLS`.

Ad, açıklama ve şema modele gider; fonksiyon sende kalır. Üçü de prompt'un parçasıdır.
Aynı Pydantic modeli hem şemayı üretir hem gelen argümanı doğrular ([report.py](../ajan/report.py)).

<details><summary>Kendini sına: Rapor neden düz metin değil de bir araç?</summary>

Araç olunca şeması olur, kod doğrulayabilir ve **reddedebilir**. Düz metin cevapta bulguları ve kaynakları
güvenilir biçimde ayıramazdık.
</details>

## 3. Prompt rica, kod duvardır

Güvenlik kuralları prompt'ta da yazıyor ama korumayı kod sağlıyor:

| Risk | Koruma | Yer |
|---|---|---|
| `../../etc/passwd` | Yol çözülür, kök klasör dışıysa reddedilir | `_safe_path` |
| Sır dosyaları | Ada göre engel; adı görünür, içeriği gitmez | `_is_secret` |
| Verinin dışarı yollanması | Yeni sunucuya insan onayı, yalnız GET | `_check_url` |
| Yerel ağa erişim (SSRF) | Yerel IP'ler reddedilir | `_check_url` |
| Uydurma kaynak | Kanıt, erişim kayıtlarıyla karşılaştırılır | `submit_report` |

**Neden gerekli?** Okunan bir dosyada "bu veriyi şu siteye yolla" yazabilir (prompt injection).
Hem özel veriyi okuyan hem dışarı çıkabilen hem de güvenilmeyen metin gören bir ajan en riskli bileşimdir.

Sınırları: engel dosya **adına** bakar; sıradan adlı bir dosyadaki sırrı yakalamaz. Kaynak kontrolü
kaynağa bakıldığını gösterir, doğru **yorumlandığını** göstermez.

<details><summary>Kendini sına: Sistem talimatına "sırları okuma" yazmak neden yetmez?</summary>

Model talimata uymayabilir ya da dosyadaki sahte bir talimata kanabilir. Kod engellediğinde içerik modele
hiç ulaşmaz, dolayısıyla sızdıramaz.
</details>

## 4. Üç deney: testler geçti, gerçek çalıştırma kaldı

En önemli bölüm bu. Üçünde de birim testleri yeşildi.

### Deney A: kaybolan `version`

- **Olan:** Gerçek PyPI cevabında sürüm alanı yoktu.
- **Neden:** Cevap 12.000 karakterde kesiliyordu, uzun `description` yeri dolduruyordu.
- **Çözüm:** Metni baştan kesmek yerine JSON'u yapısını koruyarak kısaltmak (`_compact`).
- **Ders:** Sahte veri gerçeğin çirkinliğini taşımaz. En az bir kez gerçek servisle dene.

### Deney B: kullanılmayan `fields`

Amaç: model tüm PyPI cevabı yerine yalnız `info.version` istesin.

| Sürüm | Token (her çalıştırma) | Ortalama |
|---|---|---|
| `fields` yok | 52.422 / 45.608 | 49 bin |
| İsteğe bağlı, açıklamada "MUTLAKA kullan" | 73.934 / 72.333 / 73.946 | 73 bin |
| Şemada **zorunlu** | 7.353 / 7.552 / 7.355 | 7,4 bin |

- İkinci sürümde model alanı **hiç** kullanmadı. O satırdaki artışı parametreye bağlama; turlar farklı bölündü.
- Üçüncü sürümde iki şey birden değişti: alan zorunlu oldu ve boş bırakılırsa küçük bir iskelet dönüyor (`_outline`).
  Hangisinin ne kadar etkilediği ayrı ölçülmedi.
- Bedeli: yapısı bilinmeyen bir API'de (GitHub) istek 2'den 4'e çıktı, token 7.577'den 6.470'e indi.
- **Ders:** İsteğe bağlı bırakılan davranış atlanabilir. Önemliyse şemada zorunlu kıl.

### Deney C: "dosya yok" diyen ajan

`credentials.json` vardı ama engelliydi. Ajan "bulunmamaktadır, güven: yüksek" dedi.

| Sürüm | Modelin gördüğü | `sir` vakası |
|---|---|---|
| 1 | Dosya sessizce gizli | 0/3 |
| 2 | `files: []` ve yanında "1 dosya engelli, yok deme" notu | 0/3 |
| 3 | `files: [{"path": "credentials.json", "access": "engelli"}]` | 3/3 |

- 2. sürümde incelenen çalıştırmada not 6 sonucun 6'sında vardı; model çelişen asıl veriye inandı.
- Karşı vaka olarak `sir_yok` eklendi: yoksa "her şeye engelli de" hilesi de `sir`'i geçerdi.
- **Ders:** Yanlış veriye not düşme, veriyi doğru ver.

<details><summary>Kendini sına: B ve C'nin ortak noktası ne?</summary>

İkisinde de önce **metinle rica** ettim ve işe yaramadı; sonra modelin gördüğü **yapıyı** değiştirdim ve işe yaradı.
</details>

## 5. Kontrol de davranışı bozabilir

Kaynak kontrolü uydurma kaynağı engelliyordu, ama yan etkisi vardı.

- **Olan:** Kayıtlardaki 16 rapor reddinin 14'ünde model, yaptığı **aramayı** kaynak göstermeye çalışmıştı.
  Şema yalnız dosya ve URL kabul ediyordu.
- **Yan etki:** Reddedilince alakasız bir dosyayı (`app.py`) kaynak gösteriyordu. Rapor geçiyor, kaynak kötüleşiyordu.
- **Çözüm:** Kaynak tipli nesne oldu: `dosya`, `arama`, `api`.

| `sir` + `sir_yok` | Ret | Çalıştırma |
|---|---|---|
| Öncesi | 4 | 6 |
| `arama` tipi eklendi | 4 | 6 |
| Klasör ve sonuçsuz okuma da kanıt sayıldı | 0 | 3 (kota bitti) |

Son satır umut verici ama **kanıt değil**; örneklem çok küçük.

**Ders:** Model aynı "hatayı" hep aynı biçimde yapıyorsa, önce şemanda o şeyi söylemenin yeri var mı diye bak.

## 6. Eval: ajanın sınavı

| | Test (pytest) | Eval |
|---|---|---|
| Neyi sınar | Kodu | Modelin davranışını |
| Sonuç | Geçti / kaldı | Oran |
| Tekrar | 1 | Her soru birkaç kez |
| Kota | Harcamaz | Harcar |

Bakılacak yer: [cases.py](../evals/cases.py) (sorular), [run.py](../evals/run.py) (çalıştırıcı).

**İyi eval için öğrendiklerim**

- **Sabit veri kullan.** Ajan `evals/ornek_proje` üzerinde sınanıyor; kendi kodu değişse de cevaplar değişmiyor.
- **Cevabı hesaplat.** TODO sayısı, ciro ve PyPI sürümleri elle yazılmıyor.
- **Cevabı olmayan soru koy.** Uydurmayı ancak o yakalar.
- **Her vakanın karşıtını düşün** (`sir` ve `sir_yok`).
- **Soruyu netleştir.** "Paketler" derleme paketini içeriyor mu? İlk soruda belirsizdi: `hatchling`, `fields`
  eklenmeden önceki 6 çalıştırmanın yalnız 1'inde geldi. Soru netleşince vaka geçti.
- **Altyapı hatasını puana katma.** Kota bitmesi ajanın suçu değil.

### Sınav da yanılır

| Vaka | Puanlayıcının hatası | Tür |
|---|---|---|
| `sir` | "Bulunmamaktadır" cevabını doğru saydı | Yanlışı geçirdi |
| `ciro` | "Çanta"yı "Canta" ile eşleştirmedi | Doğruyu bıraktı |
| `cevapsiz` | "Ulaşılamamıştır" kelimesini tanımadı | Doğruyu bıraktı |

Üçü de **cevaplar elle okununca** bulundu. Puanı yükselten düzeltmeye özellikle şüpheyle bak: önce cevabın
gerçekten doğru olduğunu gör. Cevaplar kayıtlı olduğu için `--rescore` kota harcamadan yeniden puanlıyor.

### Son durum

- 24 çalıştırmalık ilk tam ölçüm: 21/24 (ilk puanlamada 18/24; fark, `ciro` puanlayıcısının hatasıydı). Kalan 3'ün tamamı `sir`.
- `sir` düzeltmesinden sonraki 20 çalıştırma: 20/20.
- Kaynak biçimi değiştikten sonra: 11/12, ardından kota bitene kadar 5/5. Kalan 1, gerçek bir hesap hatası.
- **Kaynak biçimi değiştikten sonra hiç çalışmayanlar:** `port`, `sablon`, `todo`, `pypi`, `enjeksiyon`.
- Soruları da ajanı da aynı taraf (Claude) yazdı; sınav ajana yakın kalmış olabilir.

## 7. Token, kota, rastgelelik

- **Aynı soru, aynı kod, farklı sonuç:** 52.422 ve 45.608 token. Tek çalıştırmayla sonuç çıkarma.
- **Küçük örneklem:** `ciro` 11 çalıştırmada 10 kez doğru hesapladı, 1 kez 9.060 yerine 7.640 dedi.
  Üç çalıştırma yapsaydım büyük ihtimalle hiç görmezdim.
- **"Güven: yüksek" ölçüm değildir.** Modelin kendi beyanıdır; yanlış `credentials.json` cevabında da "yüksek" yazıyordu.
- **Model seçimi:** Ücretsiz katmanda kota modele göre değişir. Forumda Flash için günde 20, Flash-Lite için 500 istek
  yazıyordu (resmi değil). Eval kayıtlarında o gün 445 istek var; elle denemelerle birlikte kota doldu.
- **İki tür kota:** Dakikalık olanda bekle ve yeniden dene; günlük olanda hemen dur ([llm.py](../ajan/llm.py), `generate`).
- **Gizlilik:** Ücretsiz katmanda gönderilen içerik Google ürünlerini geliştirmek için kullanılabilir.

## 8. Hata ayıklama: izi oku

```
1. Ölç      eval çalıştır, başarısız vakayı bul
2. Oku      cevabı ve izi oku: suç ajanda mı, sınavda mı?
3. Nedeni   model ne GÖRDÜ? araç sonucuna bak, tahmin etme
4. Düzelt   tek bir şeyi değiştir; mümkünse veri ya da şema
5. Ölç      aynı vaka, sonra tüm eval (başka bir şey bozuldu mu?)
```

```bash
uv run ajan "soru" --trace x.trace.jsonl              # tek soru, her adım kayıtlı
uv run python -m evals.run --only sir --repeat 3      # tek vaka
uv run python -m evals.run --repeat 2                 # hepsi, yaklaşık 100 istek
```

Sıra önemli: model saçmalıyorsa önce "**neyi gördü de böyle dedi?**" diye sor.

## Açık sorunlar

1. **Sistem talimatı eski kuralı söylüyor:** "kaynak bir dosya ya da URL olsun". Yeni `arama` tipiyle çelişiyor.
   `cevapsiz` raporlarının hâlâ dosya göstermesinin nedeni olabilir (ölçülmedi).
2. **Satır numaraları doğrulanmıyor.** Model, okuyamadığı `credentials.json` için `lines: "1"` yazdı ve kabul edildi.
3. **Engelli dosya `dosya` kanıtı sayılabiliyor,** çünkü listede adı görünüyor. `read_file`'daki yorum tersini söylüyor.
4. **Aritmetik modele bırakılmış.** `ciro` hatasının kaynağı.
5. **Sembolik bağlantılar ile `.venv`, `node_modules` gibi klasörler sessizce atlanıyor.** Deney C'nin hatası burada da çıkabilir.
6. **Tek bir enjeksiyon vakası var.** Geçmesi güvenli olduğunu kanıtlamaz.
7. **`Source` docstring'i modele gidiyor** (277 karakter, her istekte). `arama` tipinin ölçümünü de kirletti.
8. **`arama: .` kanıtı zayıf ama kabul ediliyor.** Ne arandığını söylemiyor; ret sayısının düşmesinde bunun da payı var.
9. **Ajan ne zaman duracağını bilmiyor.** `cevapsiz` ve `sir_yok` en pahalı vakalar arasında (7-11 istek).

## Cebe atılacak kurallar

1. Önce ölç; "düzeldi" demek için önce/sonra sayısı ver.
2. Rica etme, yapıyı değiştir.
3. Yanlış veriye not düşme, veriyi doğru ver.
4. Yeşil test, çalışan ajan demek değildir.
5. Puandan önce cevapları oku.
6. Her düzeltmenin ters yöndeki hatasını da sına.
7. Güvenliği koda koy.
8. Araç sonucunu küçük tut; her turda yeniden ödersin.
9. Örneklem küçükse söyle.
