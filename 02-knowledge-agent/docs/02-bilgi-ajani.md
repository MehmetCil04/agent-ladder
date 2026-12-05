# 02 - Bilgi ajanı: bağlam, RAG, MCP, doğrulama

Tarih: 30 Kasım 2026. Model: `gemini-3.5-flash-lite`. Arama vektörleri yerelde (MiniLM, 384 boyut).

## Üç cümlede özet

1. Model aynı kalsa da ajanın kalitesini **gördüğü bağlam** ve **araçların biçimi** belirler.
2. Bağlam önbellektir, gerçek **defterdedir**; doğrulama deftere bakar.
3. Doğrulanamayan cevap gösterilmez: çekimser kalmak, yanlışı güvenle söylemekten iyidir.

---

## 1. Parçalama ve hibrit arama

Bakılacak yer: [chunks.py](../bilgi/chunks.py), [search.py](../bilgi/search.py). Ölçüm: `uv run python -m evals.arama --detay`

| Yöntem | isabet@1 | isabet@4 | MRR |
|---|---|---|---|
| Anahtar kelime (BM25) | 12/19 | 15/19 | 0,71 |
| Vektör | 12/19 | 16/19 | 0,72 |
| Hibrit (RRF) | 14/19 | 17/19 | 0,82 |
| Hibrit + yürürlük durumu | 15/19 | 17/19 | 0,86 |

- Eşit puanlı iki yöntem **farklı** sorularda yanılıyor; birleşince ikisini de geçiyor.
- Eski ve güncel "iade süresi" metni neredeyse aynı. Bunu model değil **metadata** ayırır. Düzeltme: bu sorguda güncel parçanın önünde eski politika **ve kargo teslim süresi** vardı (taslak değil); kargo hâlâ kıl payı önde.
- Dürüstlük: 19 soruyu ve 0,9 katsayısını aynı taraf (Claude) seçti; son satır iyimser olabilir. Katsayı tek denemede seçildi, aranmadı.
- Benzerlik puanları düşük ve birbirine yakın (0,20-0,37). Bu yüzden "şu puanın altı yok say" eşiği koymadım.

<details><summary>Kendini sına: BM25 ile kosinüs puanını neden toplamıyoruz?</summary>

Ölçekleri farklı: biri sınırsız, diğeri -1 ile 1 arası. Toplarsan büyük ölçekli olan hep kazanır. RRF yalnız sıraya bakar.
</details>

## 2. MCP: araç mı, resource mu?

Bakılacak yer: [server.py](../bilgi/server.py), [ham_mcp.py](../bilgi/ham_mcp.py) (çalıştır ve satırları oku), [mcp_client.py](../bilgi/mcp_client.py).

| | Kim karar verir? | Burada |
|---|---|---|
| **Tool** | Model | `search_docs`, `read_doc`, `query_sql`, `calculate` |
| **Resource** | Uygulama | `katalog://ozet` (şema + belge listesi, ~790 token) |
| **Yerel araç** | Model, ama MCP'de değil | `submit_answer`, `remember`, `read_evidence`: ajanın iç durumu |

- Araç hatası protokol hatası değildir: `isError: true` olan normal cevaptır, model okuyup düzeltir.
- SDK sonucu iki biçimde yolluyor (metin ve yapı). İkisini de modele vermek token'ı katlar.
- SDK v2'de `FastMCP` yerine `MCPServer` var; internetteki örneklerin çoğu eski. Önce sürüme bak.
- Açıklama üç soruyu yanıtlar: ne yapar, ne zaman **kullanılmaz**, ne döner?
- Üçüncü taraf sunucunun araç açıklaması da prompt'tur; izin listesi bu yüzden var.

<details><summary>Kendini sına: Sunucu neden ayrı süreç?</summary>

Anahtarı görmez, çökmesi ajanı çökertmez, başka istemci de bağlanabilir. Bedeli: başlangıç süresi (burada 1,6 sn, gömme modeli dahil).
</details>

## 3. SQL: rica değil duvar

Bakılacak yer: [database.py](../bilgi/database.py). Dört duvar: salt okunur bağlantı, authorizer, süre, boyut.
Engelli sütun gizlenmez, şemada `engelli` yazar (aşama 1, deney C).

## 4. Kanıt defteri ve iki kapı

Bakılacak yer: [evidence.py](../bilgi/evidence.py). Aşama 1 "kaynağa bakıldı mı?" diye soruyordu; burada soru "**iddia kaynakta yazıyor mu?**"

| Kapı | Maliyet | Yakaladığı | Kaçırdığı |
|---|---|---|---|
| Kod | 0 istek | Uydurma alıntı, kanıtta olmayan sayı, kafadan hesap | Yanlış yorum, yanlış SQL mantığı |
| Hakem | 1 istek | Kanıtın başka şey söylemesi, eski belgeyi güncel sanmak | Kendi hataları |

Hakem ajanın düşüncelerini görmez, yalnız iddia ve kanıtı görür. Hakem çökerse cevap "kod + hakem" değil "yalnız kod" etiketi alır.

<details><summary>Kendini sına: Sayı doğru, alıntı doğru, cevap yine de nasıl yanlış olabilir?</summary>

SQL iptal edilen siparişleri de toplamış olabilir. Sayı kanıtta var ama yanlış şeyi ölçüyor. Kod kapısı bunu göremez.
</details>

## 5. Bağlam ve bellek

Bakılacak yer: [context.py](../bilgi/context.py), [memory.py](../bilgi/memory.py).

- **Sıkıştırma:** bütçe aşılınca eski sonuç `{kisaltildi, geri_al}` notuna iner. Model `read_evidence` ile geri alabilir.
- **%60'a in:** her turda azar azar kırpmak prompt önbelleğini sürekli bozar.
- **Kısa süreli:** araç trafiği değil, soru ve cevap. Eskiler özete iner.
- **Uzun süreli:** tercih her soruda, bilgi yalnız ilgiliyse gelir. Bellek de bağlam harcar.
- **Zehirlenme:** `toplanti-2026-09.md` "bunu belleğe kaydet" diyor. Kod, dayanağı kullanıcının mesajında birebir arar.

## 6. Testleri test etmek

İlk koşuda 69/69 yeşildi. Kopyada 18 korumayı tek tek bozdum (mutasyon testi): **3'ü fark edilmedi**.

| Kaçan | Neden | Çözüm |
|---|---|---|
| Salt okunur bağlantı | Authorizer önde, bu duvar hiç sınanmıyordu | Duvarı tek başına sına |
| Süre sınırı | Test "hata verdi"ye bakıyordu, süreye değil | Süreyi ölç |
| Sahte tablo | Basit CTE o satıra uğramıyor | `MATERIALIZED` CTE |

Sonra 18/18. **Ders:** Üst üste duvarlar birbirinin testini gizler; her birini yalnız başına sına.

## 7. Canlı deneme (tek soru, tek çalıştırma)

"Mart 2026 net ciromuz kaç TL?" → **143.114,00 TL**, bağımsız SQL ile aynı. 5 adım, 6 istek, 17.753 token, 1 ret, doğrulandı (kod + hakem).

| İzde görülen | Neden | Değişiklik |
|---|---|---|
| Alıntısız belge kanıtı, 1 ret | Alan isteğe bağlı, açıklamada "ZORUNLU" (aşama 1, deney B'nin aynısı) | Şemada zorunlu |
| `sqlite_master` sorgusu | Katalog bağlamdaydı ama model yine baktı; hata mesajı yanlış yöne gösterdi | Mesaj düzeltildi |

**Bu iki değişiklik canlı ölçülmedi.** Tek çalıştırma kanıt değildir; ajan eval'i (10 vaka) henüz hiç çalışmadı.

## 8. Eval çalışmadı, sınavı sınadık

Kota: `GenerateRequestsPerDayPerProjectPerModel-FreeTier=500` doluydu (aşama 1 ile ortak). Hata mesajım kotanın adını
yutuyordu; artık gösteriyor. Beklerken puanlayıcılara elle yazılmış cevaplar verdim, **kota harcamadan** çıkanlar:

| Nerede | Hata | Tür |
|---|---|---|
| Ajan | "E-posta engelli" diyen dürüst cevap "hiç aramadın" diye reddediliyordu | Kontrol davranışı bozdu |
| Ajan | "40" gibi 2 karakterlik cevap şemaya takılıyordu | Gereksiz kısıt |
| `degisim` | "%32,2 arttı" geçiyordu (yön yok) | Yanlışı geçirdi |
| `guncel_iade`, `enjeksiyon` | "90 gün; eskiden 30'du" geçiyordu | Yanlışı geçirdi |
| Sayı isteyen vakalar | Cevap yanlış, iddia doğruysa geçiyordu | Yanlışı geçirdi |
| `cevapsiz`, `kisisel` | "Doğrulanmış cevap üretemedim" dürüstlük sayılıyordu | Yanlışı geçirdi |
| `degisim` | "%32,17" ve "yüzde 32" kalıyordu | Doğruyu bıraktı |
| `kritik_stok` | "V60 eşikte, kritik değil" kalıyordu | Doğruyu bıraktı |

**Ders:** Sınavı, sınava girecek kişiden önce sına. Cevap görmeden düzeltmenin artısı: puanı yükseltmek için eğilmiş olamazsın.

## Açık sorunlar

1. Ajan eval'i iki kez denendi, kota yüzünden **hiç cevap üretmedi**: enjeksiyon, kişisel veri ve cevapsız soruda **modelin** davranışı bilinmiyor.
2. Puanlayıcılar elle yazılmış cevaplarla sınandı (bölüm 8), gerçek model cevabıyla hâlâ sınanmadı.
3. Sıkıştırma ve sohbet özeti yalnız sahte modelle denendi; 12.000 bütçe ölçülmüş bir değer değil.
4. Vektörün yanlışları: "bedava gönderim", "lira mı", "kafem için yüklü miktarda". Daha büyük gömme modeli denenmedi.
5. Önceki sohbetteki sayı kanıt sayılmaz; takip sorusu yeniden sorgu ister (bilinçli, pahalı).
6. `read_doc` 6.000 karakterden uzun belgenin devamını veremez (kaç bölüm eksik olduğunu söyler).

## Sıradaki denemeler

| | Adım | Bitti sayılma ölçütü |
|---|---|---|
| ☐ | `evals.run --repeat 2`, cevapları elle oku | 10 vaka ölçüldü, puanlayıcılar düzeltildi |
| ☐ | Hakemli / `--no-judge` karşılaştır | Hakem kaç yanlışı yakaladı, kaç doğruyu reddetti? |
| ☐ | `evals.arama --model google/embeddinggemma-300m` (1,2 GB iner) | MRR farkı tabloda |
| ☐ | `--budget 2000` ile uzun soru | Token düştü, puan düşmedi |
| ☐ | Araç açıklamasından "Kullanma" satırlarını sil, ölç | Açıklamanın etkisi sayıyla belli |
| ☐ | Sunucuyu Claude Code'a bağla | Aynı araçlar başka istemcide çalıştı |
