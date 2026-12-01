"""python manage.py backup_database: the nightly backup of sequence diagram 6 (cron)."""

from django.core.management.base import BaseCommand, CommandError

from app.enums import BackupKind
from app.exceptions import BackupError
from app.services import BackupService


class Command(BaseCommand):
    help = (
        "Back up the database (kind AUTO) into BACKUP_DIR and check the file. On failure it tries "
        "once more, then emails the members and ends with an error. Run it every night."
    )

    def handle(self, *args, **options):
        try:
            backup = BackupService().create(BackupKind.AUTO)
        except BackupError as error:
            raise CommandError(f"Backup failed: {error}") from error
        self.stdout.write(
            self.style.SUCCESS(f"Backup written: {backup.path} (sha256 {backup.checksum})")
        )
