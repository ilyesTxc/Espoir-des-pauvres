# Step 17b: administration pages (team decisions of 2026-11-29)

**Asked:** apply the team decisions on four points of the code review: CR-06 reference data pages for the
administrators (list, create, change; no deletion of a used element, a confirmation before deleting an unused
one; admin only, CSRF, once per form), CR-09 change an account (name, email, phone, administrator role) and set
its password (Django rules, the member's sessions closed; the last administrator keeps the role), CR-10 an
"Annual report" admin page (PDF of a chosen year, no archive), CR-32 keep the 30 latest backups (named
constant); English interface, Administration menu; tests in `tests/test_step17b_admin.py`; update
`docs/code-review.md`.

**Done**
- CR-06: `app/services/reference_data_service.py` `ReferenceDataService` (administrators only, through
  `app/permissions.py` `require_admin`, now shared by AuthService and BackupService): the seven lists
  (`KINDS`: categories, storage places = garde-meubles, dépôt-ventes, carriers, vehicles, beneficiaries,
  requesters), `save` (full_clean; a storage place is a garde-meuble, a dépôt-vente a DEPOT_VENTE place; a
  category never under itself or one of its subcategories), `usage` (counts every relation, those of the parent
  model too: a dépôt-vente is a place), `delete` (only unused; `ReferenceInUse` with what uses it; a deletion that
  fails because of a new use is also `ReferenceInUse`), `category_rows` ("Furniture > Chairs"). Pages
  `app/views/reference_data.py` and `templates/administration/reference_*.html`; the forms in `app/forms.py`
  (`REFERENCE_FORMS`).
- CR-09: `AuthService.update_member` (name required, email valid, phone, role; `_keep_one_administrator` locks
  the active administrators, so two removals at the same time cannot leave none) and
  `AuthService.set_member_password` (password rules, `Member.log_out`). `Member.set_admin_role` is the only way
  to change the role: a plain `save` still never promotes a member (Step 2 test unchanged). Pages
  `account_edit` and `account_password` (an administrator setting their own password logs in again: their
  session is ended cleanly, it was closed with the others).
- CR-10: page `annual_report` (`/administration/annual-report/`): a year with data, the PDF
  `annual-report-<year>.pdf` downloaded (`pdf_response(..., download=True)`), never cached.
- CR-32: `KEPT_BACKUPS = 30` in `app/services/backup_service.py`; `_delete_old_backups` after every new backup
  (manual, automatic, the safety backup of a restore); the backup being restored is never deleted (`keep`); a file
  that cannot be deleted is logged.
- Administration sub-menu (`templates/administration/_nav.html`): Accounts and backups, Reference data, Annual
  report; "Change" link on each account; English texts as the other pages.
- radon: `update_member` and the link page view were split (`_checked_account`, `_keep_one_administrator`,
  `_answer`): no function of rank C.

**Tests:** `tests/test_step17b_admin.py`, 112 tests: every new view refused to an anonymous visitor and to a
member (GET and POST), the services refuse a member, CSRF; each list created and listed, change, errors,
unique plate number, subcategories and cycle, the new elements offered by the other forms, garde-meubles without
the dépôt-ventes, 404; deletion of an unused element after confirmation, a used element of each of the seven
lists not deleted (page and POST), the usage text, double sending; accounts (change, errors, role given and
removed, last administrator, deactivated administrator not counted, plain save never promotes), passwords
(sessions closed, rules, own password, never shown); annual report (years, PDF content, year refused);
retention (constant, latest kept, automatic counted, 30 with the real constant, restoring the oldest,
missing file). Changed: `tests/test_structure.py` (the new service, as for TransportService) and
`tests/test_step17_review.py` (a sample `kind` for the generated access test, which now also checks the new
addresses).

**Readings used (to check)**
- "Used" means any record that refers to the element, whatever the relation (an old transport counts for a
  carrier).
- The role is `is_staff`; `is_superuser` is never changed by the pages.
- "Last administrator": the last active one; a deactivated administrator does not count.
- The safety backup made before a restore counts in the 30.

**Not done on purpose:** an archive of the year (team decision); deleting accounts (not asked: deactivate).

**Open questions**
1. May an administrator deactivate the last active administrator (today yes, Step 10 question 4)? The same
   rule as for the role would be consistent.
2. Should an element that is used be "hidden" from the dropdowns instead of deleted (e.g. a carrier who no
   longer works with the association)?

**Result:** `pytest -q`: 1122 passed, 2 skipped (the concurrency tests, SQLite), 0 failure; `ruff check .`,
`ruff format --check .`: clean; `makemigrations --check --dry-run`: no changes; bandit and
`check --deploy`: no issue.
