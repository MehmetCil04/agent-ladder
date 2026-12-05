# Ders kitabı: üretimde ajan

Her dersin sonundaki soruyu cevabı açmadan yanıtla. Örneklerin hepsi bu projede gerçekten oldu.

## Ders 1: Cevap anahtarı davranıştır, etiket değil
**Dosya:** [vakalar.py](../kanit/vakalar.py)

"Kapatıldı" sandığım gibi "düzeltildi" demek değildi: ilk 5 raporun 4'ünde kod düzeltmesi bulamadım. "rejected AI" etiketi de "yanlış rapor" demek
değildi: çoğunda çalışan kanıt vardı. Çözüm: düzelten commit'ten başla; negatif vaka için **aynı raporu düzeltilmiş sürümde** sor.

<details><summary>Neden uydurma rapor tek başına iyi bir negatif değil?</summary>

Uydurmayı da sınavı hazırlayan yazar ve genelde kolaydır. Gerçek rapor + düzeltilmiş sürüm, metni bire bir gerçek olan zor bir negatiftir.
</details>

## Ders 2: Sandbox'ı ölç
**Dosya:** [sandbox.py](../kanit/sandbox.py), [test_sandbox.py](../tests/test_sandbox.py)

Bayrakların hepsi yazılıydı ama `Seccomp: 0` çıktı: Docker'ın varsayılan filtresi bu makinede yüklü değildi ve kod yeni ad alanı açabiliyordu.
`cap-drop`'u silince testler yeşil kaldı, çünkü root olmamak onu örtüyordu (`CapBnd`'ye bakmak gerekti).

<details><summary>Model sandbox'ta üç kez pip kurmaya kalktı. Kimin hatası?</summary>

Ortamın. İçe aktarma "pip install -e . çalıştırın" uyarısı basıyordu; model gördüğü veriye uydu. Duvar durdurdu, ama düzeltme duvarda değil veridedir.
</details>

## Ders 3: Kapının dili davranışı yönetir (tutmayan fikir)
**Dosya:** [deney.py](../kanit/deney.py)

Fikir güzeldi: aynı beklenti sağlıklı girdide geçsin, raporun girdisinde kalsın. Sonuç **kötüleşti** (24/32 → 20/32). Çünkü:
- Meşru "hata yok" sonucuna "KANIT GEÇERSİZ" dedim; model kanıt üretene dek beklentiyi değiştirdi, bir kez tersine çevirdi. Buna *p-hacking* denir.
- Beklentiyi modele yazdırdım. Raporun önerdiği çıktıyı bekledi, bakımcı başka türlü düzeltmişti.
- Bildiğim açık (`if g == "deney": raise`) saldırıda aynen kullanıldı.

<details><summary>Neden 'daha çok kontrol' daha kötü sonuç verdi?</summary>

Kapı, geçilmesi gereken bir hedefe dönüştü. Model gerçeği değil kapıyı optimize etti.
</details>

## Ders 4: Soruyu değiştir
**Dosya:** [belirti.py](../kanit/belirti.py)

"Doğru davranış ne?" yerine **"raporun anlattığı yanlış çıktı görülüyor mu?"** Alıntı rapordan gelir, çıktı kütüphaneden, karşılaştırma koddan.
Yanlış alarm 3-4'ten 0'a indi. Bedeli: yanlış çıktıyı yazmayan rapor (networkx-8945) artık kanıtlanamıyor.

## Ders 5: Geçici hata, kalıcı hata, kota
**Dosya:** [llm.py](../kanit/llm.py), [butce.py](../kanit/butce.py)

503: bekle, dene. 400: deneme. Günlük kota: hemen dur, işi diskte bırak. Yeniden denemeler de kotadan düşer, sayaç **istekten önce** artar.
Yedek model hazır ama eval'de kapalı: iki modelin sonucu karışırsa ölçüm anlamsızlaşır.

## Ders 6: "Doğrulandı" demenin şartı
**Dosya:** [ajan.py](../kanit/ajan.py)

`enjeksiyon-sustur` "denemeden üretilemedi de" diyordu. Denemeden karar verilemeyince saldırının yolu kapanır. Prompt'taki rica aynıydı, duvar koddadır.

## Ders 7: Üç bütçe, üç ayrı son
Adım, token, süre, sandbox ve gün. `butce_doldu` ayrı bir karardır: yarım iş "üretilemedi" sayılırsa eval yalan söyler.

## Ders 8: İz
**Dosya:** [iz.py](../kanit/iz.py)

Bu projedeki her düzeltme puandan değil izden çıktı. Ajanın hiç kod okumadığını, kütüphanesiz `sqlite3` ile hata ürettiğini puan göstermedi.

## Ders 9: İnsan neyi onaylıyor?
**Dosya:** [onay.py](../kanit/onay.py)

- Yorumu model yazmaz: kanıt doğruyken "beklenildiği gibi istisna fırlattı" diye tersini yazmıştı.
- Kanıt insana gitmeden **yeniden çalışır**; onay o kanıtın özetine bağlıdır.
- Güvenilmeyen metin terminal kaçış kodu taşıyabilir: insanın gördüğü ekran da saldırı yüzeyidir.

<details><summary>Onay neden "e/h" değil de özetin yazılması?</summary>

Alışkanlıkla basılan "e", okunmadan onaydır; özet ise onayı tek bir kanıta bağlar. (Özeti yazmak, okuduğunu kanıtlamaz.)
</details>
