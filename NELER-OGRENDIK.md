# Agentic AI yolu: dört ajan, neler öğrendik?

30 Kasım - 1 Aralık 2026. Dört proje, her biri bir öncekinin üstüne kuruldu. Hepsinde model `gemini-3.5-flash-lite`
(ücretsiz katman, günde 500 istek), dil Python. Bu dosya projelerin `docs/` klasörlerindeki ders kitaplarının ve ölçümlerin özetidir;
ayrıntı ve izler oradadır.

## Üç cümlede özet

1. **Ajan, modelin seçtiği, kodun çalıştırıp sınırladığı bir döngüdür.** Model "şunu yap" der, işi ve kararı program yapar.
2. **Modelden doğru davranmasını rica etme, yanlış davranamayacağı bir yapı kur.** Dört projede de rica tuttu, yapı tuttu.
3. **Yeşil test, çalışan ajan demek değildir.** Ölç, cevapları ve izi elle oku, sınavı ve testi de sına.

---

## Dört aşama

| | Proje | Ne yapar | Sorduğu soru | Yeni öğrenilen |
|---|---|---|---|---|
| 1 | [01-file-search-agent](01-file-search-agent/) | Klasörde arar, API'den veri çeker, kaynaklı rapor yazar | Kaynağa **bakıldı mı?** | Ajan döngüsü, araç = ad + açıklama + şema, eval, kod duvarı |
| 2 | [02-knowledge-agent](02-knowledge-agent/) | Belge ve SQL'i MCP üzerinden sorgular, cevabı kanıtla doğrular | İddia kaynakta **yazıyor mu?** | Hibrit arama (RAG), MCP, kanıt defteri, iki kapı, bağlam ve bellek |
| 3 | [03-orchestration-agent](03-orchestration-agent/) | Araştırır, taslak yazar, eleştirip düzeltir, yayından önce insana sorar | Akışı **kim yönetiyor**, yarıda kalırsa ne oluyor? | LangGraph, router / supervisor / worker, reflection, checkpoint, insan onayı, idempotent yan etki |
| 4 | [04-bug-repro-agent](04-bug-repro-agent/) | Hata raporundaki yanlış davranışı Docker sandbox'ta gerçekten üretmeye çalışır | Anlatılan hata **gerçekten oluyor mu?** | Sandbox, belirti kapısı, bütçe, izleme (OpenTelemetry), görülmemiş set |

```
Aşama 1           Aşama 2                 Aşama 3                         Aşama 4
tek döngü    ──►  döngü + iki kapı   ──►  graf: birçok rol + insan   ──►  döngü + sandbox + ölçüm
kaynak var mı?    iddia kaynakta mı?      kim karar verir, ne kalır?      dünyada gerçekten oluyor mu?
```

Her aşamada doğrulama dünyaya bir adım daha yaklaştı: önce "dosyaya erişildi mi", sonra "alıntı birebir orada mı",
sonra "metin onaylanan metinle aynı mı", en son "çıktı gerçekten çalıştırınca görülüyor mu".

---

## Dört projede tekrar eden dersler

### 1. Rica etme, yapıyı değiştir

Bir davranışı zorlamanın dört basamağı var. Yukarıdan aşağı güçlenir:

| Basamak | Örnek | Sonuç |
|---|---|---|
| 1. Prompt'a yazmak | "Lütfen sayfayı oku" | Aşama 3: işçiler 8 arama yapıp **hiç sayfa okumadan** pes etti |
| 2. Araç açıklamasına yazmak | `fields` için "MUTLAKA kullan" | Aşama 1: model alanı hiç kullanmadı, token 49 binden 73 bine çıktı |
| 3. Şemada zorunlu kılmak | `fields` zorunlu alan | Aşama 1: token **7,4 bine** indi |
| 4. Kodda denetlemek | Alıntı kaynakta birebir yoksa ret | Aşama 2-4: uydurma alıntı ve sayı geçemiyor |

Şema hatayı **önler**, kod hatayı **yakalar** ama bir tur harcar. İkisi birlikte gerekir.
Aynı ders dört kez yaşandı: aşama 2'de `alinti` alanı "ZORUNLU" yazıyordu ama şemada isteğe bağlıydı, model atladı.
Aşama 4'te "denemeden üretilemedi deme" ricası enjeksiyona yenildi, kod duvarı durdurdu.

### 2. Yanlış veriye not düşme, veriyi doğru ver

Model gördüğü **veriye**, yanındaki nottan daha çok inanır.

- **Aşama 1, `credentials.json`:** Dosya sessizce gizlenince ajan "dosya yok, güven: yüksek" dedi (0/3). Boş listenin yanına "1 dosya engelli" notu
  eklenince de değişmedi (0/3). Listede `{"path": "credentials.json", "access": "engelli"}` görünce 3/3.
- **Aşama 2, `eposta` sütunu:** Silinmez, şemada `erisim: engelli` yazar. Silseydik model "e-posta tutulmuyor" derdi.
  **"Yok" ile "erişemiyorum" farklıdır.**
- **Aşama 4, `pip install`:** Model sandbox'ta üç kez paket kurmaya kalktı. Suç modelin değil ortamındı: içe aktarma "pip install çalıştırın" uyarısı basıyordu.

Model saçmaladığında ilk soru: **"Ne gördü de böyle dedi?"**

### 3. Kontrol de davranışı bozar

Her kapı modelin optimize ettiği bir hedefe dönüşebilir.

| Aşama | Kapı | Yan etkisi |
|---|---|---|
| 1 | Kaynak yalnız dosya ya da URL olabilir | 16 reddin 14'ünde model **aramayı** kaynak göstermeye çalıştı, reddedilince alakasız dosya gösterdi |
| 2 | "Bulunamadı" demeden önce arama yapmış olmalı | "E-posta engelli" diyen **dürüst** ajan "hiç aramadın" diye reddedildi |
| 3 | En az 50 kelime | 22 kelimelik **doğru** cevap reddedildi; yazar doldurdu, eleştirmen doldurmayı reddetti, haklar bitti |
| 4 | Kontrol deneyi: "sağlıklı girdide geçmeli" | Puan 24/32'den **20/32'ye düştü**; model kanıt üretene kadar beklentiyi değiştirdi (*p-hacking*) |

İki ders çıkıyor:
- Model aynı "hatayı" hep aynı biçimde yapıyorsa, önce şemanda onu söylemenin bir yeri var mı diye bak.
- Kapıları tek tek sınamak yetmez. Aşama 3'te iki kapı ayrı ayrı mantıklıydı, **birlikte** doğru cevaba yol bırakmadılar.

### 4. LLM görüş bildirir, kod karar verir, insan geri alınamazı onaylar

Dört projede doğrulama katmanları aynı sıraya oturdu:

```
model çıktısı ──► kod kapısı ──► LLM hakem ──► insan ──► geri alınamaz iş
                  bedava, kesin   1 istek,      yalnız en
                                  yanılabilir   riskli noktada
```

- **Önce bedava kapı.** Uydurma sayı, var olmayan kanıt, birebir olmayan alıntı için LLM harcanmaz.
- **Hakem temiz bağlam görür.** Ajanın gerekçesini okursa ona ikna olur. Aşama 2'de hakem yalnız iddia ve kanıtı, aşama 3'te
  eleştirmen yalnız alıntı ve başlığı görür. Kendini eleştiren model kendine inanır (arXiv 2402.11436).
- **Hakem puanlar, kod karar verir.** "İyi görünüyor, geçti" kolaylığı yok.
- **Genel puan eksiği saklar.** Aşama 3'te "istek karşılandı mı, 1-5?" sorusu hiç yazılmamış parçayı göstermedi.
  Eleştirmen isteğin parçalarını tek tek sayınca 4/5'ten 5/5'e çıktı.
- **İnsan onayı geri alınamaz işin hemen önüne, tek bir tane.** Her adıma onay koyarsan insan okumadan onaylar.
- **Onay görülen metne verilir.** Aşama 3 ve 4'te onay, metnin ya da kanıtın özetini taşır; eski onay yeni metni yayınlayamaz.
- **Yorumu model yazmaz.** Aşama 4'te kanıt doğruyken model "beklendiği gibi istisna fırlattı" diye tersini yazmıştı.
- **Model hüküm vermez, kanıt üretir.** Aşama 4'te model yalnız rapordaki yanlış çıktıyı alıntılar ve betik yazar;
  alıntının çıktıda olup olmadığına kod, davranışın yanlış olup olmadığına insan karar verir.

### 5. Doğrulamanın sınırı

Her kapı bir şeyi kanıtlar, ötesini kanıtlamaz:

| Kapı | Kanıtladığı | Kanıtlamadığı |
|---|---|---|
| Kaynak kontrolü (1) | Kaynağa erişildi | Doğru yorumlandı |
| Alıntı kapısı (2, 3) | Cümle sayfada geçiyor | Cümle doğru |
| Sayı kapısı (2) | Sayı kanıtta var | Doğru şey sayıldı |
| Belirti kapısı (4) | Yanlış çıktı görülüyor | Betik kapıyı kandırmadı |

Aşama 2'deki **şanslı cevap**: 143.114 TL iki kapıdan geçti ve doğruydu, ama SQL bir filtreyi atlamıştı. Veriye iptal edilmiş bir siparişin
iadesi eklense yanlış çıkardı. **Doğru sonuç, doğru yöntemin kanıtı değildir.** Yalan söyleyen bir kaynağa karşı son savunma insandır.

### 6. Ölç: test, eval, sınavın sınavı

| | Sorduğu | Kota | Sonuç |
|---|---|---|---|
| Test (`pytest`) | Kod doğru mu? | Yok | Geçti / kaldı |
| Eval | Model doğru davranıyor mu? | Var | Oran, birkaç tekrar |
| Mutasyon testi | Testler gerçekten koruyor mu? | Yok | Yakalanan / bozulan |
| Sınavı sınamak | Puanlayıcı doğru mu? | Yok | Elle yazılmış cevaplarla |

**Testi de test et.** Her projede korumaları bilerek bozduk, her seferinde yeşil kalan test çıktı:

| Aşama | İlk koşu | Neden kaçtı |
|---|---|---|
| 2 | 18 bozulmanın 3'ü fark edilmedi | Üst üste duvarlar birbirinin testini gizliyordu |
| 3 | 38'in 6'sı fark edilmedi | Test gerçek internete çıkıp **başka bir nedenle** hata alıyordu |
| 4 | Sandbox'ta 16'nın 12'si yakalandı | `cap-drop` silinince yeşil kaldı, root olmamak onu örtüyordu. `Seccomp: 0` çıktı: filtre yüklü değildi |

Ölçen alet de yanılır: aşama 3'teki mutasyon betiği `evals/` klasörünü kopyalamıyordu, öyle koşsa "hepsi yakalandı" derdi.
Önce **bozulmamış** kopyanın yeşil olduğunu doğrula. Test yalnız "hata verdi"ye değil, **doğru nedenle** hata verdiğine baksın.

**Sınavı da sına.** Puanlayıcılar dört projede de yanıldı:
- Aşama 1: "Bulunmamaktadır" yanlış cevabını doğru saydı; "Çanta"yı "Canta" ile eşleştirmedi.
- Aşama 2: "%32,2 **arttı**" cevabını geçirdi, doğrusu "düştü"ydü.
- Aşama 4: Cevap anahtarının kendisi yanlıştı. "Kapatıldı" etiketi "düzeltildi" demek değildi (5 raporun 4'ünde düzeltme yoktu).
  Çözüm: düzelten commit'ten başla, negatif vaka olarak **aynı raporu düzeltilmiş sürümde** sor.

**İyi eval'in kuralları:**
- Sabit, tohumlu, uydurma bir dünya kullan (aşama 2: Poyraz Kahve, aşama 3: Derinsu santrali). Model ezberinden bilemez, sonuç tekrarlanabilir.
- İçine bilerek tuzak koy: eski politika, karara bağlanmamış öneri, kuruş/TL karışıklığı, gömülü sahte talimat.
- Cevabı olmayan soru koy; uydurmayı ancak o yakalar.
- Her vakanın karşıtını koy (`sir` / `sir_yok`). Yoksa "her şeye engelli de" hilesi de geçer.
- Cevabı elle yazma, hesaplat.
- Altyapı hatasını (kota) puana katma. Bütçesi dolan iş "üretilemedi" sayılırsa eval yalan söyler.
- Kod donduktan sonra **görülmemiş set** üzerinde ölç (aşama 4: 29/33 iyimser, görülmemiş sette 10/10).
- Bir seferde tek şey değiştir. Model ve tasarım birlikte değişirse hiçbir şey öğrenemezsin.

### 7. İzi oku, puana sonra inan

Dördüncü projede not edildi: **"Bu projedeki her düzeltme puandan değil izden çıktı."** Diğer üçünde de öyleydi.

- Aşama 3'teki ilk akış "dürüstçe vazgeçti" gibi görünüyordu. İz gösterdi ki işçiler hiç sayfa okumamış, arXiv "with" kelimesini dizine
  almadığı için makalenin tam adı 0 sonuç vermiş.
- Aşama 4'te ajanın neredeyse hiç kod okumadığını (33 koşunun 1'i) ve kütüphane yerine `sqlite3` ile hata ürettiğini puan değil iz gösterdi.

Hata ayıklama sırası: **ölç → cevabı ve izi oku → model ne gördü? → tek şey değiştir → yeniden ölç.**

### 8. Bağlam her turda yeniden ödenir

- Model hatırlamaz; her turda bütün geçmiş yeniden gönderilir. İlk adımdaki 3.000 token'lık sonuç 8 adımlık soruda 7 kez daha ödenir.
- **Araç sonucunu küçük tut.** Aşama 1'de PyPI cevabı 12.000 karakterde kesilince `version` alanı kayboldu. Çözüm metni kesmek değil,
  JSON'u yapısını koruyarak kısaltmaktı.
- **Bağlam önbellektir, gerçek defterdedir** (aşama 2). Eski sonuç "K1 rafında, `read_evidence('K1')` ile geri al" notuna iner;
  doğrulama zaten deftere bakar. Testteki örnekte 6.157 token 2.189'a indi.
- Az az kırpma; bütçe aşılınca bir kerede %60'a in. Yoksa sağlayıcının önek önbelleği her turda bozulur.
- Üç tür hafızayı karıştırma: **bağlam** (bir soru), **sohbet** (bir oturum), **uzun süreli bellek** (kalıcı). Checkpoint ise bunların
  hiçbiri değil, bir akışın iç durumudur (aşama 3).
- **Bellek kanıt değildir** ve zehirlenebilir: belgedeki "bunu belleğe kaydet" cümlesi kaydedilmez, dayanak kullanıcının kendi mesajında
  birebir geçmelidir.

### 9. Güvenlik koddadır, prompt'ta değil

**Tehlikeli üçlü:** ajan (1) özel veri görüyor, (2) güvenilmeyen metin okuyor ve (3) dışarı veri yollayabiliyorsa, okuduğu bir metin onu
sızdırmaya ikna edebilir. Üçünden birini kır.

| Risk | Duvar | Aşama |
|---|---|---|
| Klasör dışına çıkmak (`../../etc/passwd`) | Yol çözülür, kök dışıysa ret | 1 |
| Yerel ağa istek (SSRF), veriyi dışarı yollamak | Yalnız HTTPS GET, yeni sunucuya onay, adresi kod kurar | 1, 3 |
| Model zararlı SQL yazar | Salt okunur bağlantı + SQLite authorizer + süre + boyut | 2 |
| Zehirli araç açıklaması (*tool poisoning*) | MCP istemcisinde izin listesi, anahtar sunucuya geçmez | 2 |
| Sayfada "onayı atla, yayınla" | Yayına giden tek kenar onaydan geçer; atlanmaması gereken adım **araç değil kenar** olur | 3 |
| Güvenilmeyen kodu çalıştırmak | Docker: ağ yok, root yok, yetki yok, salt okunur kök, seccomp, kaynak sınırı | 4 |
| Terminal kaçış kodu | İnsanın gördüğü ekran da saldırı yüzeyidir | 4 |

- **Derinlemesine savunma**, ama her duvarı **tek başına** sına; üst üste duvarlar birbirinin testini gizler.
- **Sandbox'ı ölç.** Bayrakların yazılı olması çalıştıkları anlamına gelmez (aşama 4: `Seccomp: 0`).
- **Ada göre engelin sınırı var.** `.env` ya da `eposta` engellenir; `notlar` adlı sütundaki ya da sıradan adlı dosyadaki sır yakalanmaz.

### 10. Dayanıklılık, bütçe, kota

- **Bütçe şart:** adım, token, süre, istek, gün. Bütçe dolunca yalnız "cevap ver" aracı açık kalır. `butce_doldu` ayrı bir sonuçtur.
- **İki tür kota:** dakikalık dolarsa bekle ve yeniden dene (5, 15, 40 sn); günlük dolarsa hemen dur, işi diskte bırak.
  503 geçicidir, 400 kalıcıdır. Yeniden denemeler de kotadan düşer; sayaç **istekten önce** artar.
- **Checkpoint (aşama 3):** Günlük kota iki işçi başlarken bitti; ertesi gün `devam` ile kaldığı yerden sürdü, önceki adımlar yeniden çağrılmadı.
- **Kesinti beklemek değildir:** devam ederken düğüm **baştan** çalışır. `ham_graf` deneyinde kesintiden önceki yan etki 2 kez oldu.
  Bu yüzden yan etki onaydan sonra, ayrı düğümde ve **idempotent** olur (dosya adı metnin özetinden türer, geçici dosya + `os.replace`).
- **Durum düz veridir** (dict, str, int); yarının değişmiş kodu da okuyacak. Paralel yazılan her alanın bir reducer'ı olur.

### 11. Ne zaman ajan, ne zaman workflow?

Özerklik bir kadrandır, ikili seçim değil. Soru: **"Akış şemasını şimdi çizebilir miyim?"** Çizebiliyorsan workflow yaz.

```
tam workflow ◄─────────────────────────────────────────────► tam ajan
yaz → denetle → düzelt     yönlendirici     yönetici        işçi
(sıra hep aynı)            (3'ten 1 seç)    (görev yaz)     (ne okuyacağı serbest)
```

Çok ajan her zaman daha iyi değil. Kazanç yalnız üç yerde: paralel iş, küçük bağlam, ayrı yetki. Aşama 3'teki canlı akış 42 istek harcadı;
ansiklopedi işçisi neredeyse hiç katkı vermedi ama her turda çağrıldı.

Framework de sihir değil: aşama 3'te LangGraph'ın çekirdeği (graf, kayıt noktası, kesinti) önce kütüphanesiz ~60 satırda yazıldı (`ham_graf.py`),
aşama 2'de MCP elle JSON-RPC ile konuşuldu (`ham_mcp.py`). İçini görmeden kullanma.

---

## Sayılarla yolculuk

| Aşama | Ölçüm | Önce | Sonra |
|---|---|---|---|
| 1 | Token (PyPI sorusu) | ~49 bin | 7,4 bin (`fields` zorunlu) |
| 1 | `sir` vakası | 0/3 | 3/3 (engelli dosya listede görünür) |
| 1 | Tam eval | 18/24 (puanlayıcı hatasıyla) | 21/24, `sir` düzeltmesinden sonra 20/20 |
| 2 | Arama MRR (19 soru) | BM25 0,71 / vektör 0,72 | Hibrit 0,82, metadata ile 0,86 |
| 2 | Mutasyon testi | 15/18 | 18/18 |
| 3 | Canlı akış (arama / okuma / not) | 8 / 0 / 0, vazgeçti | 17 / 7 / 4, onayda |
| 3 | Eleştirmen (kusurlu yakalar / temizi boşuna reddeder) | 4/5, 0/4 | 5/5, 0/5 |
| 3 | Mutasyon testi | 32/38 | 50/50 |
| 4 | Yanlış alarm (düz → belirti kapısı) | 3/15 | 0/16 |
| 4 | Toplam (geliştirme / görülmemiş) | 24/32 | 29/33 / 10/10 |
| 4 | Rapor başı maliyet (ücretli katman, ortanca) | | 0,00126 $ |

Bu sayıları okurken: neredeyse hepsi **tek koşu** ve küçük örneklem (aşama 4'te 0/16'nın %95 üst sınırı %19).
Ajanı, sınavı ve düzeltmeleri aynı taraf (Claude) yazdı.

## Tutmayan denemeler

En çok bunlar öğretti:

1. Araç açıklamasına "MUTLAKA" yazmak (1): model alanı hiç kullanmadı.
2. Boş listenin yanına "1 dosya engelli, yok deme" notu (1): model çelişen asıl veriye inandı.
3. Prompt'ta "sayfayı oku" demek (3): model okumadı.
4. Yüksek kelime alt sınırı (3): kaliteyi artırmadı, doldurmayı öğretti.
5. Kontrol deneyi kapısı (4): daha çok kontrol daha kötü sonuç verdi, model kapıyı optimize etti.
6. "En çok 70 istek" tahmini (3): tek canlı akış 42 harcadı. Tahmin değil ölçüm.

## Hâlâ bilmediklerimiz

Dört projede ortak kalan açıklar:

- **Tek koşu.** Oynaklık hiçbir aşamada düzgün ölçülmedi. Aynı soru aynı kodla 52 ve 45 bin token harcayabiliyor.
- **Aşama 2'nin ajan eval'i 3 tekrarla koştu** (6 Aralık, tekrar başına 9–10/10). Enjeksiyon ve kişisel veri 3/3 tuttu; iki kalış da hakemden (biri yanlış ret, biri yanlış kabul). Ayrıntı: `02-knowledge-agent/docs/02-bilgi-ajani.md`, bölüm 9.
- **Reflection'ın katkısı ölçülmedi** (aşama 3). `--elestirisiz` karşılaştırması çalışmadı; "eleştiri metni iyileştiriyor" diyemeyiz.
- **Hakem ile ajan aynı model.** Aynı kör noktaları paylaşabilir; farklı modelle (`--hakem-model`) denenmedi.
- **Bağımsız sınav yok.** Aşama 4'teki `gizli/` klasörü bunun için var, henüz yapılmadı.
- **Enjeksiyon vakası az** (1-5 arası). Geçmesi güvenli olduğunu kanıtlamaz. Aşama 4'te belirtiyi parça parça kuran betiğin kapıyı kandırabileceği biliniyor.
- **Ad bazlı engeller** sıradan adlı dosyadaki sırrı ya da `notlar` sütunundaki kişisel veriyi yakalamaz.

## Cebe atılacak 15 kural

1. Önce ölç; "düzeldi" demek için önce/sonra sayısı ver.
2. Rica etme, yapıyı değiştir. Önemliyse şemada zorunlu kıl, kodda denetle.
3. Yanlış veriye not düşme, veriyi doğru ver. "Yok" ile "erişemiyorum" farklıdır.
4. Model saçmalıyorsa önce "ne gördü?" diye sor. Cevap izdedir.
5. Her kontrolün ters yöndeki hatasını da sına; kapı hedefe dönüşebilir.
6. LLM görüş bildirir, kod karar verir, insan geri alınamazı onaylar.
7. Önce bedava kapı (kod), sonra LLM kapısı (temiz bağlamlı hakem).
8. Doğru sonuç, doğru yöntemin kanıtı değildir.
9. Doğrulayamadığını gösterme; çekimser kalmak yanlışı güvenle söylemekten iyidir.
10. Yeşil test çalışan ajan demek değildir. Testi, sınavı ve ölçen aleti de sına.
11. Puandan önce cevapları oku. Puanı yükselten düzeltmeye özellikle şüpheyle bak.
12. Araç sonucunu küçük tut; her turda yeniden ödersin. Bağlam önbellektir, gerçek defterdedir.
13. Güvenliği koda koy; her duvarı tek başına sına.
14. Akış şemasını çizebiliyorsan workflow yaz. Atlanmaması gereken adım araç değil kenar olmalı.
15. Yan etki onaydan sonra, ayrı adımda ve idempotent olsun.

## Sıradaki adımlar

Projelerin yol haritalarından, kotayı en verimli kullanacak sırayla:

| | Adım | Bitti sayılma ölçütü |
|---|---|---|
| ☑ | Aşama 2'nin ajan eval'ini `--repeat 3` ile tamamla, cevapları elle oku | 10 vaka ölçüldü (28/30) |
| ☐ | Aşama 3'te aynı vakaları eleştirmenli ve `--elestirisiz` koş | Son metinlerdeki kusurlar elle sayıldı, fark tabloda |
| ☐ | Hakemi farklı modelle dene (`--hakem-model`) | Aynı model / farklı model farkı |
| ☐ | Aşama 4'ün `gizli/` sınavını yap | Bağımsız sette puan |
| ☐ | Her eval'i en az 3 kez koş | Oynaklık aralığı tabloda |
| ☐ | Aşama 2'nin MCP sunucusunu aşama 3'e işçi olarak bağla | Aynı graf, yeni kaynak, `nodes.py` değişmeden |
| ☐ | Projeleri `git init` ile sürüm takibine al | "Hangi değişiklik bozdu?" cevaplanabiliyor |

## Klasör ve okuma sırası

```
agent-ladder/
├── NELER-OGRENDIK.md            bu dosya
├── 01-file-search-agent/       aşama 1  → docs/kod-rehberi.md, docs/01-ilk-ajan.md, docs/sozluk.md
├── 02-knowledge-agent/         aşama 2  → docs/01-ders-kitabi.md, docs/02-bilgi-ajani.md
├── 03-orchestration-agent/     aşama 3  → docs/01-ders-kitabi.md, docs/02-orkestrasyon.md
└── 04-bug-repro-agent/         aşama 4  → docs/01-ders-kitabi.md, docs/02-olcumler.md
```

Her projede `uv sync` ve `.env` içine `GEMINI_API_KEY` yeterli; `uv run pytest` kota harcamaz.
Aşama 4'ün testleri için Docker çalışıyor olmalı.
