from __future__ import annotations

from django.db import models

from app import clock
from app.enums import BackupKind


class Backup(models.Model):
    """Database backup."""

    created_at = models.DateTimeField(default=clock.now)
    file_path = models.CharField(max_length=500)
    kind = models.CharField(max_length=10, choices=BackupKind.choices)
    checksum = models.CharField(max_length=128, blank=True)

    def __str__(self) -> str:
        return f"Backup {self.pk} ({self.kind})"

    def create(self) -> None:
        """Create the backup file."""
        raise NotImplementedError

    def verify_integrity(self) -> bool:
        """Verify the backup checksum."""
        raise NotImplementedError

    def restore(self) -> None:
        """Restore the database from the backup."""
        raise NotImplementedError
