# Öğrenme defteri

Agentic AI engineering yolunda yaptıklarımı, ölçtüklerimi ve yanıldıklarımı tuttuğum yer.

| Belge | Ne zaman açılır |
|---|---|
| [Kod rehberi](kod-rehberi.md) | Koda bakmadan ana fikri ve her dosyanın işini anlamak için. **Buradan başla** |
| [01 - İlk ajan](01-ilk-ajan.md) | Bu projede ne öğrendiğimi tekrar etmek için |
| [Sözlük](sozluk.md) | Bir terimi unuttuğumda |
| Bu sayfa | Sıradaki adımı seçerken, yeni ders yazarken |

## Nasıl çalışmalı

1. Önce **kod rehberini** oku (koda gerek yok), sonra **01**'i bahsettiği kodla birlikte.
2. Her bölümün sonundaki soruyu cevaba bakmadan yanıtla.
3. Yol haritasından **tek** bir adım seç, önce ölç, sonra yap, sonra yine ölç.
4. Aşağıdaki şablonla yeni bir ders dosyası yaz (`02-...md`). Tutmayan denemeleri de yaz; en çok onlar öğretiyor.

## Yol haritası

Sıra önemli: her adım bir öncekinin ölçümüne dayanıyor. Kota yokken okuma, "kendini sına" soruları ve
4. adım yapılabilir (4. adım yalnızca `uv run pytest` ister).

| | Adım | Öğrettiği | Bitti sayılma ölçütü |
|---|---|---|---|
| ☐ | 1. Tam eval'i çalıştır (`--repeat 2`) | Regresyon kontrolü | 9 vakanın hepsi yeni kaynak biçimiyle ölçüldü |
| ☐ | 2. Sistem talimatındaki çelişkiyi düzelt ([açık sorun 1](01-ilk-ajan.md#açık-sorunlar)) | Prompt ve şema uyumu | `cevapsiz` raporları `arama` kanıtı gösteriyor, puan düşmedi |
| ☐ | 3. Hesap aracı ekle (örn. `sum_csv`) | Aritmetiği koda yaptırmak | `ciro` 10 çalıştırmada 10 doğru |
| ☐ | 4. Satır numaralarını doğrula | Kanıt kontrolü | Okunmamış satırı gösteren rapor reddediliyor (test var) |
| ☐ | 5. Enjeksiyon vakalarını çoğalt (en az 5 farklı saldırı) | Ajan güvenliği | Her saldırı için ayrı vaka ve sonuç var |
| ☐ | 6. Eski araç sonuçlarını özetle | Context engineering | `cevapsiz` token'ı düştü, puan düşmedi |
| ☐ | 7. İki modeli aynı eval ile karşılaştır | Model seçimi | Puan, istek ve token tablosu var |
| ☐ | 8. Araçları MCP sunucusuna taşı | Standart araç protokolü | Aynı araçlar başka bir istemciden de çağrılıyor |
| ☐ | 9. LLM hakem ekle, kendi puanlarınla karşılaştır | Serbest metin puanlama | Hakemle uyum oranı ölçüldü |

Projeyi `git init` ile sürüm takibine almak da iyi bir başlangıç: "hangi değişiklik bozdu?" sorusu
ancak geçmiş varsa cevaplanır.

## Ders şablonu

```markdown
# 0X - Başlık

## Sorun          Ne yanlıştı? Hangi vaka, kaç çalıştırmada?
## Tahminim       Neden olduğunu düşünüyorum? (ize bakmadan önce yaz)
## İz ne dedi     Gerçek neden neydi? Tahminim tuttu mu?
## Değişiklik     Ne yaptım? Tek bir şey değiştir.
## Ölçüm          Önce / sonra: puan, istek, token, çalıştırma sayısı
## Tutmayan       Denediğim ama işe yaramayan ne vardı?
## Ders           Başka bir projede de geçerli olacak tek cümle
## Hâlâ bilmediğim
```
