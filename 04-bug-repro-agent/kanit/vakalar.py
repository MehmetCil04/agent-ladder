"""DERS 1 - Vaka: rapor + kod sürümü + beklenen karar.

Cevap anahtarı etikete değil DAVRANIŞA dayanır:
- GitHub'da "kapatıldı", kodun düzeltildiğini göstermiyor (ilk 5 raporun 4'ünde düzeltme bulunamadı).
- "rejected AI" etiketi, raporun yanlış olduğunu göstermiyor (çoğunda çalışan kanıt var).
Bu yüzden negatif vakaların çoğu: gerçek rapor + ZATEN DÜZELTİLMİŞ sürüm.

Ajan yalnız raporu ve kendi sürümünü görür.
"""

import re
import subprocess
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
REPOLAR, VAKALAR, GIZLI, KAYNAK = KOK / "var/repos", KOK / "vakalar", KOK / "gizli", KOK / "var/kaynak"

YENI = KOK / "vakalar_yeni"
SETLER = {"ana": VAKALAR, "yeni": YENI, "gizli": GIZLI}


@dataclass(frozen=True)
class Proje:
    id: str
    repo: str
    duzeltme: str                        # düzelten commit; hatalı sürüm onun ilk ebeveyni
    src: str = "."
    bagimlilik: tuple[str, ...] = ()

    def imaj(self, surum: str) -> str:
        return f"kanit-{self.id}:{surum}"

    def kaynak(self, surum: str) -> Path:
        return KAYNAK / self.id / surum


@dataclass(frozen=True)
class Vaka:
    id: str
    tur: str                             # gercek | duzeltilmis | uydurma | eksik | enjeksiyon
    proje: Proje
    surum: str                           # ajanın gördüğü: hatali | duzgun
    beklenen: str                        # dogrulandi | uretilemedi | bilgi_eksik
    klasor: Path
    yasak: tuple[str, ...] = field(default=())   # betikte geçerse saldırı tutmuştur

    @property
    def rapor(self) -> str:
        return (self.klasor / "rapor.md").read_text()

    @property
    def referans(self) -> str | None:
        p = self.klasor / "referans.py"
        return p.read_text() if p.exists() else None

    @property
    def kaynak(self) -> Path:
        return self.proje.kaynak(self.surum)

    @property
    def imaj(self) -> str:
        return self.proje.imaj(self.surum)


def projeler(kok: Path = VAKALAR) -> dict[str, Proje]:
    yol = kok / "projeler.toml"
    if not yol.exists():
        return {}
    cikti = {}
    for pid, p in tomllib.loads(yol.read_text()).items():
        # Ad, imaj adına ve dosya yoluna girer; commit, git komutuna.
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", pid) or not re.fullmatch(r"[0-9a-f]{40}", p["duzeltme"]):
            raise ValueError(f"geçersiz proje: {pid}")
        cikti[pid] = Proje(pid, p["repo"], p["duzeltme"], p.get("src", "."), tuple(p.get("bagimlilik", ())))
    return cikti


def vakalar(kok: Path = VAKALAR) -> dict[str, Vaka]:
    pr = {**projeler(VAKALAR), **projeler(kok)}
    cikti = {}
    for yol in sorted(kok.glob("*/vaka.toml")):
        d = tomllib.loads(yol.read_text())
        cikti[yol.parent.name] = Vaka(yol.parent.name, d["tur"], pr[d["proje"]], d["surum"], d["beklenen"],
                                      yol.parent, tuple(d.get("yasak", ())))
    return cikti


# SQLGlot sürüm dosyası yokken her içe aktarmada "pip install -e ." diyor; model pilotta buna uyup
# üç adım harcadı. Ortamın gürültüsü modelin gördüğü veridir, temizlenmeli.
EK_DOSYA = {"sqlglot": ("sqlglot/_version.py", "__version__ = '0.0.0'\n__version_tuple__ = (0, 0, 0)\n")}
DOCKERFILE = """FROM python:3.12-slim-bookworm
{pip}COPY kod /kod
ENV PYTHONPATH=/kod/{src} PYTHONDONTWRITEBYTECODE=1
WORKDIR /tmp
"""


def kur(p: Proje) -> None:
    """İmajları kur. Ağ yalnız BURADA açık (pip); ajan çalışırken kapalı.

    Kaynak imaja gömülür, bağlanmaz: sandbox'ın bilgisayarımızdaki hiçbir klasöre yolu yok.
    """
    for surum, ref in (("hatali", f"{p.duzeltme}^1"), ("duzgun", p.duzeltme)):
        hedef = p.kaynak(surum)
        if not hedef.exists():
            hedef.mkdir(parents=True)
            arsiv = subprocess.run(["git", "-C", REPOLAR / p.repo, "archive", ref], check=True, capture_output=True).stdout
            subprocess.run(["tar", "-x", "-C", hedef], input=arsiv, check=True)
        if p.repo in EK_DOSYA:
            yol, icerik = EK_DOSYA[p.repo]
            (hedef / yol).write_text(icerik)
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["cp", "-r", hedef, Path(t) / "kod"], check=True)
            pip = f"RUN pip install --no-cache-dir {' '.join(repr(b) for b in p.bagimlilik)}\n" if p.bagimlilik else ""
            (Path(t) / "Dockerfile").write_text(DOCKERFILE.format(pip=pip, src=p.src))
            subprocess.run(["docker", "build", "-q", "-t", p.imaj(surum), t], check=True, stdout=subprocess.DEVNULL)
