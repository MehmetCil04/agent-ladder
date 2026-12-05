"""DERS 6 - Kanıt defteri ve doğrulama. Projenin kalbi bu dosya.

Aşama 1 "kaynağa bakıldı mı?" diye soruyordu. Burada soru daha sert: "İDDİA KAYNAKTA YAZIYOR MU?"

    1. kapı (kod, ücretsiz): kanıt var mı, alıntı birebir geçiyor mu, iddiadaki her sayı kanıtta var mı?
    2. kapı (LLM hakem):     kanıt gerçekten bu iddiayı mı söylüyor? (llm.py, temiz bağlam)

Defter bağlamdan ayrıdır: eski sonuç bağlamdan atılsa da defterde durur, doğrulama bozulmaz.
"""

import json
import math
import re
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

from .chunks import fold

NUMBER = re.compile(r"(?<![\w.,])-?\d+(?:[.,]\d+)*")
CALC_CONSTANTS = {100.0}  # kuruş -> TL ve yüzde


class Evidence(BaseModel):
    kanit_id: str = Field(description="Araç sonucundaki kanit_id, ör. 'K2'")
    # İsteğe bağlıyken canlı denemede atlandı ve bir ret turuna mal oldu. Önemliyse şemada zorunlu.
    alinti: str = Field(description="Belge kanıtında metinden birebir kopyalanmış cümle; SQL ve hesap kanıtında boş metin")


class Claim(BaseModel):
    metin: str = Field(min_length=3, description="Tek bir doğrulanabilir iddia; içindeki her sayı kanıtlarda geçmeli")
    kanitlar: list[Evidence] = Field(min_length=1)


class Answer(BaseModel):
    """Son cevap. Kaynaklar, iddiaları destekleyen kanıtlardır."""
    durum: Literal["cevaplandi", "kismi", "bulunamadi"]
    cevap: str = Field(min_length=1, description="Kullanıcıya gösterilecek kısa cevap. Sayılar yalnız iddialarda geçenler olabilir.")
    iddialar: list[Claim] = Field(default_factory=list, description="cevaplandi ve kismi için zorunlu")
    eksikler: str | None = Field(None, description="kismi ve bulunamadi için: ne bulunamadı, nereye bakıldı")


@dataclass
class Record:
    id: str
    tool: str
    args: dict[str, Any]
    result: dict[str, Any]

    @property
    def kind(self) -> Literal["belge", "sql", "hesap"]:
        return {"query_sql": "sql", "calculate": "hesap"}.get(self.tool, "belge")


class Ledger:
    """Bu soruda görülen her araç sonucunun tam kopyası."""

    def __init__(self, question: str):
        self.question = question
        self.records: dict[str, Record] = {}
        self.denied: list[str] = []  # engellenen denemeler: kanıt değil, ama "aramadın" da denemez

    def add(self, tool: str, args: dict, result: dict) -> Record:
        record = Record(f"K{len(self.records) + 1}", tool, args, result)
        self.records[record.id] = record
        return record


def parse_numbers(text: str) -> list[set[float]]:
    """Her sayı için OLASI değerler. '1.234' Türkçede 1234, SQL'de 1,234 olabilir; ikisi de aday."""
    return [_readings(m[0]) for m in NUMBER.finditer(text)]


def _readings(token: str) -> set[float]:
    sign, body = (-1.0, token[1:]) if token.startswith("-") else (1.0, token)
    candidates = set()
    if "." in body and "," in body:
        # sondaki ayırıcı ondalıktır: 1.234,56 ya da 1,234.56
        dec = max(body.rfind("."), body.rfind(","))
        candidates.add(re.sub(r"[.,]", "", body[:dec]) + "." + body[dec + 1:])
    elif re.fullmatch(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*", body):
        candidates.add(re.sub(r"[.,]", "", body))
        if len(re.findall(r"[.,]", body)) == 1:
            candidates.add(body.replace(",", "."))
    elif len(re.findall(r"[.,]", body)) <= 1:
        candidates.add(body.replace(",", "."))
    else:  # 14.09.2026 ya da 2.1.3: parçaları ayrı sayılar
        return {sign * float(re.split(r"[.,]", body)[0])}
    return {sign * float(c) for c in candidates}


def _same(a: float, b: float) -> bool:
    """Yuvarlamaya izin: 12,35 iddiası 12,3456 kanıtını karşılar. Büyük sayı küsuratsız da yazılabilir."""
    a, b = abs(a), abs(b)
    if math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9):
        return True
    if any(math.isclose(a, round(b, d), abs_tol=1e-9) for d in (1, 2)):
        return True
    return b >= 100 and a == round(b)


def _numbers_in(value: Any) -> list[float]:
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, str):
        return [n for group in parse_numbers(value) for n in group] + _date_parts(value)
    if isinstance(value, dict):
        return [n for v in value.values() for n in _numbers_in(v)]
    return [n for v in value for n in _numbers_in(v)]


def _date_parts(text: str) -> list[float]:
    return [float(p) for m in re.finditer(r"\b(\d{4})-(\d{2})(?:-(\d{2}))?\b", text) for p in m.groups() if p]


def _normalize(text: str) -> str:
    return " ".join(fold(text).replace("’", "'").replace("“", '"').replace("”", '"').split())


def _doc_texts(record: Record) -> list[str]:
    return [c["metin"] for c in record.result.get("sonuclar", [])]


def _chunks_with_quote(record: Record, quote: str) -> list[dict]:
    q = _normalize(quote)
    return [c for c in record.result.get("sonuclar", []) if q in _normalize(c["metin"])]


def _evidence_numbers(ledger: Ledger, record: Record, quote: str) -> list[float]:
    if record.kind == "belge":
        # Belgenin tarihi ve başlığı da kanıtın parçası: "2025 politikasına göre..."
        return _numbers_in(quote) + _numbers_in([(c["baslik"], c["tarih"]) for c in _chunks_with_quote(record, quote)[:1]])
    if record.kind == "sql":
        count = [] if record.result.get("kesildi") else _numbers_in(record.result.get("satir_sayisi"))
        # Sorgudaki tarih ve filtreler iddianın parçası olabilir ("Mart 2026'da"), sonuç hücreleri asıl kanıttır.
        return count + _numbers_in(record.result.get("satirlar", [])) + _numbers_in(re.findall(r"'([^']*)'", record.args.get("sql", "")))
    return _numbers_in(record.result.get("sonuc")) + [float(x) for x in record.result.get("sayilar", [])]


def _known_before(ledger: Ledger, record: Record) -> list[float]:
    """Hesaba girebilecek sayılar: sorudakiler ve bu hesaptan ÖNCE görülen kanıtlar."""
    numbers = _numbers_in(ledger.question) + list(CALC_CONSTANTS)
    for other in ledger.records.values():
        if other.id == record.id:
            break
        if other.kind == "belge":
            numbers += _numbers_in(_doc_texts(other))
        elif other.kind == "sql":
            numbers += _numbers_in(other.result.get("satirlar", []))
        else:
            numbers += _numbers_in(other.result.get("sonuc"))
    return numbers


def _unsupported(text: str, allowed: list[float]) -> list[str]:
    text = re.sub(r"^\s*\d+[.)]\s", "", text, flags=re.M)  # numaralı liste işareti iddia değildir
    tokens = [m[0] for m in NUMBER.finditer(text)]
    return [t for t in tokens if not any(_same(r, a) for r in _readings(t) for a in allowed)]


def check(answer: Answer, ledger: Ledger) -> list[str]:
    """Birinci kapı. Boş liste = geçti. Mesajlar modele döner; ne yapması gerektiğini de söyler."""
    problems: list[str] = []
    if answer.durum == "bulunamadi":
        if not ledger.denied and not any(r.kind in ("belge", "sql") for r in ledger.records.values()):
            problems.append("Hiç arama yapmadan 'bulunamadi' diyemezsin. Önce search_docs ya da query_sql kullan.")
        if not answer.eksikler:
            problems.append("'bulunamadi' için eksikler alanına ne aradığını ve nereye baktığını yaz.")
    elif not answer.iddialar:
        problems.append("En az bir iddia ve kanıtı gerekli. Kanıt yoksa durum 'bulunamadi' olmalı.")
    if answer.durum == "kismi" and not answer.eksikler:
        problems.append("'kismi' için eksikler alanına neyin eksik olduğunu yaz.")

    question_numbers = _numbers_in(ledger.question)
    supported_total = list(question_numbers)
    for i, claim in enumerate(answer.iddialar, 1):
        allowed = list(question_numbers)
        for ev in claim.kanitlar:
            record = ledger.records.get(ev.kanit_id)
            if record is None:
                problems.append(f"İddia {i}: {ev.kanit_id} yok. Var olanlar: {list(ledger.records)}")
                continue
            if record.kind == "belge":
                if not ev.alinti or len(ev.alinti.strip()) < 8:
                    problems.append(f"İddia {i}: {ev.kanit_id} belge kanıtı; metinden birebir bir alıntı gerekli.")
                    continue
                if not _chunks_with_quote(record, ev.alinti):
                    problems.append(f"İddia {i}: alıntı {ev.kanit_id} içinde birebir geçmiyor: \"{ev.alinti[:80]}\". "
                                    "Metinden aynen kopyala, kısaltma ya da birleştirme.")
                    continue
            if record.kind == "hesap":
                known = _known_before(ledger, record)
                alien = [x for x in record.result.get("sayilar", []) if not any(_same(x, k) for k in known)]
                if alien:
                    problems.append(f"İddia {i}: {ev.kanit_id} hesabındaki {alien} hiçbir kanıtta yok. Önce o sayıyı kanıtla bul.")
                    continue
            allowed += _evidence_numbers(ledger, record, ev.alinti)
        missing = _unsupported(claim.metin, allowed)
        if missing:
            problems.append(f"İddia {i}: {missing} gösterilen kanıtlarda yok. Sayıyı SQL ya da calculate ile üret ve o kanıtı göster.")
        supported_total += allowed
    missing = _unsupported(answer.cevap, supported_total)
    if missing:
        problems.append(f"cevap alanındaki {missing} hiçbir iddianın kanıtında yok.")
    return problems


def sources(answer: Answer, ledger: Ledger) -> list[str]:
    """İnsana gösterilecek kaynak satırları; model değil defter yazar, uydurulamaz."""
    out: dict[str, None] = {}
    for claim in answer.iddialar:
        for ev in claim.kanitlar:
            record = ledger.records.get(ev.kanit_id)
            if record is None:
                continue
            if record.kind == "belge":
                for c in _chunks_with_quote(record, ev.alinti)[:1]:
                    out[f"[{record.id}] {c['baslik']} ({c['durum']}, {c['tarih']}): \"{ev.alinti}\""] = None
            elif record.kind == "sql":
                out[f"[{record.id}] SQL: {' '.join(record.args.get('sql', '').split())}"] = None
            else:
                out[f"[{record.id}] Hesap: {record.result['ifade']} = {record.result['sonuc']}"] = None
    return list(out)


def for_judge(answer: Answer, ledger: Ledger) -> str:
    """Hakemin göreceği tek şey: iddialar ve kanıtların kendisi. Ajanın düşünceleri yok."""
    items = []
    for i, claim in enumerate(answer.iddialar, 1):
        proofs = []
        for ev in claim.kanitlar:
            r = ledger.records[ev.kanit_id]
            if r.kind == "belge":
                proofs.append([{k: c[k] for k in ("baslik", "durum", "tarih", "metin")} for c in _chunks_with_quote(r, ev.alinti)[:1]])
            else:
                proofs.append({"arac": r.tool, "girdi": r.args, "sonuc": r.result})
        items.append({"no": i, "iddia": claim.metin, "kanitlar": proofs})
    return json.dumps({"soru": ledger.question, "cevap": answer.cevap, "iddialar": items}, ensure_ascii=False)
