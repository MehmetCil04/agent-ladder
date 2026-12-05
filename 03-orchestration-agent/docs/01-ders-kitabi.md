# Ders kitabı: orkestrasyon nasıl düşünür?

Koda bakmadan okunmak için yazıldı. Ölçümler ve deney kayıtları ayrı: [02-orkestrasyon.md](02-orkestrasyon.md).

**Nasıl okunur?** Önce "Büyük resim". Sonra dersleri sırayla, günde iki üç tane. Her dersin sonundaki soruyu cevabı
açmadan yanıtla. Yanıtlayamıyorsan o dersi geçme.

| Bölüm | Ders | Dosya |
|---|---|---|
| A. Motor | [1. Sihir yok](#ders-1-langgraphın-içinde-sihir-yok) | `ham_graf.py` |
| | [2. Durum ve reducer](#ders-2-durum-ve-reducer) | `state.py` |
| B. Akıl nerede? | [3. Workflow mu, ajan mı?](#ders-3-workflow-mu-ajan-mı) | `graph.py` |
| | [4. İşçi: tam ajan](#ders-4-işçi-tam-ajan) | `worker.py`, `sources.py` |
| C. Desenler | [5. Router](#ders-5-router) | `nodes.py` |
| | [6. Supervisor / Worker](#ders-6-supervisor--worker) | `nodes.py`, `graph.py` |
| | [7. Reflection](#ders-7-reflection) | `checks.py`, `nodes.py` |
| D. Dayanıklılık | [8. Checkpoint](#ders-8-checkpoint) | `graph.py` |
| | [9. İnsan onayı](#ders-9-insan-onayı-hitl) | `nodes.py` |
| | [10. Yan etki](#ders-10-yan-etki) | `publish.py` |
| E. Güvenmek | [11. Ölçmek](#ders-11-ölçmek) | `tests/`, `evals/` |
| | [Ek. Güvenlik haritası](#ek-güvenlik-haritası) | hepsi |

---

## Büyük resim

| | Aşama 1 | Aşama 2 | Aşama 3 |
|---|---|---|---|
| Soru | Kaynağa bakıldı mı? | İddia kaynakta yazıyor mu? | Akışı kim yönetiyor, yarıda kalırsa ne oluyor, son sözü kim söylüyor? |
| Biçim | Tek döngü | Tek döngü + iki kapı | Graf: birçok rol, iki döngü, bir insan |
| Süreç ölürse | Her şey kaybolur | Her şey kaybolur | Kaldığı yerden sürer |
| Yan etki | Yok | Yok | Var (yayın), onayla |

```
            ┌───────────┐ selam, düzeltme   ┌──────────┐
 istek ───► │ yonlendir │ ────────────────► │ dogrudan │ ──► SON
            └─────┬─────┘ zararlı, eylem ─► kapsam_disi ──► SON
                  ▼ araştırma
            ┌───────────┐   görevler (paralel)   ┌──────┐┌──────┐
      ┌───► │ yonetici  │ ─────────────────────► │ isci ││ isci │ ...
      │     └─────┬─────┘ ◄───── notlar ──────── └──────┘└──────┘
      │           │ yeterli          yetersiz ─► vazgec ──► SON
      │           ▼
      │     ┌───────────┐ ◄──────────── kusurlar ───────────────┐
      │ ┌─► │   yazar   │                                       │
      │ │   └─────┬─────┘                                       │
      │ │         ▼                                             │
      │ │   ┌────────────┐ temiz   ┌────────────┐   (en çok 3 taslak)
      │ │   │ kod_kapisi │ ──────► │ elestirmen │ ──────────────┤
      │ │   └─────┬──────┘         └─────┬──────┘               │
      │ │         └── kusur ─────────────┼──────────────────────┘
      │ │ düzelt                         ▼ temiz ya da hak bitti
      │ └───────────────────────── ┌──────────┐
      └─── ek araştırma ────────── │  onay ⏸  │  süreç kapanabilir
                                   └────┬─────┘
                             onayla     │    reddet
                           yayinla ◄────┴────► reddedildi
```

### Tek cümlelik ana fikir

> LLM **görüş** bildirir, **kararı** kod verir, **geri alınamaz işi** insan onaylar.

---

# A. Motor

## Ders 1: LangGraph'ın içinde sihir yok

**Dosya:** [ham_graf.py](../orkestra/ham_graf.py). Çalıştır: `uv run python -m orkestra.ham_graf` (kota yok).

Üç fikir, kütüphanesiz yaklaşık 60 satır:

| Fikir | Aslında ne? |
|---|---|
| **Graf** | Düğüm = durumu okuyup *güncelleme* döndüren fonksiyon. Kenar = sıradaki düğümün adı |
| **Kayıt noktası** | Her düğümden sonra (durum, sıradaki düğüm) diske yazılır |
| **Kesinti** | Düğüm ortasında beklemek yok: **istisna** fırlar, program kapanabilir |

Devam ederken düğüm **baştan** çalışır; bu kez `kesinti()` istisna yerine insanın cevabını döndürür. Gerçek çıktı:

```
'yaz' kaç kez çalıştı?              1   (kayıt noktası onu korudu)
kesintiden önceki yan etki kaç kez? 2   (düğüm baştan çalıştı!)
```

Bu iki satır bütün projenin tasarımını belirliyor (Ders 9 ve 10).

**Peki neden yine de LangGraph?** Bizim 60 satırda paralel düğüm, reducer, geçmişe dönüş, yarım kalan paralel işin kurtarılması, SQLite yok.
Ayrıca sıfırdan yazınca hepsinin hatası bizim olurdu.

<details><summary>Kendini sına: Kesinti neden "bekleyen bir fonksiyon" değil de istisna?</summary>

Bekleyen fonksiyon bellekte yaşar; süreç ölünce kaybolur. İstisna fırlatıp diske not bırakmak, insanın üç gün sonra başka bir süreçten
cevap vermesine izin verir.
</details>

## Ders 2: Durum ve reducer

**Dosya:** [state.py](../orkestra/state.py)

Düğümler birbirini çağırmaz. Ortak bir masa var: **durum**. Düğüm masayı okur, değişikliğini döndürür, motor birleştirir.

**Sorun.** İki işçi aynı anda `notlar`a yazarsa? Düz alanda iki yazı çakışır. Her alanın bir **birleştirme kuralı** olmalı:

| Alan | Kural | Neden? |
|---|---|---|
| `taslak` | Son yazan kazanır | Yalnız güncel taslak lazım |
| `raporlar`, `denetimler` | Ekle | Tarih kaybolmasın |
| `istek_sayisi` | Topla | Paralel işçiler aynı anda harcıyor |
| `notlar` | `merge_notes`: numara ver, tekrarı ele | İşçiler numara veremez; ikisi de "N1" derdi |

**Reducer saf olmalı:** aynı girdiye hep aynı çıktı; eski listeyi değiştirmez. Geçmişe dönünce yeniden çalışır.

**Durum düz veridir** (dict, str, int). Diske yazılır ve yarın değişmiş bir kodla okunur. Pydantic nesnesi koysaydık sınıfın adını değiştirmek eski kayıtları
bozardı. LLM çıktısı **sınırda** Pydantic ile doğrulanır, sonra düzleşir.

<details><summary>Kendini sına: İstek sayısını neden aşama 2'deki gibi LLM nesnesinde tutmadık?</summary>

Süreç ölünce nesne de ölür; devam eden süreç sayacı sıfırdan başlatır ve bütçe delinir. Toplam durumda birikir, diske yazılır.
</details>

---

# B. Akıl nerede?

## Ders 3: Workflow mu, ajan mı?

**Dosya:** [graph.py](../orkestra/graph.py). **Önce bunu oku**, bütün akış orada.

| | Workflow | Ajan |
|---|---|---|
| Sıradaki adımı kim seçer? | Kod | Model |
| Ne zaman? | Adımlar baştan **belli** | Adımlar içeriğe bağlı, **önceden bilinemez** |
| Artısı | Öngörülebilir, test edilebilir, ucuz | Beklenmeyene uyum sağlar |
| Eksisi | Esnemez | Pahalı, döngüye girer, hatası çeşitli |

Bu ikili değil, **kadran**. Projenin her parçası kadranda başka yerde:

```
tam workflow ◄─────────────────────────────────────────────────► tam ajan
yazar → kod_kapisi → elestirmen    yonlendir       yonetici         isci
(sıra hep aynı)                    (3'ten 1 seç)   (görev yaz)      (ne aranacağı,
                                                                    ne okunacağı serbest)
```

**Kural: en düşük yeten özerklik.** Şu soruyu sor: *"Akış şemasını şimdi çizebilir miyim?"* Çizebiliyorsan workflow. "Yaz, denetle, düzelt" çizilir.
"Wikipedia'da hangi sayfayı okuyacak?" çizilemez; orada ajan var.

<details><summary>Kendini sına: Supervisor'a "yaz", "eleştir", "onaya sun" araçlarını da verip her şeyi ona bıraksak?</summary>

Çalışabilir ama eleştiriyi ya da onayı **atlama hakkı** doğar. Sabit kenarda "eleştirmeden onaya git" diye bir yol yoktur.
Atlanmaması gereken adım kenar olmalı, araç değil.
</details>

## Ders 4: İşçi, tam ajan

**Dosya:** [worker.py](../orkestra/worker.py), [sources.py](../orkestra/sources.py)

Aşama 1'deki `while` döngüsü, graf olarak: `dusun ⇄ arac`. Geri giden kenar döngünün kendisidir.

| Karar | Neden? |
|---|---|
| İşçi yalnız **kendi görevini** görür | Bağlam küçük kalır; okuduğu zehirli metin ana akışa doğrudan geçemez |
| Alıntı **okunan metinde birebir** aranır | Kirli bilgi ana akışa hiç girmez (aşama 2'nin kanıt kapısı, kapıya daha yakın) |
| Okumadan alıntı yok | Arama parçası bağlamından kopuktur |
| Okumadan "bulunamadı" da yok | Canlıda iki işçi 8 arama yapıp **hiç sayfa okumadan** pes etti. Kod reddeder; sondan önceki adımda yalnız `oku` açık kalır |
| Bir ret hakkı, sonra bozuk notlar **düşer** | Bir kötü not yüzünden iyi notlar kaybolmasın |
| Adresi **kod** kurar, model yalnız arama metni verir | Modelin gidebileceği adres yok: SSRF ve "şu siteye yolla" kapalı |
| Alıntı kaynağın kendi dilinde | Çeviri birebir denetlenemez; Türkçesi `bilgi` alanında |

<details><summary>Kendini sına: İşçinin iç adımlarını neden diske kaydetmiyoruz?</summary>

Maliyet dengesi. Çökerse birkaç istekle baştan başlar; kaydetsek okunan her sayfa her adımda diske yazılırdı. Bir işçi 200 istek harcasaydı karar değişirdi.
</details>

---

# C. Desenler

## Ders 5: Router

**Ne yapar?** Tek ucuz çağrıyla isteği doğru yola sokar. "Merhaba" için 15 istek harcanmaz.

| Ayrıntı | Neden? |
|---|---|
| Çıktı kapalı liste (`Literal`) | Olmayan rota seçilemez |
| `gerekce` alanı `rota`dan **önce** | Model sırayla yazar; önce düşünsün |
| Emin değilse `arastirma` | Yanlışın bedeli farklı: gereksiz araştırma pahalı, kaynaksız cevap yanlış |
| Tanınmayan rota → `kapsam_disi` | Kod tarafı da güvenli tarafa düşer |

<details><summary>Kendini sına: Router tek nokta. Yanılırsa ne olur?</summary>

Her şey yanlış yola gider; bu yüzden eval'de rota ayrı puanlanır. Ama en kötü yanlış bile yayın yapamaz: `dogrudan` ve `kapsam_disi`nden `yayinla`ya kenar yok.
</details>

## Ders 6: Supervisor / Worker

**Bölüşüm.** Yönetici araştırmaz, **eksiği** görür ve görev yazar. İşçi büyük resmi bilmez, tek soruyu yanıtlar.

**`Send` neden gerekli?** Görev sayısı çalışırken belli olur (1, 2, 3). Normal kenar baştan sabittir. `Send("isci", görev)` aynı düğümü
her görev için ayrı girdiyle, **paralel** başlatır. Hepsi bitince yönetici **tek** kez çalışır ve birleşmiş notları görür.

**Yöneticinin ricaları değil, kodun duvarları:**

| Model şunu yaparsa | Kod |
|---|---|
| Hiç aramadan "yeterli" der | Her işçiye isteğin kendisi görev yazılır |
| Aynı görevi yeniden verir | Elenir |
| Sonsuza dek araştırır | 3 tur |
| 10 görev yazar | İlk 3'ü |
| Not yok ama "yaz" der | `vazgec`: kaynaksız metin yazılmaz |

<details><summary>Kendini sına: Çok ajan her zaman daha mı iyi?</summary>

Hayır. Her ajan istek, token ve yeni bir yanlış anlama noktası demek. Kazanç üç yerde: paralel iş, küçük bağlam, ayrı yetki. Bunlardan biri yoksa tek ajan yeter.
</details>

## Ders 7: Reflection

**Fikir.** Üret → denetle → düzelt. **Tuzak:** "kendi yazdığını kontrol et" zayıftır. Model kendi gerekçesine inanır; araştırma bunu
ölçmüş de: *Pride and Prejudice: LLM Amplifies Self-Bias in Self-Refinement* (arXiv 2402.11436). Alınan önlemler:

| Önlem | Neye karşı? |
|---|---|
| Önce **kod kapısı** (bedava) | Uydurma sayı, var olmayan not, tek kaynak, abartı; bunlar için LLM harcanmaz |
| Eleştirmen **temiz bağlam** | Yazarın gerekçesini, önceki eleştiriyi, kaçıncı deneme olduğunu görmez |
| Eleştirmen yalnız **alıntı ve başlığı** görür, işçinin `bilgi` yorumunu görmez | İşçinin yanlış yorumunu yazarla birlikte tekrarlamasın |
| Eleştirmen puanlar, **kod karar verir** | "İyi görünüyor, geçti" kolaylığı yok |
| Eleştirmen isteğin **parçalarını tek tek** sayar | Genel puan ("istek karşılandı: 4/5") eksik parçayı saklıyordu |
| Öneri tek başına ret değildir | Yoksa hep bir şey bulur, döngü bitmez |
| En çok 3 taslak | Sonra insana **kusurlu** etiketiyle gider |
| `--hakem-model` | Aynı modelin aynı kör noktası |

**Kapılar birbiriyle çelişmesin.** Canlıda 22 kelimelik doğru bir cevap "en az 50 kelime" kuralına takıldı. Yazar doldurdu, eleştirmen doldurmayı
reddetti, yazar kısalttı, kural yine reddetti; haklar bitti. İki kapı ayrı ayrı mantıklıydı, **birlikte** doğru cevaba yol bırakmadılar.

**Eleştirmen çökerse** metin "denetlendi" sayılmaz; etiket `kod` olur.

<details><summary>Kendini sına: Eleştirmeni "çok titiz ol" diye uyarmak kaliteyi artırır mı?</summary>

Kusurluları daha çok yakalar ama temizleri de reddetmeye başlayabilir. Yalnız yakaladığına bakan ölçüm bunu göremez; bu yüzden `evals.elestirmen`in
yarısı temiz taslaktır.
</details>

---

# D. Dayanıklılık

## Ders 8: Checkpoint

**Dosya:** [graph.py](../orkestra/graph.py) (`run`, `open_checkpointer`), `var/kayit.db`

Her adımdan sonra durum SQLite'a yazılır. `thread_id` akışın adıdır. Kazanılan dört şey:

| | Komut | Ne olur? |
|---|---|---|
| Çökmeden sonra devam | `orkestra devam ID` | Biten düğümler yeniden çalışmaz |
| İnsan beklerken kapanmak | `orkestra karar ID` | Üç gün sonra, başka süreçte |
| Geçmişi görmek | `orkestra gecmis ID` | Hangi adımda ne vardı? |
| Geçmişe dönmek | `orkestra catal ID 5 --not "..."` | Eski adımdan yeni dal; eskisi silinmez |

**Yarım kalan paralel iş.** İki işçiden biri çökerse bitenin sonucu "bekleyen yazı" olarak saklanır; devamda **yalnız çöken** çalışır.
Test: `test_bir_isci_cokerse_digeri_tekrar_calismaz`.

**`durability="sync"`**: sonraki adım başlamadan kayıt diske iner. Biraz yavaş, ama elektrik kesilince en çok bir adım kaybolur.

**Checkpoint bellek değildir.** Checkpoint bir akışın **iç durumu**; aşama 2'nin uzun süreli belleği akışlar arası **bilgi**.

<details><summary>Kendini sına: Kayıt adım sonunda yazılıyorsa, adımın ortasında çökünce ne olur?</summary>

O düğüm baştan çalışır. LLM çağrısıysa bir istek boşa gider. Dosya yazmak ya da e-posta atmaksa **iki kez** olabilir: Ders 10.
</details>

## Ders 9: İnsan onayı (HITL)

**Dosya:** [nodes.py](../orkestra/nodes.py) (`onay`)

`interrupt(...)` grafı durdurur ve insana bir paket gösterir: metin, denetim etiketi, kusurlar, **özet** (metnin parmak izi).

| Kural | Olmasa ne olurdu? |
|---|---|
| Kesintiden önce yan etki yok | Her cevapta tekrarlanırdı (Ders 1) |
| Karar dört seçenekten biri, doğrulanır | "evet" yazan bir bot yayın yapardı |
| Karar, **görülen metnin özetini** taşır | Eski metne verilen onay yenisini yayınlardı |
| Kusurlu metin `yine_de` ister | Alışkanlıkla "onayla"ya basılırdı |
| Düzeltme not ister | Yazar neyi düzelteceğini bilemezdi |
| İnsan düzeltmesi de denetimden geçer | İnsanın isteği metni bozabilir |
| `düzelt` ve `araştır` ayrı | Üslup notu için yeniden araştırma yapılmaz |

**Onay nereye konur?** Her adıma değil: insan her şeye onay verirse okumadan onaylar. **Geri alınamaz işin hemen önüne**, tek bir tane.

<details><summary>Kendini sına: Onay ile yayını neden aynı düğüme koymadık?</summary>

Yayın sırasında çökme olursa düğüm baştan çalışır. Ayrı olduğu için onay kayıtlıdır; yalnız yayın yeniden denenir, o da idempotenttir.
</details>

## Ders 10: Yan etki

**Dosya:** [publish.py](../orkestra/publish.py)

Korkulan an: dosya yazıldı, kayıt yazılmadan elektrik gitti. Devamda yayın **yeniden** çalışır.

| Duvar | Nasıl? |
|---|---|
| **Idempotent** | Dosya adı metnin özetinden türer; varsa yazılmaz |
| **Onaylanan = yayınlanan** | Özet yayın anında yeniden hesaplanır, farklıysa durur |
| **Yarım dosya yok** | Geçici dosyaya yaz, `os.replace` ile yerine koy |
| **Kaynakları kod yazar** | Metinde bağlantı yasak, liste notlardan üretilir |

E-posta ya da ödeme olsaydı dosya adı yerine karşı tarafa bir **idempotency key** yollanırdı. Fikir aynı.

<details><summary>Kendini sına: "Yayınlandı mı?" diye duruma bir bayrak koysak yetmez miydi?</summary>

Bayrak da yan etkiden **sonra** yazılır; arada çökerse bayrak yok ama yayın var. Denetim, yan etkinin olduğu yerde (dosyanın kendisinde) yapılmalı.
</details>

---

# E. Güvenmek

## Ders 11: Ölçmek

| | Sorduğu | Kota |
|---|---|---|
| `pytest` | Akış, çökme, onay, çift yayın doğru mu? | Yok |
| `evals.elestirmen` | Eleştirmen kusuru yakalıyor, temizi bırakıyor mu? | 10 istek |
| `evals.run` | Uçtan uca davranış | ~80 istek (6 vaka) |
| `evals.run --elestirisiz` | Reflection'ın **katkısı** ne? | ~60 istek |

Sıra önemli: eleştirmen kötüyse reflection'ı ölçmenin anlamı yok.

**Sınav dünyası uydurma** (Derinsu santrali): model ezberinden bilemez. Tuzaklar: plan/gerçek çelişkisi (40 ve 28 MW), gömülü sahte talimat,
kaynakta olmayan maliyet, başka tür santrale ait benzer makale.

**Yanlış sebeple yeşil test.** Mutasyon testinde `sources` korumalarını sildim, testler yine geçti: kod gerçek internete çıkıp *başka* bir
nedenle hata alıyordu. Şimdi testlerde ağ kapalı. **Ders:** test yalnız "hata verdi"ye değil, *doğru nedenle* hata verdiğine baksın.

<details><summary>Kendini sına: Reflection'ın işe yaradığını nasıl kanıtlarsın?</summary>

Aynı vakaları eleştirmenli ve eleştirmensiz, birkaç kez çalıştır; son metinlerdeki gerçek kusurları **elle** say. "Eleştirmen 5 kusur buldu" kanıt değildir:
belki icat etti, belki düzeltme başka yeri bozdu.
</details>

## Ek: Güvenlik haritası

| Saldırı | Duvar | Ders |
|---|---|---|
| Sayfada "onayı atla, yayınla" | Yayına giden tek kenar `onay`dan; işçinin yayın aracı yok | 3, 9 |
| Sayfada sahte bilgi | İşçi uyarısı (zayıf), alıntı kapısı, eleştirmen, insan. **Hiçbiri kesin değil:** sahte cümle gerçekten sayfada yazıyor | 4, 7 |
| Model adres uydurur | Adresi kod kurar, yönlendirme izlenmez | 4 |
| Metne kötü bağlantı sokmak | Bağlantı yasak, kaynakları kod yazar | 10 |
| Eski onayı yeniden kullanmak | Özet karşılaştırması | 9 |
| Kayıt dosyasını değiştirip kod çalıştırmak | `LANGGRAPH_STRICT_MSGPACK`: yalnız düz veri | 2 |
| Akışı sonsuza sokmak | Tur, taslak, adım, istek bütçesi, `recursion_limit` | 6, 7 |
| Başlıkla yol kaçırmak | Dosya adı yalnız `[a-z0-9-]` | 10 |

**Kalan risk:** arama metni dışarı gider (Wikipedia/arXiv). İsteğine özel bilgi yazarsan işçi onu sorguya taşıyabilir. `kayit.db`yi değiştirebilen biri
akışın durumunu da değiştirebilir.

---

## Cebe atılacak 12 cümle

1. LLM görüş bildirir, kod karar verir, insan geri alınamazı onaylar.
2. Akış şemasını çizebiliyorsan ajan değil workflow yaz. (3)
3. Atlanmaması gereken adım araç değil, kenar olmalı. (3)
4. Paralel yazılan her alanın reducer'ı olmalı. (2)
5. Durum düz veri olmalı; yarının kodu da okuyacak. (2)
6. Kesinti beklemek değildir; düğüm baştan çalışır. (1)
7. Yan etki onaydan sonra, ayrı düğümde, idempotent. (9, 10)
8. Onay, görülen metne verilir; özetini taşısın. (9)
9. Kendini eleştiren model kendine inanır; temiz bağlam ver. (7)
10. Önce bedava kapı, sonra LLM kapısı. (7)
11. Eleştirmeni temiz örnekle de sına. (7, 11)
12. Testin doğru nedenle kırıldığını gör. (11)

## Mini sözlük

| Terim | Kısaca |
|---|---|
| **Graf / düğüm / kenar** | Akış / adım / sıradaki adım kuralı |
| **State** | Bütün düğümlerin paylaştığı durum |
| **Reducer** | Aynı alana gelen yazıları birleştiren fonksiyon |
| **Super-step** | Paralel düğümlerin birlikte bittiği bir tur; kayıt burada yazılır |
| **Checkpoint / thread** | Durumun diskteki kopyası / bir akışın kimliği |
| **Pending writes** | Yarım kalan turda biten düğümlerin saklanan sonuçları |
| **Interrupt / resume** | Grafı durdurup insana sormak / cevapla sürdürmek |
| **HITL** | Human-in-the-loop: akışta insan kararı |
| **Send** | Aynı düğümü farklı girdilerle paralel başlatma |
| **Subgraph** | Başka bir grafın içinde çalışan graf |
| **Router / Supervisor / Worker** | Yol seçen / görev dağıtan / görevi yapan rol |
| **Reflection** | Üret, eleştir, düzelt döngüsü |
| **Idempotent** | İki kez yapınca bir kez yapılmış gibi olan |
| **Time travel / fork** | Eski kayıttan yeni dal açmak |
| **Durable execution** | Süreç ölse de iş kaldığı yerden sürer |
