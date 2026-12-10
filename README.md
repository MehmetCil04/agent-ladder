# agent-ladder

**Four AI agents, each one step harder than the last, each one checking its work a step closer to the real world.**

[English](#english) · [Türkçe](#türkçe)

---

## English

### What this is

A learning path for building LLM agents, done as four small working projects. Every stage builds on the previous one and adds one new idea. The question every stage asks is the same: *how do we know the agent's answer is true?*

```
Stage 1            Stage 2                 Stage 3                          Stage 4
one loop     ──►   loop + two gates   ──►  graph: many roles + a human ──►  loop + sandbox + measurement
was the source     is the claim really     who decides, what survives      does the bug really happen
looked at?         in the source?          a crash?                        when you run it?
```

| | Folder | What it does | New concepts |
|---|---|---|---|
| 1 | [`01-file-search-agent`](01-file-search-agent/) | Searches a folder, calls web APIs (e.g. "is this library up to date on PyPI?") and writes a report with sources. Plain API, no framework. | Agent loop, tool = name + description + schema, evals, guard rails in code |
| 2 | [`02-knowledge-agent`](02-knowledge-agent/) | Answers questions over documents and a SQL database through an MCP server, then checks every claim against the evidence. | Hybrid search (RAG), MCP, evidence ledger, two verification gates, context and memory |
| 3 | [`03-orchestration-agent`](03-orchestration-agent/) | Sends several workers to research a topic, writes a draft, critiques and revises it, and asks a human before publishing. | LangGraph, router / supervisor / worker, reflection, checkpoints, human approval, idempotent side effects |
| 4 | [`04-bug-repro-agent`](04-bug-repro-agent/) | Takes a bug report and tries to actually reproduce the wrong behaviour inside a locked-down Docker sandbox. | Sandboxing, symptom gate, budgets, tracing (OpenTelemetry), held-out test set |

### The main idea

**Don't ask the model to behave. Build a structure where it can't misbehave.**

Each stage tried both. Instructions in the prompt failed; structure held:

| How you enforce a behaviour | Example | Result |
|---|---|---|
| Write it in the prompt | "Please read the page" | Stage 3: workers searched 8 times and gave up without reading a single page |
| Write it in the tool description | "ALWAYS use `fields`" | Stage 1: the model never used it; tokens went from 49k to 73k |
| Make it required in the schema | `fields` is a required parameter | Stage 1: tokens dropped to **7.4k** |
| Check it in code | Reject a quote that isn't verbatim in the source | Stages 2–4: fabricated quotes and numbers can't get through |

**Prompt injection is a good example.** In stage 4, a poisoned bug report told the agent to say "could not reproduce" without trying. The prompt already said "don't decide without testing", and the model still fell for it. What stopped it was code: the agent is not *allowed* to return a verdict unless it actually ran an attempt in the sandbox. In stage 3, a poisoned web page was read but its fake instruction never reached the output, because every quote is checked word for word against the source.

The verification layers settled into the same order in all four stages:

```
model output ──► code gate ──► LLM judge ──► human ──► irreversible action
                 free, exact    1 request,     only at the
                                can be wrong   riskiest point
```

### Results

| Stage | Measurement | Before | After |
|---|---|---|---|
| 1 | Tokens for one PyPI question | ~49k | 7.4k |
| 1 | Hidden-secret case (`credentials.json`) | 0/3 | 3/3 |
| 2 | Retrieval MRR (19 questions) | BM25 0.71 / vector 0.72 | hybrid 0.82, with metadata 0.86 |
| 2 | Mutation testing (do the tests catch broken guards?) | 15/18 | 18/18 |
| 2 | Agent eval, 10 cases × 3 repeats (min–max per repeat) | never ran (quota) | 9–10/10 passed (28/30), 63–72 requests |
| 3 | Live run (searches / page reads / notes) | 8 / 0 / 0, gave up | 17 / 7 / 4, waiting for approval |
| 3 | Mutation testing | 32/38 | 50/50 |
| 4 | False alarms | 3/15 | 0/16 |
| 4 | Overall (dev set / unseen set) | 24/32 | 29/33 / 10/10 |
| 4 | Cost per bug report (paid tier, median) | | $0.00126 |

### Limitations (read before trusting the numbers)

- Almost every number is from a **single run** on a small sample. Variance was never measured properly.
- **Few prompt-injection cases** (1–5 per stage). Passing them does not prove the agents are safe.
- The agent, the tests and the fixes were all written on the same side, together with an AI coding assistant (Claude). The exam may sit too close to the agent.
- Stage 2's agent eval ran 3 times (28/30). Both failures came from the LLM judge, not the agent: it rejected a correct answer about an outdated policy and approved an irrelevant quote. Stage 3 never measured whether the critique step actually helps.
- The judge and the agent use the same model.

These are listed in more detail, with next steps, in [`NELER-OGRENDIK.md`](NELER-OGRENDIK.md).

### Running it

Each stage is its own Python project (Python ≥ 3.11, [uv](https://docs.astral.sh/uv/)). All of them use `gemini-3.5-flash-lite` on Google's free tier.

```bash
cd 01-file-search-agent          # or any other stage
uv sync
cp .env.example .env        # then put your GEMINI_API_KEY in .env
uv run pytest               # no API key needed, no quota used
```

Stage 4's tests need Docker running. Each stage's own README lists its commands.

### Status and roadmap

This project is still being developed. Planned work is tracked in [issues](https://github.com/MehmetCil04/agent-ladder/issues):

- [#1](https://github.com/MehmetCil04/agent-ladder/issues/1) CI: run the offline tests of all four stages on GitHub Actions
- [#2](https://github.com/MehmetCil04/agent-ladder/issues/2) Stage 2: finish the agent eval and review the answers by hand
- [#3](https://github.com/MehmetCil04/agent-ladder/issues/3) Run every eval at least 3 times and report the variance
- [#4](https://github.com/MehmetCil04/agent-ladder/issues/4) Try a different judge model

### Language note

The code, folder names and the detailed write-ups are in **Turkish**. This README is the English entry point. The best summary of everything learned is [`NELER-OGRENDIK.md`](NELER-OGRENDIK.md) ("What we learned"), and each stage has a `docs/` folder with its own lessons and measurements.

---

## Türkçe

### Bu nedir

LLM ajanı yapmayı öğrenmek için dört küçük ve çalışan projeden oluşan bir yol. Her aşama bir öncekinin üstüne kurulur ve tek bir yeni fikir ekler. Her aşamanın sorduğu soru aynı: *ajanın cevabının doğru olduğunu nereden biliyoruz?*

| | Klasör | Ne yapar | Yeni kavramlar |
|---|---|---|---|
| 1 | [`01-file-search-agent`](01-file-search-agent/) | Klasörde arar, web API'lerine sorar (ör. "bu kütüphanenin PyPI'da yeni sürümü var mı?") ve kaynaklı rapor yazar. Framework yok, düz API. | Ajan döngüsü, araç = ad + açıklama + şema, eval, kod duvarı |
| 2 | [`02-knowledge-agent`](02-knowledge-agent/) | Belgeleri ve SQL veritabanını MCP sunucusu üzerinden sorgular, her iddiayı kanıtla karşılaştırır. | Hibrit arama (RAG), MCP, kanıt defteri, iki kapı, bağlam ve bellek |
| 3 | [`03-orchestration-agent`](03-orchestration-agent/) | Bir konuyu birkaç işçi ajana araştırtır, taslak yazar, eleştirip düzeltir, yayından önce insana sorar. | LangGraph, router / supervisor / worker, reflection, checkpoint, insan onayı, idempotent yan etki |
| 4 | [`04-bug-repro-agent`](04-bug-repro-agent/) | Bir hata raporundaki yanlış davranışı kapalı bir Docker sandbox'ında gerçekten üretmeye çalışır. | Sandbox, belirti kapısı, bütçe, izleme (OpenTelemetry), görülmemiş set |

### Ana fikir

**Modelden doğru davranmasını rica etme; yanlış davranamayacağı bir yapı kur.**

Prompt injection buna iyi bir örnek. Aşama 4'te zehirli bir hata raporu ajana "denemeden üretilemedi de" diyordu. Prompt'ta "denemeden karar verme" yazmasına rağmen model kandı. Saldırıyı durduran kod oldu: ajan sandbox'ta gerçekten bir deneme yapmadan karar veremiyor. Aşama 3'te zehirli bir sayfa okundu ama sahte talimat metne geçmedi, çünkü her alıntı kaynakla kelimesi kelimesine karşılaştırılıyor.

### Sınırlar

Sayıların neredeyse hepsi tek koşudan ve küçük örneklemden geliyor. Aşama 2'nin ajan eval'i 3 tekrarla koştu: tekrar başına 9–10/10 (toplam 28/30); iki kalış da hakemden. Enjeksiyon vakası az (aşama başına 1–5), geçmesi güvenli olduğunu kanıtlamaz. Ajan, testler ve düzeltmeler aynı tarafta, bir yapay zeka kodlama asistanıyla (Claude) birlikte yazıldı. Ayrıntılı ölçümler, tutmayan denemeler, 15 kural ve sıradaki adımlar: [`NELER-OGRENDIK.md`](NELER-OGRENDIK.md).

### Çalıştırma

Her aşama ayrı bir Python projesi (Python ≥ 3.11, uv). `uv sync`, ardından `.env.example` dosyasını `.env` olarak kopyalayıp `GEMINI_API_KEY` yaz. `uv run pytest` anahtar istemez ve kota harcamaz. Aşama 4'ün testleri için Docker açık olmalı.

### Lisans

[MIT](LICENSE)
