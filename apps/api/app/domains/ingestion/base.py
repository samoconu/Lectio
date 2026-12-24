from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session


@dataclass
class SyncSummary:
    courses_synced: int = 0
    materials_synced: int = 0
    announcements_synced: int = 0
    deadlines_synced: int = 0


class IngestionConnector(Protocol):
    name: str

    def sync(self, db: Session) -> SyncSummary:
        ...
