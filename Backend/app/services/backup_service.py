from __future__ import annotations

import logging

from app.enums import BackupKind
from app.exceptions import BackupCorrupted, BackupError, BackupFailed
from app.gateways import get_gateway
from app.messages import backup_failed_message
from app.models import Backup, Member
from app.permissions import require_admin

logger = logging.getLogger(__name__)


# The number of backups kept (team decision of 2026-11-29, CR-32): about a month of nightly backups.
KEPT_BACKUPS = 30


def _require_admin(actor) -> None:
    require_admin(actor, "manage the backups")


class BackupService:
    """Business service: database backup and restore (sequence diagram 6).

    - AUTO: the nightly job (`python manage.py backup_database`); on failure it tries once more,
      then emails the members and raises BackupFailed.
    - MANUAL: an administrator, from the Administration page ("Download a backup"); on failure
      BackupFailed ("Backup failed, please try again").
    - Restore: an administrator, explicitly confirmed; the data of now is backed up first, so a
      restore can itself be undone.

    Retention (team decision of 2026-11-29, CR-32): the KEPT_BACKUPS latest backups are kept; the
    older ones (file and record) are deleted after each new backup.
    """

    def create(self, kind: str = BackupKind.MANUAL, *, actor=None, keep=None) -> Backup:
        """Make a backup and return it (its file is checked), then keep only the KEPT_BACKUPS
        latest ones (`keep`, a backup, is never deleted). A MANUAL backup needs an administrator
        (PermissionDenied). Raises BackupFailed."""
        if kind not in BackupKind.values:
            raise ValueError(f"Unknown backup kind: {kind!r}")
        if kind == BackupKind.MANUAL:
            _require_admin(actor)
        attempts = 2 if kind == BackupKind.AUTO else 1  # "log the error and retry once"
        for attempt in range(1, attempts + 1):
            backup = Backup(kind=kind)
            try:
                backup.create()
            except BackupFailed as error:
                logger.exception("Backup %s failed (attempt %s/%s).", kind, attempt, attempts)
                failure = error
            else:
                self._delete_old_backups(keep=keep)
                return backup
        if kind == BackupKind.AUTO:
            self._alert_the_members(failure)
        raise failure

    def verify_integrity(self, backup: Backup) -> bool:
        """Tell whether the backup file is there and intact (see Backup.verify_integrity)."""
        return backup.verify_integrity()

    def backups(self, actor):
        """Every backup, newest first. Administrators only."""
        _require_admin(actor)
        return Backup.objects.order_by("-created_at", "-pk")

    def restore(self, actor, backup: Backup, *, confirmed: bool = False) -> Backup:
        """Replace all the data by the backup's. Administrators only, and only when `confirmed`
        (the page asks first). The current data is backed up first (MANUAL); that backup is
        returned. Raises PermissionDenied, ValueError (not confirmed), BackupCorrupted (nothing
        changed), BackupFailed (the safety backup failed: nothing changed) and BackupError.
        """
        _require_admin(actor)
        if not confirmed:
            raise ValueError("Restoring replaces all the data: it must be confirmed.")
        if not backup.verify_integrity():
            raise BackupCorrupted("This backup file is missing or damaged: nothing was changed.")
        safety = self.create(BackupKind.MANUAL, actor=actor, keep=backup)  # not the one restored
        backup.restore()
        return safety

    @staticmethod
    def _delete_old_backups(*, keep=None) -> list[Backup]:
        """Delete the backups older than the KEPT_BACKUPS latest ones (file and record), except
        `keep`. A file that cannot be deleted is logged; the record is deleted anyway."""
        latest = Backup.objects.order_by("-created_at", "-pk").values_list("pk", flat=True)
        kept = set(latest[:KEPT_BACKUPS]) | ({keep.pk} if keep is not None else set())
        old = list(Backup.objects.exclude(pk__in=kept))
        for backup in old:
            try:
                backup.path.unlink(missing_ok=True)
            except (BackupError, OSError):
                logger.exception("The old backup file %s could not be deleted.", backup.file_path)
            backup.delete()
        return old

    @staticmethod
    def _alert_the_members(error) -> None:
        """Email the alert to every active member with an address (sequence diagram 6).

        TODO(question): every member (as in sequence 6) or the administrators only?
        """
        subject, body = backup_failed_message(error=str(error))
        gateway = get_gateway()
        emails = (
            Member.objects.filter(is_active=True).exclude(email="").values_list("email", flat=True)
        )
        for email in emails:
            try:
                gateway.send_email(email, subject, body)
            except Exception:
                logger.exception("The backup alert could not be emailed to %s.", email)
