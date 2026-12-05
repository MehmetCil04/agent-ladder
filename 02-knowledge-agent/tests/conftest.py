import re
import zlib

import numpy as np
import pytest

from bilgi.chunks import fold, load_chunks
from bilgi.database import Database
from ornek.olustur import build
from pathlib import Path

DOCS = Path(__file__).parent.parent / "ornek" / "dokumanlar"


class HashEmbedder:
    """Model indirmeden çalışan sahte gömme: aynı kelimeler -> yakın vektör."""

    def embed(self, texts):
        out = np.zeros((len(texts), 256), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z0-9]+", fold(t)):
                out[i, zlib.crc32(w[:5].encode()) % 256] += 1
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    return build(tmp_path_factory.mktemp("db") / "poyraz.db")


@pytest.fixture(scope="session")
def database(db_path):
    return Database(db_path)


@pytest.fixture(scope="session")
def chunks():
    return load_chunks(DOCS)


@pytest.fixture
def anyio_backend():
    return "asyncio"
