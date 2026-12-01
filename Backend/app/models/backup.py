from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.color import no_style
from django.db import connection, models, transaction
from django.utils import timezone

from app import clock
from app.enums import BackupKind
from app.exceptions import BackupCorrupted, BackupError, BackupFailed

# Not in the export: rebuilt by Django (content types, permissions), transient (sessions), or the
# list of the backups itself (a restore keeps it, so every backup can still be found afterwards).
EXCLUDED = ["contenttypes", "auth.permission", "sessions", "app.backup"]


class Backup(models.Model):
    """Database backup (sequence diagram 6).

    The file is a Django export (JSON, `dumpdata`) of every table except the ones in EXCLUDED,
    written in BACKUP_DIR (readable by its owner only: it holds personal data and password hashes).
    `file_path` is the name of the file in that folder; `checksum` is its SHA-256.
    """

    created_at = models.DateTimeField(default=clock.now)
    file_path = models.CharField(max_length=500)
    kind = models.CharField(max_length=10, choices=BackupKind.choices)
    checksum = models.CharField(max_length=128, blank=True)

    def __str__(self) -> str:
        return f"Backup {self.pk} ({self.kind})"

    @property
    def path(self) -> Path:
        """The file, always inside BACKUP_DIR (a name trying to leave the folder is refused)."""
        folder = Path(settings.BACKUP_DIR).resolve()
        path = (folder / self.file_path).resolve()
        if not self.file_path or folder not in path.parents:
            raise BackupCorrupted("The backup file name is not valid.")
        return path

    @property
    def size(self) -> int | None:
        """Size of the file in bytes, None if it is missing."""
        try:
            return self.path.stat().st_size
        except (OSError, BackupError):
            return None

    def create(self) -> None:
        """Create the backup file: export the database, check the file, then save this record.

        Raises BackupFailed (the export or its check failed); a partial file is removed and no
        record is saved.
        """
        folder = Path(settings.BACKUP_DIR)
        now = clock.now()
        name = f"backup-{self.kind.lower()}-{timezone.localtime(now):%Y%m%d-%H%M%S-%f}.json"
        path = folder / name
        try:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            call_command(
                "dumpdata",
                exclude=EXCLUDED,
                use_natural_foreign_keys=True,
                output=str(path),
                verbosity=0,
            )
            os.chmod(path, 0o600)
            self.created_at, self.file_path, self.checksum = now, name, _sha256(path)
            if not self.verify_integrity():
                raise BackupFailed("The backup file could not be checked.")
            self.save()
        except Exception as error:
            path.unlink(missing_ok=True)
            if isinstance(error, BackupFailed):
                raise
            raise BackupFailed(f"The backup could not be written: {error}") from error

    def verify_integrity(self) -> bool:
        """Verify the backup: the file exists, its SHA-256 is the recorded one, and it is a
        complete export (a JSON list)."""
        try:
            path = self.path
        except BackupCorrupted:
            return False
        if not self.checksum or not path.is_file():
            return False
        if not hmac.compare_digest(_sha256(path), self.checksum):
            return False
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            return False
        return isinstance(content, list)

    def restore(self) -> None:
        """Restore the database from the backup: every table of the export is emptied and loaded
        again, in one transaction (on any error nothing is changed). The list of the backups is
        kept; the sessions are emptied (everybody logs in again).

        Raises BackupCorrupted (file missing or damaged: nothing is changed) and BackupError (the
        file could not be loaded, e.g. made by an older version of the application).
        """
        if not self.verify_integrity():
            raise BackupCorrupted("This backup file is missing or damaged: nothing was changed.")
        try:
            with transaction.atomic():
                _empty_the_data_tables()
                call_command("loaddata", str(self.path), verbosity=0)
        except Exception as error:
            raise BackupError(
                f"The backup could not be restored, nothing was changed: {error}"
            ) from error


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def _empty_the_data_tables() -> None:
    """Empty every table except the backups, the content types and the permissions (SQL, inside
    the caller's transaction: the history's append-only rule is about the application, not the
    restore)."""
    from django.contrib.auth.models import Permission
    from django.contrib.contenttypes.models import ContentType

    kept = {Backup._meta.db_table, ContentType._meta.db_table, Permission._meta.db_table}
    tables = [
        table
        for table in connection.introspection.django_table_names(only_existing=True)
        if table not in kept
    ]
    statements = connection.ops.sql_flush(no_style(), tables, reset_sequences=False)
    connection.ops.execute_sql_flush(statements)
