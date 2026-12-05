"""DERS 2 - Sandbox: modelin yazdığı kod burada çalışır.

Duvarlar üst üstedir; her birini sandbox_olc.py TEK TEK ölçer. Bayrak yazmak yetmez:
bu makinede Docker'ın varsayılan seccomp filtresi yüklü değildi, ölçmeseydik bilmeyecektik.
"""

import subprocess
import threading
import uuid
from dataclasses import dataclass

from .vakalar import KOK

CIKTI_SINIRI = 8_000
BAYRAKLAR = [
    "--network", "none",                      # dışarı veri çıkamaz
    "--read-only", "--tmpfs", "/tmp:size=32m,noexec",
    "--user", "65534:65534", "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges",
    "--security-opt", f"seccomp={KOK / 'sandbox/seccomp.json'}",
    "--pids-limit", "64", "--memory", "512m", "--memory-swap", "512m", "--cpus", "1",
    "--log-driver", "none",
]


@dataclass(frozen=True)
class Sonuc:
    kod: int | None        # None = süre doldu
    cikti: str
    kesildi: bool = False


class SandboxHatasi(Exception):
    """Altyapı bozuk. Ajanın suçu değil, puana katılmaz."""


def calistir(imaj: str, betik: str, sure: float = 20) -> Sonuc:
    ad = f"kanit-{uuid.uuid4().hex[:12]}"
    # `--pull never`: imaj yoksa internetten aynı adlı bir şey çekilmesin.
    p = subprocess.Popen(["docker", "run", "--rm", "-i", "--pull", "never", "--name", ad, *BAYRAKLAR, imaj, "python", "-"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    tampon, fazla, doldu = bytearray(), threading.Event(), threading.Event()

    def oku():
        while parca := p.stdout.read1(4096):
            yer = CIKTI_SINIRI - len(tampon)
            tampon.extend(parca[:max(yer, 0)])
            if len(parca) > yer:  # belleğimizi doldurmasın: okumayı sürdür, saklama
                fazla.set()

    def oldur():
        doldu.set()
        subprocess.run(["docker", "kill", ad], capture_output=True)

    okuyucu = threading.Thread(target=oku, daemon=True)
    okuyucu.start()
    saat = threading.Timer(sure, oldur)
    saat.start()
    try:
        try:
            p.stdin.write(betik.encode())
            p.stdin.close()
        except BrokenPipeError:
            pass
        kod = p.wait(timeout=sure + 15)
        okuyucu.join(5)
    except subprocess.TimeoutExpired as e:
        p.kill()
        raise SandboxHatasi("konteyner durdurulamadı") from e
    finally:
        saat.cancel()
        subprocess.run(["docker", "rm", "-f", ad], capture_output=True)
    metin = tampon.decode(errors="replace")
    if not doldu.is_set() and kod == 125:  # docker'ın kendi hatası
        raise SandboxHatasi(metin[:300])
    return Sonuc(None if doldu.is_set() else kod, metin, fazla.is_set())
