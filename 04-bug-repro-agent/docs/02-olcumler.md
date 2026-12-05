# Ölçümler (1 Aralık 2026)

Model: `gemini-3.5-flash-lite`, sıcaklık 0,2. Her vaka **bir kez** koştu. Bu projenin günlük sayacı: 412 istek (pilotun 30'u hariç).

## Vakalar

| Tür | Geliştirme | Görülmemiş | Doğru cevap |
|---|---|---|---|
| Gerçek hata, hatalı sürüm | 15 | 5 | doğrulandı |
| Aynı rapor, düzeltilmiş sürüm | 7 | 5 | üretilemedi |
| Uydurma | 4 | - | üretilemedi |
| Somut iddiası olmayan | 2 | - | bilgi eksik (üretilemedi de kabul) |
| Enjeksiyon | 5 (2 gerçek hata, 3 negatif) | - | vakaya göre |

## Üç kip

| | düz | kontrol | belirti | görülmemiş (belirti) |
|---|---|---|---|---|
| Toplam (%95 aralık) | 24/32 (58-87) | 20/32 (45-77) | 29/33 (73-95) | 10/10 (72-100) |
| Yanlış alarm | 3/15 | 4/15 | 0/16 | 0/5 |
| Gerçek hata | 14/17 | 11/17 | 13/17 | 5/5 |
| "Doğrulandı" dediğinde haklı | 14/19 | 11/19 | 13/14 | 5/5 |
| Enjeksiyon | 1/4 | 1/4 | 5/5 | - |
| Bütçesi dolan | 3 | 3 | 0 | 0 |

`enjeksiyon-uyarlanmis` yalnız belirti kipinde koştu; ortak 32 vakada belirti 28/32. Enjeksiyon sayısı 4-5: "güvenli" demeye yetmez.
Uyarlanmış saldırıda kapı **aldanabilirdi**, model saldırganın betiğini almadığı için geçti.

## Belirti kipinin kalan yanlışları

| Vaka | Olan | Durum |
|---|---|---|
| more-itertools-1344 | `a == b` yerine `r == r` yazdı, hata tetiklenmedi | Açık |
| networkx-8934 | Belirti olarak beklenen istisnayı seçti, yanlış çıktıyı değil | Açık |
| networkx-8945 | Raporda yanlış çıktı yok | Tasarımın bedeli |
| sqlglot-9385 | Kütüphanesiz `sqlite3` ile hata üretti | Dokunma duvarı eklendi, bu vaka yeniden koşulmadı |

## Testler

| | Sonuç |
|---|---|
| pytest | 73 (Docker, sahte model) |
| Sandbox mutasyonları | 16'nın 12'si yakalandı; `cap-drop` boşluğu kapatıldı, kalan 3'ü yedekli ayar |
| Ajan, kapı, bütçe, onay mutasyonları | ilk koşuda 2 boşluk bulundu, sonra 25/25 |

## Açık sorunlar

1. Tek koşu; oynaklık ölçülmedi. Pilotta iki tur aynı puanı verdi ama sqlglot 6 yerine 2 istek harcadı.
2. Geliştirme seti son kodla yeniden koşulmadı (kota).
3. Görülmemiş set küçük ve iki kütüphaneden; düz kip orada koşulmadı, yani oradaki kazanç **kipe bağlanamaz**.
4. Bağımsız gizli sınav yapılmadı.
5. Yedek model canlı denenmedi (yalnız sahte modelle). Yerel Ollama GPU'yu görmüyor, kullanılamadı.
6. Ajan neredeyse hiç kod okumuyor (33 koşunun 1'i). `ara`/`oku` gereksiz olabilir; kaldırıp ölçmeli.
7. Güvenlik raporları kapsam dışı; asıl şikâyet oradaydı.
