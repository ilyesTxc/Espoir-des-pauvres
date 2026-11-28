# Step 13: Backup, BackupService and the scheduled jobs

**Asked:** implement `Backup` and `BackupService` (no `NotImplementedError` left): a backup file an administrator
can download, and an automatic backup; restore for administrators only, confirmed before the data is
overwritten; `manage.py` commands `expire_orders` (daily, runs `check_expired`) and `backup_database` (nightly);
the cron lines in the README (Getting started). Rules from sequence diagram 6; `docs/specifications.md` does
not exist.

**How a backup works** (`app/models/backup.py`)
- `Backup.create()`: Django export (`dumpdata`, JSON, natural keys) of every table except content types,
  permissions (Django rebuilds them), sessions (transient) and the backups themselves; written in `BACKUP_DIR`
  (setting, default `Backend/backups`, git-ignored, outside `static/`), folder `0700` and file `0600` (personal
  data and password hashes); SHA-256 checksum; `verify_integrity()`; then the record is saved. Any failure
  removes the partial file and saves nothing (`BackupFailed`).
- `Backup.verify_integrity()`: the file exists, its SHA-256 is the recorded one, it is a complete export (a JSON
  list). A file name trying to leave `BACKUP_DIR` (`../`, absolute) is refused.
- `Backup.restore()`: only an intact file (`BackupCorrupted` otherwise); in **one transaction** every data table
  is emptied (SQL, so the history's append-only rule of the application does not apply) and the export is
  loaded again (`loaddata`). On any error everything is rolled back: nothing changes. The list of the backups is
  kept; the sessions are emptied (everybody logs in again).
- `dumpdata` was chosen over `mysqldump`: it works the same on SQLite (tests, CI) and MySQL, without an external
  tool, and its file can be checked.

**BackupService** (`app/services/backup_service.py`, sequence 6)
- `create(kind, actor=)`: MANUAL needs an administrator; AUTO (the nightly job) needs nobody. AUTO "logs the error
  and retries once", then emails the alert to every active member with an address and raises `BackupFailed`.
- `restore(actor, backup, confirmed=True)`: administrators only, `confirmed` required, the file checked first;
  **the current data is backed up first** (MANUAL), so a restore can itself be undone; that backup is returned.
- `verify_integrity(backup)`, `backups(actor)` (administrators only, newest first).

**Commands** (`app/management/commands/`): `expire_orders` (prints how many orders expired and which) and
`backup_database` (prints the file and its SHA-256; ends with an error after the alert if it fails). README
"Getting started": the `.env` to create, the two jobs and their crontab lines (00:15 and 02:30, with a log file).

**Pages** (Administration, administrators only): the list of the backups (date, automatic or manual, size),
"Faire une sauvegarde maintenant" (POST; "Sauvegarde terminée le ..." or "Backup failed, please try again" as in
sequence 6), "Télécharger" (only an intact file, as an attachment, never cached), "Restaurer…" (a page that says
what will be lost and that a backup of now is made first, a box to tick, then the restore; the administrator is
logged out and told which backup holds the data of before).

**Bug found by a test:** the restore page used `RestoreForm(request.POST or None)`. An unticked box sends an empty
POST, so the form was never checked: nothing was restored (good) but no message said why. The form is now bound
on every POST.

**Other changes:** exceptions `BackupError` > `BackupFailed`, `BackupCorrupted`; alert texts (fr/en) in
`app/messages.py`; `BACKUP_DIR` in the settings and `.env.example`; `backups/` in `Backend/.gitignore`;
`RestoreForm`; `test_structure.py` (the backup methods take arguments now). No migration (the model's fields did
not change).

**Tests:** `tests/test_step13_backup.py` (49 tests, every backup in a temporary folder): the file, its rights and
content; who may back up; integrity (changed, missing, not an export, bad name); failures (no retry for MANUAL,
one retry then the alert for AUTO, no alert when the retry works, partial file removed); restore (data of the
backup back, references go on, history still append-only, sessions ended, confirmation required, administrators
only, damaged file refused, a failing load changes nothing); both commands; the cron lines in the README; the
pages.

**Open questions**
1. How long are the backups kept? Today never deleted (one file a night). Keep the last 30 nights?
2. The alert goes to every active member with an email (sequence 6 says "the members"). Administrators only?
3. The backup files are not encrypted. Should they be (they hold personal data and password hashes)? And should
   a copy go to another machine (today they stay on the server)?
4. A backup made by an older version of the application (before a migration) may not load: the restore then
   fails and changes nothing. Record the version in the backup?
5. Restoring while other members are working: their sessions end. Announce it first?

**Result:** ruff, ruff format, bandit and `makemigrations --check` clean; `check --deploy --fail-level WARNING`
with production variables: no issues; 906 tests green + 2 skipped (the two concurrency tests, SQLite); the backup
model, service, commands and pages 100 percent covered.
