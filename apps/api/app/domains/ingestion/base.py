from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from sqlalchemy.orm import Session


@dataclass
class SyncSummary:
    courses_synced: int = 0
    materials_synced: int = 0
    announcements_synced: int = 0
    deadlines_synced: int = 0
    new_assignment_titles: list[str] = field(default_factory=list)
    new_announcement_titles: list[str] = field(default_factory=list)


class IngestionConnector(Protocol):
    name: str

    def sync(self, db: Session) -> SyncSummary:
        ...
