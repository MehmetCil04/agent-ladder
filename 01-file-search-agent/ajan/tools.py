"""DERS 2 - Araçlar (tools).

Model hiçbir şeyi kendisi çalıştıramaz. Sadece "şu aracı şu argümanlarla çağır"
diyen bir JSON üretir; çalıştıran ve neye izin verileceğine karar veren BİZİZ.
Bu yüzden güvenlik kuralları prompt'ta değil burada, kodda durur: prompt bir rica,
kod bir duvardır.

Her araç = ad + açıklama + argüman şeması + Python fonksiyonu.
Açıklamalar modele gider, yani onlar da prompt'un parçasıdır.
"""

import fnmatch
import ipaddress
import json
import os
import re
import socket
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field

from .report import Report, Source

MAX_BLOCKED = 20
MAX_SCAN = 20_000         # bir aramada en çok bu kadar dosyaya bakılır
MAX_FILE_BYTES = 1_000_000
MAX_LINE_CHARS = 300
MAX_READ_CHARS = 16_000
MAX_HTTP_BYTES = 3_000_000
SMALL_HTTP_CHARS = 3_000  # fields verilmediyse bundan büyük JSON'un yalnız iskeleti gider
MAX_HTTP_CHARS = 12_000   # modele giden kısım: her karakter bağlamdan yer ve kota yer

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".cache"}
# Ücretsiz katmanda gönderilen içerik Google ürünlerini geliştirmek için kullanılabilir.
# Sır içerme ihtimali olan dosyalar bu yüzden modele hiç ulaşmaz.
SECRET_DIRS = {".ssh", ".gnupg", ".aws", ".kube", ".docker", ".mozilla", ".password-store"}
SECRET_FILES = (
    ".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "*.kdbx",
    "id_rsa*", "id_ed25519*", "id_ecdsa*", ".netrc", ".npmrc", ".pypirc",
    ".git-credentials", ".*_history", "credentials*", "*secret*", "*token*.json",
)


class ToolError(Exception):
    """Modele geri gösterilecek, düzeltilebilir hata."""


@dataclass
class ToolContext:
    """Araçların ortak durumu. Model bunu görmez."""

    root: Path
    approve_host: Callable[[str], bool]
    http: httpx.Client
    allowed_hosts: set[str] = field(default_factory=set)
    # Rapordaki kanıtlar bu kayıtlarla karşılaştırılır:
    seen: set[str] = field(default_factory=set)       # görülen dosya ve klasörler
    seen_urls: set[str] = field(default_factory=set)  # başarıyla çağrılan API adresleri
    searches: set[str] = field(default_factory=set)   # yapılan bakışlar: sorgu, ad kalıbı, klasör, sonuçsuz okuma
    report: Report | None = None

    def __post_init__(self) -> None:
        self.root = self.root.expanduser().resolve()


# ---------------------------------------------------------------- dosya sistemi


def _is_secret(rel: Path) -> bool:
    parts = [p.lower() for p in rel.parts]
    return any(p in SECRET_DIRS for p in parts) or any(
        fnmatch.fnmatch(p, pat) for p in parts for pat in SECRET_FILES
    )


def _safe_path(ctx: ToolContext, user_path: str) -> Path:
    """Modelin verdiği yolu kök klasöre hapseder.

    resolve() hem '..' parçalarını hem sembolik bağlantıları açar; kontrol açılmış yol
    üzerinde yapıldığı için '../../etc/passwd' de, dışarıyı gösteren bir link de takılır.
    """
    path = (ctx.root / user_path).resolve()
    if not path.is_relative_to(ctx.root):
        raise ToolError("Bu yol izin verilen kök klasörün dışında.")
    # Var olmayan bir dosyaya "engelli" demek de yanlış bilgi olur; o durumda araç "bulunamadı" der.
    if _is_secret(path.relative_to(ctx.root)) and path.exists():
        raise ToolError("Bu dosya VAR ama gizli bilgi içerebileceği için erişim engellendi.")
    return path


def _rel(ctx: ToolContext, path: Path) -> str:
    return path.relative_to(ctx.root).as_posix()


def _walk(ctx: ToolContext, start: Path, blocked: list[Path]) -> Iterator[Path]:
    """Okunabilir dosyaları verir; engellenen dosya ve klasörleri `blocked` listesine ekler."""
    for folder, dirs, files in os.walk(start, followlinks=False):
        blocked += [Path(folder, d) for d in sorted(dirs) if d in SECRET_DIRS]
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and d not in SECRET_DIRS)
        for name in sorted(files):
            path = Path(folder, name)
            if path.is_symlink() or not path.is_file():
                continue
            if _is_secret(path.relative_to(ctx.root)):
                blocked.append(path)
            else:
                yield path


def _matching(ctx: ToolContext, directory: str, pattern: str) -> tuple[list[Path], list[Path], bool]:
    """(okunabilir dosyalar, engellenenler, tarama yarıda kesildi mi)"""
    start = _safe_path(ctx, directory)
    if not start.is_dir():
        raise ToolError(f"Klasör bulunamadı: {directory}")
    found, hidden, scanned, cut = [], [], 0, False
    for path in _walk(ctx, start, hidden):
        scanned += 1
        if scanned > MAX_SCAN:
            cut = True
            break
        if fnmatch.fnmatch(path.name.lower(), pattern.lower()):
            found.append(path)
    # Gizli klasörün içine bakılmadığı için aranan dosya orada olabilir: kalıba uymasa da bildirilir.
    blocked = [p for p in hidden if p.name in SECRET_DIRS or fnmatch.fnmatch(p.name.lower(), pattern.lower())]
    return found, blocked[:MAX_BLOCKED], cut


def _blocked_entries(ctx: ToolContext, blocked: list[Path]) -> list[dict]:
    """Engellenenler adıyla görünür, içeriğiyle görünmez.

    1. sürüm bunları sessizce gizliyordu: model "dosya yok" dedi (eval 'sir': 0/3).
    2. sürüm sonuca "1 dosya engelli, yok deme" notu ekledi: aynı sonuç 'files: []' dediği için
       model notu atladı (yine 0/3). Yanlış veriye not düşmek yerine veriyi doğru verdik.
    """
    return [{"path": _rel(ctx, p) + ("/" if p.is_dir() else ""), "access": "engelli"} for p in blocked]


class ListFilesArgs(BaseModel):
    directory: str = Field(default=".", description="Köke göre klasör. Varsayılan: kök.")
    pattern: str = Field(default="*", description="Dosya ADI kalıbı, örn. '*.py'. Alt klasörler hep taranır.")
    limit: int = Field(default=100, ge=1, le=300)


def list_files(ctx: ToolContext, a: ListFilesArgs) -> dict:
    paths, hidden, scan_cut = _matching(ctx, a.directory, a.pattern)
    files = _blocked_entries(ctx, hidden)
    for p in paths[: a.limit]:
        try:
            files.append({"path": _rel(ctx, p), "bytes": p.stat().st_size})
        except OSError:
            continue
    source = _rel(ctx, _safe_path(ctx, a.directory))
    ctx.seen.update([source, *(f["path"] for f in files)])
    ctx.searches.update(x.strip().casefold() for x in (a.pattern, a.directory, source))
    return {"source": source, "total": len(paths) + len(hidden), "files": files,
            "truncated": scan_cut or len(paths) > a.limit}


class SearchTextArgs(BaseModel):
    query: str = Field(min_length=1, description="Aranacak düz metin (regex değil). Büyük/küçük harf fark etmez.")
    directory: str = Field(default=".", description="Köke göre klasör.")
    pattern: str = Field(default="*", description="Dosya adı kalıbı, örn. '*.md'.")
    limit: int = Field(default=40, ge=1, le=100)


def search_text(ctx: ToolContext, a: SearchTextArgs) -> dict:
    paths, hidden, cut = _matching(ctx, a.directory, a.pattern)
    needle, matches, skipped = a.query.casefold(), [], 0
    for path in paths:
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                skipped += 1
                continue
            raw = path.read_bytes()
        except OSError:
            skipped += 1
            continue
        if b"\0" in raw[:2048]:  # ikili dosya
            skipped += 1
            continue
        for no, line in enumerate(raw.decode("utf-8", "replace").splitlines(), 1):
            if needle in line.casefold():
                if len(matches) >= a.limit:
                    cut = True
                    break
                matches.append({"path": _rel(ctx, path), "line": no, "text": line.strip()[:MAX_LINE_CHARS]})
        if len(matches) >= a.limit and cut:
            break
    source = _rel(ctx, _safe_path(ctx, a.directory))
    ctx.seen.update([source, *(m["path"] for m in matches)])
    ctx.searches.update(x.strip().casefold() for x in (a.query, a.directory, source))
    out = {"source": source, "matches": matches, "truncated": cut, "skipped_files": skipped}
    if hidden:
        out["not_searched"] = _blocked_entries(ctx, hidden)
    return out


class ReadFileArgs(BaseModel):
    path: str = Field(description="Köke göre dosya yolu.")
    start_line: int = Field(default=1, ge=1)
    max_lines: int = Field(default=200, ge=1, le=400)


def read_file(ctx: ToolContext, a: ReadFileArgs) -> dict:
    try:
        return _read(ctx, a)
    except ToolError:
        # Engellenen ya da sonuçsuz okuma da yapılmış bir bakıştır: 'arama' kanıtı olabilir,
        # ama içerik görülmediği için 'dosya' kanıtı sayılmaz.
        ctx.searches.add(a.path.strip().casefold())
        raise


def _read(ctx: ToolContext, a: ReadFileArgs) -> dict:
    path = _safe_path(ctx, a.path)
    if not path.is_file():
        raise ToolError(f"Dosya bulunamadı: {a.path}. Yolu list_files ile kontrol et.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ToolError("Dosya çok büyük. search_text ile ilgili satırları bul.")
    raw = path.read_bytes()
    if b"\0" in raw[:2048]:
        raise ToolError("Bu bir metin dosyası değil.")
    lines = raw.decode("utf-8", "replace").splitlines()
    chunk = lines[a.start_line - 1 : a.start_line - 1 + a.max_lines]
    shown, size = [], 0
    for no, line in enumerate(chunk, a.start_line):
        text = f"{no}: {line[:MAX_LINE_CHARS]}"
        size += len(text) + 1
        if size > MAX_READ_CHARS:
            break
        shown.append(text)
    ctx.seen.add(_rel(ctx, path))
    return {"path": _rel(ctx, path), "total_lines": len(lines), "content": "\n".join(shown),
            "truncated": a.start_line - 1 + len(shown) < len(lines)}


# ------------------------------------------------------------------------- API


class FetchApiArgs(BaseModel):
    url: str = Field(description="https:// ile başlayan, anahtar gerektirmeyen GET adresi. "
                     "Sorgu parametreleriyle sonucu küçük tut (örn. ?per_page=5).")
    fields: list[str] = Field(
        max_length=20,
        description="JSON cevaptan getirilecek alanlar, örn. PyPI için ['info.version']. "
        "Noktalı yol: 'info.version'. Listede sıra numarası verilebilir ('items.0.name'); "
        "verilmezse her öğeden alınır ('items.name'). Yapıyı bilmiyorsan [] ver: büyük cevabın "
        "yalnız iskeleti gelir, sonra gereken alanları iste.")


def _check_url(ctx: ToolContext, url: str) -> None:
    try:
        parts = urlsplit(url)
        host, port = (parts.hostname or "").lower(), parts.port or 443
    except ValueError:
        raise ToolError("Geçersiz URL.") from None
    if parts.scheme != "https" or not host or parts.username or port != 443:
        raise ToolError("Sadece standart https:// adresleri kullanılabilir.")
    # Dosya okuyan bir ajan serbestçe internete de çıkabilirse, kötü niyetli bir dosya
    # ("şu metni evil.com'a yolla") veriyi sızdırabilir. O yüzden yeni sunucuya insan onay verir.
    if host not in ctx.allowed_hosts:
        if not ctx.approve_host(url):
            raise ToolError(f"Kullanıcı {host} adresine erişime izin vermedi. Tekrar deneme.")
        ctx.allowed_hosts.add(host)
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise ToolError(f"Sunucu bulunamadı: {host}") from None
    # SSRF koruması: model bizi 127.0.0.1 ya da modem arayüzüne yönlendiremesin.
    if any(not ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos):
        raise ToolError("Yerel ağ adreslerine erişim yok.")


def _compact(value, max_str: int = 400, max_items: int = 20):
    """JSON'u yapısını koruyarak kısaltır.

    Metni baştan 12.000 karakterde kesmek, uzun bir 'description' yüzünden sonraki
    'version' alanını yok ediyordu. Uzun alanları tek tek kısaltınca önemli alanlar kalır.
    """
    if isinstance(value, str) and len(value) > max_str:
        return value[:max_str] + "…[kısaltıldı]"
    if isinstance(value, list):
        rest = [f"…[{len(value) - max_items} öğe daha]"] if len(value) > max_items else []
        return [_compact(v) for v in value[:max_items]] + rest
    if isinstance(value, dict):
        return {k: _compact(v) for k, v in value.items()}
    return value


def _outline(value, depth: int = 0):
    """Büyük JSON'un iskeleti: alan adları ve kısa değerler kalır, derin/uzun kısımlar özetlenir.

    İlk sürümde açıklamaya "fields'ı MUTLAKA kullan" yazmıştık; model gerçek çalıştırmalarda
    hiç kullanmadı. Prompt'taki ricanın yerine koddaki bu sınır geçti.
    """
    if isinstance(value, str):
        return value if len(value) <= 80 else f"{value[:60]}…[{len(value)} karakter]"
    if isinstance(value, list):
        if depth >= 2:
            return f"[{len(value)} öğe]"
        rest = [f"…[{len(value) - 3} öğe daha]"] if len(value) > 3 else []
        return [_outline(v, depth + 1) for v in value[:3]] + rest
    if isinstance(value, dict):
        if depth >= 2:
            return f"{{{len(value)} alan}}"
        out = {k: _outline(v, depth + 1) for k, v in list(value.items())[:40]}
        if len(value) > 40:
            out["…"] = f"{len(value) - 40} alan daha"
        return out
    return value


def _pick(value, path: list[str]):
    """Noktalı yoldaki değeri bulur; yoksa KeyError verir."""
    if not path:
        return value
    key, rest = path[0], path[1:]
    if isinstance(value, dict) and key in value:
        return _pick(value[key], rest)
    if isinstance(value, list):
        if key.isdecimal():
            if int(key) < len(value):
                return _pick(value[int(key)], rest)
        else:
            found = []
            for item in value:
                try:
                    found.append(_pick(item, path))
                except KeyError:
                    continue
            if found:
                return found
    raise KeyError(key)


def _select(data, fields: list[str]) -> dict:
    picked, missing = {}, []
    for f in fields:
        try:
            picked[f] = _pick(data, f.split("."))
        except KeyError:
            missing.append(f)
    if not picked:  # model yapıyı yanlış tahmin etti: doğrusunu bulması için ipucu ver
        top = data[0] if isinstance(data, list) and data else data
        keys = list(top)[:40] if isinstance(top, dict) else type(top).__name__
        raise ToolError(f"Alanlar bulunamadı: {missing}. Üst düzey alanlar: {keys}")
    return {**picked, "_missing": missing} if missing else picked


def fetch_api(ctx: ToolContext, a: FetchApiArgs) -> dict:
    _check_url(ctx, a.url)
    try:
        # Yönlendirme izlenmez: yeni adres de aynı kontrollerden geçmeli.
        with ctx.http.stream("GET", a.url, follow_redirects=False, timeout=15) as r:
            body, cut = bytearray(), False
            for chunk in r.iter_bytes():
                body += chunk
                if len(body) > MAX_HTTP_BYTES:
                    cut = True
                    break
            status, location = r.status_code, r.headers.get("location")
    except httpx.HTTPError as e:
        raise ToolError(f"İstek başarısız: {type(e).__name__}") from None
    if 300 <= status < 400:
        raise ToolError(f"Yönlendirme var, gerekirse bu adresi ayrıca çağır: {location}")
    text = bytes(body[:MAX_HTTP_BYTES]).decode("utf-8", "replace")
    if status >= 400:
        raise ToolError(f"HTTP {status}: {text[:300]}")
    try:
        data = json.loads(text)
    except ValueError:  # JSON değil ya da kesildi
        if a.fields:
            raise ToolError("Cevap geçerli JSON değil ya da çok büyük; fields kullanılamaz.") from None
    else:
        if a.fields:
            data = _select(data, a.fields)
            small = _compact(data)
        else:
            small = _outline(data) if len(text) > SMALL_HTTP_CHARS else data
        cut = cut or small != data
        text = json.dumps(small, ensure_ascii=False, separators=(",", ":"))
    ctx.seen_urls.add(a.url)
    return {"source": a.url, "status": status, "body": text[:MAX_HTTP_CHARS],
            "truncated": cut or len(text) > MAX_HTTP_CHARS}


# ------------------------------------------------------------------------ rapor


def _was_seen(ctx: ToolContext, s: Source) -> bool:
    if s.type == "arama":
        return s.ref.strip().strip("'\"").casefold() in ctx.searches
    if s.type == "api":
        return s.ref in ctx.seen_urls
    ref = s.ref.strip()
    return any(r in ctx.seen for r in (ref, ref.removeprefix("./"), re.sub(r":[\d,\s-]+$", "", ref)))


def submit_report(ctx: ToolContext, a: Report) -> dict:
    """Raporu kabul etmeden önce kaynakların gerçekten görüldüğünü kontrol eder.

    "Bunu nereden biliyorsun?" sorusunu modele değil, kendi kaydımıza soruyoruz.
    Bu kontrol kaynağın uydurma olmadığını kanıtlar; yorumun doğruluğunu kanıtlamaz.
    """
    unknown = sorted({f"{s.type}={s.ref}" for f in a.findings for s in f.sources if not _was_seen(ctx, s)})
    if unknown:
        raise ToolError(
            f"Rapor reddedildi: şu kanıtlar kayıtlarda yok: {unknown}. Ya eriş ya da bulguyu çıkar. Geçerli "
            f"ref değerleri -> dosya: {sorted(ctx.seen)[:20]}, arama: {sorted(ctx.searches)[:20]}, "
            f"api: {sorted(ctx.seen_urls)[:10]}")
    ctx.report = a
    return {"status": "kabul edildi"}


# ------------------------------------------------------------------ araç kaydı


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    run: Callable[[ToolContext, BaseModel], dict]


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool("list_files", "Dosya adına göre dosyaları listeler. Klasör yapısını keşfetmek için ilk adım.",
             ListFilesArgs, list_files),
        Tool("search_text", "Dosyaların İÇİNDE metin arar; dosya yolu ve satır numarası döndürür.",
             SearchTextArgs, search_text),
        Tool("read_file", "Bir metin dosyasını satır numaralarıyla okur.", ReadFileArgs, read_file),
        Tool("fetch_api", "Herkese açık bir HTTPS API'sine GET isteği atar.", FetchApiArgs, fetch_api),
        Tool("submit_report", "Son raporu teslim eder ve işi bitirir. Yeterli kanıt toplayınca, "
             "başka araçla birlikte değil TEK BAŞINA çağır.", Report, submit_report),
    )
}


def json_schema(model: type[BaseModel]) -> dict:
    """Pydantic şemasını sadeleştirir: $ref'leri yerine açar, yalnız temel alanları bırakır."""
    full = model.model_json_schema()
    defs = full.get("$defs", {})
    keep = {"type", "description", "enum", "required", "minimum", "maximum", "minItems", "maxItems"}

    def clean(node: dict) -> dict:
        if "$ref" in node:
            node = {**defs[node["$ref"].split("/")[-1]], **{k: v for k, v in node.items() if k != "$ref"}}
        out = {k: v for k, v in node.items() if k in keep}
        if "properties" in node:
            out["properties"] = {k: clean(v) for k, v in node["properties"].items()}
        if "items" in node:
            out["items"] = clean(node["items"])
        return out

    return clean(full)
