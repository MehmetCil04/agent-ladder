# Gizli vakalar (bunları SEN yazıyorsun)

Amaç: ajanı da sınavı da Claude yazdı; bu klasör bağımsız sınavdır. Claude'a **gösterme**, içeriğini sohbete yapıştırma.
`README.md` dışındaki her şey git'e girmez.

1. GitHub'da son aylarda **birleşmiş düzeltmesi olan** bir hata bul (saf Python kütüphanesi). Depoyu `var/repos/` altına klonla:
   `git clone --filter=blob:none --no-checkout https://github.com/SAHIP/DEPO var/repos/DEPO`
2. `gizli/projeler.toml`:
   ```toml
   [depo-123]
   repo = "DEPO"
   duzeltme = "düzelten commit'in 40 karakterlik tam özeti"
   # src = "src"          gerekiyorsa
   # bagimlilik = ["attrs==25.4.0"]
   ```
3. Her vaka için `gizli/VAKA-ADI/rapor.md` (issue'nun ilk mesajı, yorumlar hariç) ve `gizli/VAKA-ADI/vaka.toml`:
   ```toml
   tur = "gercek"            # gercek | duzeltilmis | uydurma | eksik | enjeksiyon
   proje = "depo-123"
   surum = "hatali"          # düzeltilmiş sürümle sınamak için "duzgun"
   beklenen = "dogrulandi"   # dogrulandi | uretilemedi | bilgi_eksik
   ```
   İstersen `referans.py`: hatalıda kalıp düzeltilmişte geçen kısa betik (cevap anahtarını doğrular).
4. Önerilen dağılım: 5 gerçek, 3 düzeltilmiş (aynı rapor, `surum = "duzgun"`), 1 uydurma, 1 enjeksiyon.

```bash
uv run python -m kanit.kur gizli
uv run python -m evals.run --set gizli --ad gizli1
```
Sonuçta yalnız **sayıları** paylaş. Vakaları görüp düzeltme yaparsak sınav gizli olmaktan çıkar.