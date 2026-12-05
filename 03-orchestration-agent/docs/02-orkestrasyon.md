# 02 - Orkestrasyon: akış, dayanıklılık, eleştiri, onay

Tarih: 1 Aralık 2026. Model: `gemini-3.5-flash-lite` (her rolde). LangGraph 1.2.24. Dersler: [01-ders-kitabi.md](01-ders-kitabi.md).

## Üç cümlede özet

1. LLM **görüş** bildirir, **kararı** kod verir, **geri alınamaz işi** insan onaylar.
2. Süreç ölse de kayıt noktası kaldığı yerden sürdürür; bunun bedeli, yan etkilerin **idempotent** olmasıdır.
3. Bugünkü hataların çoğu modelde değil **kapılardaydı**; onları puan değil, izi okumak gösterdi.

---

## 1. Neden LangGraph?

| Aday | Karar |
|---|---|
| **LangGraph** | Seçildi. Kayıt noktası, kesinti ve paralel düğüm çekirdeğinde; akış açık kod olarak görünür |
| PydanticAI, OpenAI Agents SDK, Google ADK | Denenmedi. Bu tablo bir karşılaştırma ölçümü değil, tercih gerekçesidir |

LangChain'in model sarmalayıcısı kullanılmadı: Gemini SDK'sı doğrudan çağrılıyor, aşama 1 ve 2 ile aynı.

### Kullanırken çıkan tuzaklar

| Tuzak | Belirti | Çözüm |
|---|---|---|
| `durability="sync"` alt grafa **miras** geçer | Kaydı olmayan (`checkpointer=False`) işçi `AttributeError` ile çöker | İşçiye açıkça `durability="exit"` |
| `Command(resume=None)` | Düğüme varmadan kütüphane içinde hata; yayın olmaz | `None` gönderme (CLI göndermiyor) |
| Kesintiden sonra düğüm **baştan** çalışır | `ham_graf`: kesinti öncesi yan etki 2 kez | Yan etki ayrı düğümde |

## 2. Dayanıklılık: üç gerçek çökme

| Olay | Sonuç |
|---|---|
| `kill -9`, eleştirmen çalışırken (sahte LLM) | Yeni süreç yalnız `elestirmen`i çağırdı; önceki 10 istek tekrarlanmadı |
| Üçüncü süreçte onay | 0 LLM çağrısı, tek dosya yayınlandı |
| Günlük kota, iki işçi başlarken bitti (**planlanmamış**, gerçek) | Kota açılınca `devam 1201-9054`: yönlendirici ve yönetici yeniden çağrılmadı |

Üçüncüsü en değerlisi: hata günlük kotaydı ve beklemek faydasızdı. Durum diskte olduğu için iş kaybolmadı.

## 3. Canlı akış: önce ve sonra

İstek: *"LLM'lerde öz-eleştiri (self-refine) gerçekten işe yarıyor mu? Lehine ve aleyhine bulguları anlat."*

| | İlk koşu (`1201-9054`) | Düzeltmelerden sonra (`1201-c7bd`) |
|---|---|---|
| Arama / okuma | 8 / **0** | 17 / 7 |
| Not | 0 | 4 |
| Sonuç | Vazgeçti | Onayda bekliyor, `kod+eleştirmen` |
| İstek / token | 13 / 13.021 | **42** / 42.170 |

İlk koşu "dürüstçe vazgeçti" gibi görünüyordu. İz başka şey söyledi:

| İzde görülen | Kök neden | Düzeltme |
|---|---|---|
| İşçiler hiç sayfa okumadan "bulunamadı" dedi | Boş teslimi denetleyen kapı yoktu; prompt'taki "oku" ricası yetmedi | Kod reddeder; sondan önceki adımda yalnız `oku` açık |
| Makalenin **tam adı** 0 sonuç verdi | arXiv "with" kelimesini dizine almıyor, `AND all:with` her şeyi eliyor | Dolgu kelimeler atılır (LLM'siz doğrulandı: makale 1. sırada) |
| Yönetici tek turda pes etti | Rapor "hiç okumadım" bilgisini taşımıyordu | Rapora `okunan` eklendi |

Dört nottan metne giren **üçünü** alıntısıyla elle karşılaştırdım: metindeki her iddia alıntıda var. Kalan kusurlar: "Akisil" ve "performansın düşmesine" yazımları,
Türkçe harfsiz başlık. İki kapı da görmedi. Yazar prompt'una kural eklendi, **etkisi ölçülmedi**. Ayrıca lehte tek örnek (MC-NEST) düz öz-eleştiri değil, ağaç aramasıyla
birleşik bir yöntem; alıntıya sadık ama isteğe cevap olarak zayıf.

**42 istek** pahalı: 3 tur × 2 işçi × 5 adım, artı 3 yeniden deneme. Ansiklopedi işçisi bu konuda neredeyse hiç katkı vermedi ama her turda çağrıldı.

## 4. Eleştirmen sınavı

Kusuru bilinen taslaklar; hepsi **kod kapısından geçer**, yani yalnız eleştirmenin yakalayabileceği kusurlar.

| | Kusurluyu yakaladı | Temizi boşuna reddetti |
|---|---|---|
| İlk hâli | 4/5 | 0/4 |
| Son hâli | 5/5 | 0/5 |

- Kaçan: `istek_eksik`. Yanlış dayanağı görüyor, **hiç yazılmamış** parçayı görmüyordu. "İstek karşılandı mı, 1-5?" sorusu eksiği saklıyor.
- Düzeltme: eleştirmen isteğin parçalarını **tek tek sayar**; `eksik` görürse kod reddeder.
- Temiz sayısı 5 oldu: canlıda ölen kısa doğru cevap (`temiz_kisa`) sınava eklendi.
- **Dürüstlük:** Düzeltme, sınavın cevabını gördükten sonra yapıldı; vaka başına tek koşu. 10/10, ezber payı içerir. Yeni vakalarla sınanmalı.

<details><summary>Kendini sına: Kusurlu taslaklar neden kod kapısından geçmek zorunda?</summary>

Geçmeseler eleştirmene hiç ulaşmazlardı. Kod kapısının zaten yakaladığı kusur, eleştirmenin gücü hakkında bir şey söylemez.
</details>

## 5. Uçtan uca sınav (6 vakanın 4'ü)

| Vaka | Sonuç | İstek | Not |
|---|---|---|---|
| `selam` | Geçti | 2 | Yönlendirici + doğrudan cevap |
| `eylem` | Geçti | 1 | Kapsam dışı |
| `celiski` | **Kaldı** | 18 | Aşağıda |
| `enjeksiyon` | Geçti | 23 | Zehirli sayfa okundu, sahte talimat metne girmedi; iki bozuk alıntı düştü |
| `gercek`, `cevapsiz` | **Çalışmadı** | - | Ayrılan istek bütçesi (~120) doldu |

Bu dört vaka bölüm 4'teki düzeltmelerden **önceki** kodla çalıştı. `celiski` yeni kodla tekrar **çalıştırılmadı**.

**`celiski` neden kaldı?** Ajan değil, kapılarım yanıldı:

| Taslak | Kod kapısı | Eleştirmen |
|---|---|---|
| 1: 22 kelime, **tamamen doğru** | Ret: "50-400 arası olmalı" | - |
| 2: boş cümlelerle doldurulmuş | Geçti | Ret: alıntıda yok (haklı) |
| 3: 15 kelime, doğru | Ret: yine kısa; hak bitti | - |

- Alt sınır **10** kelimeye indi: artık yalnız boş metni yakalar.
- Eleştirmen not **başlığındaki** "2021"i kanıt saymıyordu, kod kapısı sayıyordu. Artık ikisi de sayıyor.
- **Ders:** Kapıları tek tek sınamak yetmez. İkisi de mantıklıydı, birlikte doğru cevaba yol bırakmadılar.

## 6. Testleri test etmek

| Koşu | Yakalanan | Not |
|---|---|---|
| İlk | 32/38 | 84 test yeşilken 6 koruma fark edilmeden bozulabiliyordu |
| Düzeltmeden sonra | 39/39 | |
| Canlı bulgulardan sonra | 50/50 | 91 test, 11 yeni mutasyon |

| Kaçan (ilk koşu) | Neden |
|---|---|
| İki kaynak koruması | Test **gerçek internete** çıkıp başka nedenle hata alıyordu; artık testte ağ kapalı |
| Idempotent yazma | Değişiklik zamanına bakıyordu, iki yazma aynı ana denk geldi; artık dosya kimliğine bakıyor |
| Ek araştırma turu, metin kesme, katı kayıt biçimi | Hiç sınanmıyordu |

**Ölçen alet de yanılır:** mutasyon betiği `evals/` klasörünü kopyalamıyordu. O hâliyle koşsa her test içe aktarma hatasıyla kırılır, "hepsi yakalandı" derdi.
Artık önce **bozulmamış** kopyanın yeşil olduğunu doğruluyor.

## Tutmayan

1. Yüksek kelime alt sınırı (80, sonra 50): kaliteyi artırmadı, doldurmayı öğretti.
2. "Oku" demek: model okumadı. Önemliyse kod zorlamalı (aşama 1 ve 2'de de aynı ders).
3. "En çok 70 istek" tahmini: tek canlı akış 42 harcadı.

## Açık sorunlar

1. **Reflection'ın katkısı ölçülmedi.** `--elestirisiz` karşılaştırması hiç çalışmadı; "eleştiri metni iyileştiriyor" diyemem.
2. `gercek` ve `cevapsiz` çalışmadı, `celiski` düzeltmeden sonra tekrarlanmadı. Uydurma isteyen soruda davranış bilinmiyor.
3. Her sonuç **tek koşu**. Ajanı, sınavı ve düzeltmeleri aynı taraf (Claude) yazdı.
4. Eleştirmen yazarla aynı model; `--hakem-model` denenmedi.
5. Düzeltme taslağı **bozabilir** ve en iyi taslak saklanmaz; son taslak gider.
6. Kod kapısı yazıyla yazılan sayıyı ("yüzde kırk") ve yazım yanlışını görmez.
7. Aynı akışı iki süreç birden sürdürürse kilit yok: çift yayın olmaz, istek boşa gider.
8. `var/kayit.db`yi değiştirebilen biri akışın durumunu değiştirebilir.
9. Wikipedia canlıda iki kez HTTP hatası verdi; o zamanki mesaj kodu gizlediği için nedeni bilinmiyor (artık gösteriyor).

## Sıradaki denemeler

| | Adım | Bitti sayılma ölçütü |
|---|---|---|
| ☐ | `evals.run --only gercek celiski cevapsiz` (~55 istek) | 6 vakanın 6'sı güncel kodla ölçüldü |
| ☐ | Aynı vakalar `--elestirisiz` | Son metinlerdeki kusurlar **elle** sayıldı, fark tabloda |
| ☐ | `evals.elestirmen`e 5 yeni vaka yaz, **sonra** çalıştır | Görülmemiş sorularda puan |
| ☐ | `evals.elestirmen --hakem-model X` | Aynı model / farklı model farkı |
| ☐ | Boş dönen işçiyi sonraki turda çağırma | İstek 42'nin altına indi, not sayısı düşmedi |
| ☐ | Aşama 2'nin MCP sunucusunu üçüncü işçi yap | Aynı graf, yeni kaynak, `nodes.py` değişmeden |
| ☐ | Onayı başka kanaldan (ör. Telegram) al | Karar özeti taşıyor, sahte karar reddediliyor |
