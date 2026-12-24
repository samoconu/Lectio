from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Protocol


class StorageBackend(Protocol):
    def save_bytes(self, key: str, content: bytes) -> tuple[str, str]:
        """Persist bytes under key and return (storage_key, sha256_hex)."""
        ...

    def get_path(self, key: str) -> Path:
        ...


class LocalFileStorage:
    """Local filesystem storage backend (swappable with S3/R2 later)."""

    def __init__(self, root_dir: str | Path) -> None:
        self.root = Path(root_dir)
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def safe_key(course_slug: str, filename: str) -> str:
        clean_course = re.sub(r"[^a-zA-Z0-9._-]+", "_", course_slug).strip("_") or "course"
        clean_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", filename).strip("_") or "file"
        return f"{clean_course}/{clean_name}"

    def save_bytes(self, key: str, content: bytes) -> tuple[str, str]:
        sha256 = hashlib.sha256(content).hexdigest()
        dest = (self.root / key).resolve()
        if not str(dest).startswith(str(self.root.resolve())):
            raise ValueError("Invalid storage key path traversal detected")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return key, sha256

    def get_path(self, key: str) -> Path:
        return (self.root / key).resolve()
