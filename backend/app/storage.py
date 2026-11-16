import os
import re
from pathlib import Path
from typing import Protocol
from .config import settings


class EvidenceStorage(Protocol):
    def path(self, key: str) -> Path: ...
    def read(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root=None):
        self.root = Path(root or settings().storage_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, key):
        if not re.fullmatch(r'[a-f0-9-]{36}(\.part)?', key):
            raise ValueError('invalid internal storage key')
        return self.root / key

    def read(self, key):
        return self.path(key).read_bytes()

    def publish(self, key):
        os.replace(self.path(key + '.part'), self.path(key))

    def delete(self, key):
        self.path(key).unlink(missing_ok=True)
