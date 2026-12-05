# Sözlük

Her terimin yanında bu projedeki karşılığı var. Yeni terim öğrendikçe ekle.

| Terim | Ne demek | Bu projede |
|---|---|---|
| **LLM** | Metin üreten büyük dil modeli | Gemini |
| **API** | Bir servisin programlara açtığı kapı | Gemini API, PyPI, GitHub |
| **SDK** | O kapıyı kendi dilinde kolayca kullandıran kütüphane | `google-genai` |
| **Ajan (agent)** | Modelin adımları seçtiği, kodun çalıştırdığı döngü | `run_agent` |
| **Araç (tool)** | Modelin çağrılmasını isteyebildiği fonksiyon | `TOOLS` |
| **Function calling** | Modelin araç çağrısını JSON olarak istemesi | `function_call` |
| **Şema (schema)** | Verinin biçimini tarif eden sözleşme | Pydantic modelleri |
| **Yapılandırılmış çıktı** | Serbest metin yerine şemaya uyan cevap | `Report` |
| **Sistem talimatı** | Modele konuşma boyunca verilen kurallar | `SYSTEM_PROMPT` |
| **Bağlam (context)** | Modelin o an gördüğü her şey | `contents` ve araç tanımları |
| **Context engineering** | Modele neyin, ne kadar gösterileceğini tasarlamak | `_compact`, `_outline`, `fields` |
| **Token** | Modelin metni böldüğü parça; maliyet birimi | Rapor sonundaki sayı |
| **Halüsinasyon** | Modelin inandırıcı ama uydurma bilgi üretmesi | `cevapsiz` vakası bunu arar |
| **Grounding** | Cevabı gerçek kaynağa bağlamak | `submit_report` kanıt kontrolü |
| **Prompt injection** | Okunan içerikteki sahte talimatın modeli yönlendirmesi | `enjeksiyon` vakası |
| **SSRF** | Programı iç ağdaki adreslere istek attırmak | `_check_url` engeller |
| **Guardrail** | Ajanın sınırını koyan kod kontrolü | `_safe_path`, `max_steps` |
| **Human in the loop** | Riskli adımda insan onayı | Yeni sunucu sorusu |
| **İz (trace)** | Ajanın her adımının kaydı | `--trace` |
| **Gözlemlenebilirlik** | İçeride ne olduğunu dışarıdan görebilmek | Adım çıktısı ve izler |
| **Eval** | Cevabı bilinen sorularla davranış ölçümü | `evals/` |
| **Ground truth** | Doğru kabul edilen cevap | `todo_count()`, `top_product()` |
| **Yanlış pozitif** | Yanlış cevabın "geçti" sayılması | `sir`, ilk puanlama |
| **Yanlış negatif** | Doğru cevabın "kaldı" sayılması | `ciro`, "Çanta" |
| **Regresyon** | Bir düzeltmenin başka bir şeyi bozması | Tüm eval'i yeniden çalıştırma nedeni |
| **LLM hakem** | Cevabı başka bir modele puanlatmak | Henüz yok |
| **Deterministik** | Aynı girdiye hep aynı çıktı | Kod öyle, model değil |
| **Kota (rate limit)** | Dakikada/günde izin verilen istek | 429 hatası |
| **RPM / RPD** | Dakikadaki / gündeki istek sayısı | Ücretsiz katman sınırı |
| **Mock** | Testte gerçeğin yerine konan sahtesi | `httpx.MockTransport` |
| **MCP** | Araçları farklı istemcilere açan standart protokol | Henüz yok, yol haritasında |
