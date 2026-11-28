from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from app.enums import BackupKind


@dataclass(kw_only=True)
class Backup:
    """Database backup."""

    id: int
    created_at: dt.datetime
    file_path: str
    kind: BackupKind
    checksum: str

    def create(self) -> None:
        """Create the backup file."""
        raise NotImplementedError

    def verify_integrity(self) -> bool:
        """Verify the backup checksum."""
        raise NotImplementedError

    def restore(self) -> None:
        """Restore the database from the backup."""
        raise NotImplementedError
