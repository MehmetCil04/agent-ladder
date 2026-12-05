import tomllib
from pathlib import Path

from servisler import iptal, siparis

ayar = tomllib.loads(Path("config/ayarlar.toml").read_text(encoding="utf-8"))
HOST = ayar["sunucu"]["host"]
PORT = ayar["sunucu"]["port"]


# TODO: yönlendirmeleri ayrı dosyaya taşı
def calistir(sunucu):
    sunucu.ekle("/siparis", siparis.olustur)
    sunucu.ekle("/iptal", iptal.iptal_et)
    # TODO: sağlık kontrolü adresi ekle
    sunucu.dinle(HOST, PORT)
