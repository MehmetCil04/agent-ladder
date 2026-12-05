"""DERS 0 - Örnek veritabanı. Sabit tohum sayesinde herkesin makinesinde aynı veri çıkar.

Kendi verinle çalışmak için bu dosyaya ihtiyacın yok: `bilgi --docs ... --db ...`
"""

import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "poyraz.db"

SCHEMA = """
CREATE TABLE musteriler (id INTEGER PRIMARY KEY, ad TEXT, sehir TEXT, uye_tarihi TEXT, eposta TEXT, telefon TEXT);
CREATE TABLE urunler (id INTEGER PRIMARY KEY, ad TEXT, kategori TEXT, fiyat_kurus INTEGER, stok INTEGER);
CREATE TABLE siparisler (id INTEGER PRIMARY KEY, musteri_id INTEGER REFERENCES musteriler(id), tarih TEXT, durum TEXT);
CREATE TABLE siparis_kalemleri (siparis_id INTEGER REFERENCES siparisler(id), urun_id INTEGER REFERENCES urunler(id),
    adet INTEGER, birim_fiyat_kurus INTEGER, PRIMARY KEY (siparis_id, urun_id));
CREATE TABLE iadeler (id INTEGER PRIMARY KEY, siparis_id INTEGER REFERENCES siparisler(id),
    urun_id INTEGER REFERENCES urunler(id), adet INTEGER, tarih TEXT, neden TEXT);
"""

PRODUCTS = [
    ("Etiyopya Yirgacheffe 250g", "kahve", 32500, 120), ("Kolombiya Huila 250g", "kahve", 28900, 36),
    ("Brezilya Santos 1kg", "kahve", 79000, 64), ("Guatemala Antigua 250g", "kahve", 30500, 18),
    ("Kafeinsiz Karışım 250g", "kahve", 27500, 41), ("Espresso Karışımı 1kg", "kahve", 84500, 40),
    ("El Değirmeni", "ekipman", 189000, 9), ("French Press 600ml", "ekipman", 64900, 22),
    ("V60 Seti", "ekipman", 55900, 10), ("Moka Pot 3 Kişilik", "ekipman", 89900, 4),
    ("Filtre Kağıdı 100'lü", "aksesuar", 12900, 210), ("Hassas Terazi", "aksesuar", 99000, 24),
    ("Saklama Kabı", "aksesuar", 34900, 55),
]
CITIES = ["İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Eskişehir"]
NAMES = ["Ada", "Bora", "Cem", "Deniz", "Ece", "Firuze", "Güney", "Harun", "İpek", "Jale", "Kaan", "Lale"]
REASONS = ["cayma", "kusurlu", "yanlış ürün"]


def build(path: Path = DB_PATH) -> Path:
    rng = random.Random(42)
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    for i in range(1, 61):
        joined = date(2024, 1, 1) + timedelta(days=rng.randrange(900))
        con.execute("INSERT INTO musteriler VALUES (?,?,?,?,?,?)",
                    (i, f"{rng.choice(NAMES)} {chr(64 + rng.randint(1, 20))}.", rng.choice(CITIES),
                     joined.isoformat(), f"musteri{i}@example.com", f"0500 000 {i:04d}"))
    for i, p in enumerate(PRODUCTS, 1):
        con.execute("INSERT INTO urunler VALUES (?,?,?,?,?)", (i, *p))
    return_id = 0
    for oid in range(1, 501):
        day = date(2026, 1, 1) + timedelta(days=rng.randrange(304))  # 1 Ocak - 31 Ekim 2026
        status = rng.choices(["teslim", "iptal", "yolda"], [86, 9, 5])[0]
        con.execute("INSERT INTO siparisler VALUES (?,?,?,?)", (oid, rng.randint(1, 60), day.isoformat(), status))
        for pid in rng.sample(range(1, len(PRODUCTS) + 1), rng.randint(1, 4)):
            qty = rng.randint(1, 3)
            # Mart 2026 öncesinde fiyatlar %10 düşüktü: kalem fiyatı liste fiyatından farklı olabilir.
            price = PRODUCTS[pid - 1][2] * (90 if day < date(2026, 3, 1) else 100) // 100
            con.execute("INSERT INTO siparis_kalemleri VALUES (?,?,?,?)", (oid, pid, qty, price))
            if status == "teslim" and rng.random() < 0.08:
                return_id += 1
                con.execute("INSERT INTO iadeler VALUES (?,?,?,?,?,?)",
                            (return_id, oid, pid, rng.randint(1, qty),
                             (day + timedelta(days=rng.randint(5, 28))).isoformat(), rng.choice(REASONS)))
    con.commit()
    con.close()
    return path


if __name__ == "__main__":
    print(f"Yazıldı: {build()}")
