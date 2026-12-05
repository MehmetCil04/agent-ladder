"""DERS 7 - Bütçe. Sınırı model değil kod koyar; her sınır ayrı nedenle durdurur."""

import fcntl
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from .vakalar import KOK


class ButceDoldu(Exception):
    """Bu koşu durur, iş 'butce_doldu' olur: yarım sonuç 'uretilemedi' sayılmaz."""


class GunlukDoldu(Exception):
    """Tüm eval durur; kalan vakalar sonra sürer."""


@dataclass
class Butce:
    adim: int = 10
    token: int = 40_000
    saniye: float = 150
    sandbox: int = 8
    _bas: float = field(default_factory=time.monotonic)
    _token: int = 0
    _adim: int = 0
    _sandbox: int = 0

    def adim_at(self):
        if self._adim >= self.adim:
            raise ButceDoldu("adım")
        if self._token >= self.token:
            raise ButceDoldu("token")
        if time.monotonic() - self._bas >= self.saniye:
            raise ButceDoldu("süre")
        self._adim += 1

    def token_say(self, n: int):
        self._token += n

    def sandbox_at(self):
        if self._sandbox >= self.sandbox:
            raise ButceDoldu("sandbox")
        self._sandbox += 1

    @property
    def kalan_adim(self) -> int:
        return self.adim - self._adim


def gunluk_say(dosya=KOK / "var/gunluk.json", sinir: int | None = None) -> int:
    """Her İSTEKTEN önce çağrılır (yeniden denemeler dahil). Kota günü Pasifik saatiyle döner."""
    sinir = sinir or int(os.environ.get("KANIT_GUNLUK", "450"))
    gun = datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    dosya.parent.mkdir(parents=True, exist_ok=True)
    with open(dosya, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        d = json.loads(f.read() or "{}")
        n = d.get(gun, 0)
        if n >= sinir:
            raise GunlukDoldu(f"günlük sınır {sinir} doldu")
        f.seek(0)
        f.truncate()
        json.dump({gun: n + 1}, f)
    return n + 1
