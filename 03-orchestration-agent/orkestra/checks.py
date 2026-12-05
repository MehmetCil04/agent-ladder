"""DERS 5 - Kod kapıları: bedava, kesin, yorum yapmaz (aşama 2'nin kanıt kapısının küçüğü)."""

import re

from .sources import fold

MIN_WORDS, MAX_WORDS = 10, 400  # alt sınır yalnız boş metni yakalar: 50 iken 22 kelimelik doğru cevap reddedildi, yazar doldurdu
BANNED = ("devrim niteliginde", "cigir acan", "her seyi degistirecek", "oyunun kurallarini")
NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*")


def normalize(text: str) -> str:
    return " ".join(fold(text).replace("’", "'").replace("“", '"').replace("”", '"').split())


def quote_problem(quote: str, page_text: str) -> str | None:
    q = normalize(quote)
    if len(q) < 25:
        return "alıntı çok kısa; en az bir tam cümle kopyala"
    if q not in normalize(page_text):
        return "alıntı okunan metinde birebir geçmiyor; çevirmeden, kısaltmadan kopyala"
    return None


def _readings(token: str) -> set[str]:
    """'1.200' Türkçede bin iki yüz, İngilizcede 1,2. İki okuma da adaydır."""
    grouped = re.sub(r"[.,]", "", token) if re.fullmatch(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*", token) else None
    plain = token.replace(",", ".")
    if plain.count(".") == 1:
        plain = plain.rstrip("0").rstrip(".")
    return {plain} | ({grouped} if grouped else set())


def numbers(text: str) -> set[str]:
    return {r for m in NUMBER.finditer(text) for r in _readings(m[0])}


def check_draft(draft: dict, notes: list[dict]) -> list[str]:
    """Boş liste = geçti. Mesajlar yazara döner; ne yapması gerektiğini de söyler."""
    by_id, problems = {n["id"]: n for n in notes}, []
    words = sum(len(p["metin"].split()) for p in draft["paragraflar"])
    if not MIN_WORDS <= words <= MAX_WORDS:
        problems.append(f"Metin {words} kelime; {MIN_WORDS}-{MAX_WORDS} arası olmalı.")
    for i, p in enumerate(draft["paragraflar"], 1):
        unknown = [n for n in p["notlar"] if n not in by_id]
        if unknown:
            problems.append(f"Paragraf {i}: {unknown} diye not yok. Var olanlar: {list(by_id)}")
        cited = [by_id[n] for n in p["notlar"] if n in by_id]
        if not cited:
            problems.append(f"Paragraf {i}: hiçbir nota dayanmıyor. Not göster ya da paragrafı çıkar.")
            continue
        allowed = numbers(" ".join(f"{n['alinti']} {n['baslik']}" for n in cited))
        alien = [m[0] for m in NUMBER.finditer(p["metin"]) if not _readings(m[0]) & allowed]
        if alien:
            problems.append(f"Paragraf {i}: {alien} gösterilen notların alıntısında geçmiyor. Çıkar ya da doğru notu göster.")
    used = {n for p in draft["paragraflar"] for n in p["notlar"] if n in by_id}
    if len({n["kaynak"] for n in notes}) >= 2 and len({by_id[n]["kaynak"] for n in used}) < 2:
        problems.append("Metin tek kaynağa dayanıyor; en az iki farklı kaynaktan not kullan.")
    cited_numbers = numbers(" ".join(f"{by_id[n]['alinti']} {by_id[n]['baslik']}" for n in used))
    if alien := [m[0] for m in NUMBER.finditer(draft["baslik"]) if not _readings(m[0]) & cited_numbers]:
        problems.append(f"Başlıktaki {alien} hiçbir notta geçmiyor.")
    if re.search(r"https?:|www\.|\]\(", " ".join([draft["baslik"], *(p["metin"] for p in draft["paragraflar"])])):
        problems.append("Metinde bağlantı olamaz; kaynak listesini sistem ekler.")
    text = fold(draft["baslik"] + " " + " ".join(p["metin"] for p in draft["paragraflar"]))
    problems += [f"Abartılı kalıp: '{b}'. Çıkar." for b in BANNED if b in text]
    return problems
