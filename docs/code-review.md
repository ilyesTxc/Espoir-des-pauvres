# Code review (Step 17)

Step 4 of the work plan of the README. Review of `Backend/` along four axes: functional coverage, input
validation, robustness, security (OWASP Top 10). The high and medium points were corrected, each with tests
(`Backend/tests/test_step17_review.py`, groups R1 to R7), unless a team decision is missing. No business rule
decided by the team (`docs/gherkin-traceability.md`, "Decisions") was changed.

**Result (Step 17):** 996 tests pass (910 before + 86 new), 2 skipped, 0 failure.

**Step 17b (team decisions of 2026-11-29):** CR-06, CR-09, CR-10 and CR-32 are corrected (reference data pages,
account editing, annual report page, retention of the 30 latest backups). 1122 tests pass (996 + 112 in
`tests/test_step17b_admin.py` + 14 new addresses in the generated access test of Step 17), 2 skipped, 0 failure.
`ruff check`, `ruff format --check`, `makemigrations --check`: clean; bandit: no issue; `check --deploy`: no
issue; radon: no function of rank C.

**Step 17c (team decisions of 2026-11-29):** CR-07, CR-08 and CR-11 are corrected (all the offers with a
filter and the correction of an offer in progress, the reception shuttle sheet, the date checks). 1184 tests
pass (1122 + 58 in `tests/test_step17c_offers.py` + 4 new addresses in the generated access test), 2 skipped,
0 failure; ruff, `makemigrations --check`, bandit: clean; radon: no function of rank C. Only CR-28 and CR-31
(low) stay not corrected.

## Tools

| Tool | Command | Result |
| --- | --- | --- |
| bandit 1.9.4 | `bandit -q -r app -x app/migrations` | no issue (exit 0), before and after the corrections |
| Django deploy check | `DEBUG=0 SECRET_KEY=<64 random characters> ALLOWED_HOSTS=espoir.example.tn python manage.py check --deploy --fail-level WARNING` | "System check identified no issues (0 silenced)", before and after |
| Search with 1000 items | `test_the_search_answers_in_under_2_seconds_with_1000_items` (web page, category + keyword + `width > 1`) | 0.07 to 0.11 s per request (limit 2 s) |

## Grid

Severity: **H** high, **M** medium, **L** low, **OK** checked, nothing to correct. Line numbers are those of
the code after Step 17 unless "before".

| # | Point | Axis | Sev. | Evidence | Correction | Test |
| --- | --- | --- | --- | --- | --- | --- |
| CR-01 | The carrier could not confirm the delivery of an offer on the web: every answered link showed "already answered" (409). An offer with transport never entered the stock through the site (F1.4, F1.7, US09, Gherkin "the carrier confirms the delivery") | Functional | H | before: `app/views/confirmation.py:56-62` (`load` raises AlreadyAnswered -> 409); `docs/ai-notes/step-09-web-base.md` "Not done on purpose"; `ConfirmationService.confirm_delivery` had no caller | `ConfirmationService.follow_up(token)` (`app/services/confirmation_service.py:101`, shared check `_follow_up_link` :120); the link page offers "I confirm the delivery" (`app/views/confirmation.py:73`, `_follow_up` :116, `templates/confirmation/follow_up.html`) | R1, 7 tests (delivery, items created, second delivery 409, donor link, before confirmation, wrong action 400, CSRF) |
| CR-02 | The notification panel had no page: the links of the parties without email (or whose email failed) were put in the member's panel, which nobody could see. Those orders could only expire | Robustness / Functional | H | `app/models/order.py:115-119` (`DeliveryFailed` -> `send_to_panel`), `app/models/confirmation.py:124`; no view, no URL (`docs/ai-notes/step-10-web-pages.md`, "Not done on purpose") | `app/views/notifications.py` (list, mark read, mark all read), URLs `/notifications/...`, menu entry with an unread badge (`app/context_processors.py` `unread_notifications`), home tile | R3, 11 tests (login needed, link shown, badge, other member, answered link, read, read all, IDOR 404, POST only, refusal, not cached) |
| CR-03 | The dépôt-vente could not confirm the sale and the amount paid back on the web (F2.7, US17): a deposited item stayed AT_CONSIGNMENT for ever | Functional | M | before: same as CR-01; `ConfirmationService.confirm_sale` had no caller | Same follow-up page: sale date + amount form (`SaleForm`, `app/views/confirmation.py`), service errors shown on the form | R2, 9 tests (form shown, sale recorded, 5 wrong inputs, sold twice 409, taken back 409) |
| CR-04 | Double click on "Save the offer" or "Add" saved the offer or the line twice (duplicates in the lists and in the statistics) | Robustness | M | before: `app/views/offers.py` `offer_new`, `offer_add_line` (no protection) | A hidden `submission` key per page shown (`app/context_processors.py` `submission_key`), `app/views/once.py:18` `once(request)`: the key is saved in the same transaction (unique, new model `FormSubmission`, migration 0011); a second sending shows "already saved"; the key is kept only on success | R4, 6 tests |
| CR-05 | A member could not change their own password (only the administrator's initial one); `AuthService.change_password` had no page | Security (A07) | M | before: `app/services/auth_service.py:97` unused by the views | `/password/` (`app/views/auth.py:80`, link on the member's name in the top bar): current password checked, password rules, the other sessions end, this one stays open | R7, 9 tests |
| CR-06 | Pages for the reference data (categories, places, carriers, vehicles, beneficiaries, requesters, dépôt-ventes) did not exist: they were created in the Django shell only (F5.4, US27, US18) | Functional | H | before: no view; `docs/ai-notes/step-10-web-pages.md` question 2 | **Corrected in Step 17b** (team decision of 2026-11-29: administrators only). `ReferenceDataService` (`app/services/reference_data_service.py`): list, create, change, delete an unused element (`usage` counts every relation; `ReferenceInUse` otherwise); a category is never under its own subcategory. Pages `app/views/reference_data.py` (`/administration/settings/...`): admin only, CSRF, once per form, delete after a confirmation page | `tests/test_step17b_admin.py`: every view refused to visitors and members, creation of each list, change, errors, subcategories and cycle, used element of each list not deleted, unused one deleted after confirmation, double sending |
| CR-07 | The offers list showed only the offers to process; correcting an offer meant adding a line only (F1.5, US05: "list all offers ... and correct it") | Functional | M | before: `app/services/offer_service.py:17` `TO_PROCESS` (TODO(question)); no edit page | **Corrected in Step 17c** (team decision of 2026-11-29): `OfferService.offers(filter)` (to process by default, all, or one status; `OFFER_FILTERS`), filter on the Offers page; `check_correctable`, `correct_offer` (donor, date, transport needed), `correct_line`, `remove_line` (the last line stays): only while IN_PROGRESS, otherwise "This offer can no longer be corrected...". Pages `offer_edit`, `offer_line_edit`, `offer_line_delete` (CSRF, once); TODO(question) of TO_PROCESS removed | `tests/test_step17c_offers.py`: the default filter, all, each status, unknown filter, order; correction of the offer and of a line, errors, last line, line of another offer 404, every status after the acceptance refused, correction again after a donor's refusal, double sending |
| CR-08 | No reception shuttle sheet for an offer (F1.6, US11); the shuttle sheet existed for redistributions only | Functional | M | before: `app/services/pdf_service.py` (tracking, referencing, item sheets only) | **Corrected in Step 17c** (content decided on 2026-11-29): `PdfService.reception_sheet` (A4: offer reference, donor, carriers and transport date, lines with nature, quantity, description, signature boxes of the donor, the carrier and the association member: `pdf_layout.signatures`); button "Reception shuttle sheet (PDF)" on the offer page (`offer_reception_pdf`) | `tests/test_step17c_offers.py`: button, content, offer without transport, transport not planned, unknown offer 404 |
| CR-09 | Accounts: create, deactivate, reactivate; no edit (F5.7, US03 "create, edit and disable") | Functional | M | before: `app/views/administration.py` | **Corrected in Step 17b** (team decision of 2026-11-29): `AuthService.update_member` (name, email, phone, administrator role; the last active administrator keeps the role, administrators locked during the check) and `set_member_password` (Django password rules, every session of the member closed); `Member.set_admin_role` (a plain save still never promotes). Pages `account_edit`, `account_password` | `tests/test_step17b_admin.py`: change, wrong name or email, give and remove the role, last administrator, deactivated administrator not counted, password rules, sessions closed, own password |
| CR-10 | Annual report: `PdfService.annual_report` existed, no page (F5.3, US26, "Could") | Functional | L | before: `app/services/pdf_service.py` `annual_report` without caller | **Corrected in Step 17b** (team decision of 2026-11-29; no archive): admin page "Annual report" (`app/views/administration.py` `annual_report`): choice of a year with data, the PDF (`PdfService.annual_report` with `StatisticsService.sections`) is downloaded, never cached | `tests/test_step17b_admin.py`: years offered, PDF of a year (title, period, statistics parts), year without data refused |
| CR-11 | Incoherent dates were accepted | Validation | M | before: `app/services/transport_service.py` `plan`, `app/models/redistribution.py` `record` (TODO(question)) | **Corrected in Step 17c** (team decision of 2026-11-29): the acceptance date is not before the date of the offer (`Offer._check_acceptance_date`, also for the default date "today"); the transport of a direct gift is not before its request date (`DirectGift.clean`). The error is shown on the field (`acceptance_date`, `transport_date`); nothing is kept. The other dates are not compared (decision); the date TODO(question) removed (transport_service, redistribution, consignment_deposit) | `tests/test_step17c_offers.py`: valid and invalid dates for offers (service and decision form) and for direct gifts (service and form, the planned transport undone) |
| CR-12 | Quantities and amounts | Validation | OK | `app/models/offer_line.py:16` (quantity >= 1), amounts `MinValueValidator(0)` (biannual_sale, consignment_deposit), `consignment_deposit.py` `_amount` (>= 0, 3 decimals) | - | Steps 4, 8, 10; R2 (negative and 4-decimal amounts on the link page) |
| CR-13 | Empty fields and web forms: every rule is the service's, the errors are shown on their field; login, refusal reason (max 1000), statistics year (choices), search operator (choices), properties ("name: value") | Validation | OK | `app/views/errors.py` `show_errors`; `app/forms.py`; `app/models/confirmation.py:23` | - | Steps 9, 10, 12 |
| CR-14 | Invalid tokens: unknown, empty, expired, cancelled, answered | Validation / Security | OK | `app/services/confirmation_service.py` `load` (InvalidToken -> 404), `app/models/confirmation.py:75` `compare_digest`, `require_open` (410 / 409) | - | Steps 3, 9 |
| CR-15 | Invalid restore files: missing, modified, not a JSON list | Validation | OK | `app/models/backup.py:87` `verify_integrity` (SHA-256 recorded at creation + JSON list) checked before anything changes (`app/services/backup_service.py:74`) | - | Step 13 |
| CR-16 | Double answer on a link, double delivery, concurrent answers | Robustness | OK | `require_open` (first answer final), `ConfirmationService._lock_order` and `select_for_update` in `Offer.receive`, `ConsignmentDeposit.record_sale`, `LoginThrottle`, `ReferenceCounter` | - | Steps 3, 6, 8; concurrency tests on MySQL (CI); R1 (second delivery 409), R2 (second sale 409) |
| CR-17 | Transactions: an offer with its lines, a redistribution with its transport, a restore: all or nothing | Robustness | OK | `OfferService.create_offer` (atomic), `app/views/redistributions.py` `_record`, `Backup.restore` (one transaction) | - | Steps 4, 8, 10, 13 |
| CR-18 | Expiry after 7 days | Robustness | OK | `expire_orders` (cron, README) + expiry when a link is opened (`require_open`) | - | Steps 3, 8, 13, Gherkin |
| CR-19 | An email that cannot be sent | Robustness | OK (with CR-02) | `app/models/order.py:115-119` (panel), `app/services/notification_service.py` `notify` (saved first, failure logged), `backup_service._alert_the_members` (logged) | CR-02 makes the panel visible | Steps 3, 3b, 13; R3 |
| CR-20 | CSRF (A01/A05) | Security | OK | `CsrfViewMiddleware`, `{% csrf_token %}` in every POST form (the new ones included), logout POST only | - | Step 9 (strict CSRF client), R1 |
| CR-21 | XSS (A03) | Security | OK | Django auto-escaping, no `|safe` / `mark_safe` / `format_html` in `app/` (grep); PDF text escaped (`app/services/pdf_layout.py` `text`, `html.escape`) | - | Steps 9, 11 |
| CR-22 | Injection (A03) | Security | OK | ORM only, no `raw` / `extra` / `cursor` (grep); search keywords through `icontains`; property names compared in Python | - | Step 7 |
| CR-23 | Access control on every view (A01) | Security | OK | every view `member_required` or `admin_required` (`app/views/access.py`), except the login page and the public link page; the admin services check the actor too (`_require_admin`) | - | R5: **46** addresses refuse an anonymous visitor (GET and POST), the **14** administration addresses refuse a member (35 and 7 in Step 17, more with the pages of Steps 17b and 17c) |
| CR-24 | IDOR (A01) | Security | OK | notifications filtered by recipient (`NotificationService.mark_read`: another member's -> 404); backups and accounts admin only; offers, items, redistributions are shared by all the members (one role in the specification) | - | R3, Steps 9, 13 |
| CR-25 | Link tokens (A02/A07) | Security | OK | `secrets.token_urlsafe(32)` (256 bits, `app/models/confirmation.py:28`), unique, compared in constant time, valid 7 days, first answer final; the follow-up (delivery, sale) only for the CONFIRMED carrier / shop link of the current request | - | Steps 3, 6, 8; R1, R2 |
| CR-26 | Passwords (A02/A07) | Security | OK | Django hashing (PBKDF2), 4 password validators (`config/settings.py:110`), `sensitive_post_parameters` on login and password change, pages never cached | CR-05 | Steps 2, 9; R7 |
| CR-27 | Sessions (A07) | Security | OK | 1 hour without activity (`config/settings.py:120`), HttpOnly, Secure and HSTS in production (:127-132), session key changed at login (Django `login`), sessions emptied on deactivation and restore | - | Steps 2, 9, 13 |
| CR-28 | Login blocking: per IP address (5 failures, 15 minutes), REMOTE_ADDR only (X-Forwarded-For can be forged) | Security (A07) | L | `app/services/auth_service.py:16`, `config/settings.py:135-136` | **Not corrected**: a slow guessing from many addresses on one account is not limited; the rule (per IP) is the specification's; per account blocking would let anyone lock a member out. To decide | Step 2 |
| CR-29 | Restore of a backup (A04/A08) | Security | OK | administrators only, explicit tick box, integrity check, safety backup first, sessions emptied, only files of BACKUP_DIR (no upload) | - | Step 13 |
| CR-30 | Secrets in the code (A05) | Security | OK | `SECRET_KEY` from the environment, the application refuses to start without it when DEBUG is off; the development key only with DEBUG; `.env` git-ignored and not tracked (`git ls-files`); no password in the code (`git grep`) | - | Step 7b |
| CR-31 | `AuthService.create_member` does not check the actor in the service (the other account actions do); its docstring said "open to any visitor" | Security (defence in depth) | L | `app/services/auth_service.py:71` | Docstring corrected; **check not added**: the only caller is admin only, and the signature is used by the Step 2 tests | Step 10 (admin only page) |
| CR-32 | Backup files were never deleted | Robustness | L | before: `app/services/backup_service.py:31` TODO(question) | **Corrected in Step 17b** (team decision of 2026-11-29): `KEPT_BACKUPS = 30` in `app/services/backup_service.py`; after each new backup (manual, automatic or the safety backup of a restore) the older ones are deleted, file and record; the backup being restored is never deleted | `tests/test_step17b_admin.py`: the constant, only the latest kept, automatic backups counted, 30 with the real constant, restoring the oldest keeps it, a missing file does not stop the backup |
| CR-33 | The panel shows personal links (tokens) to the member who must pass them on | Security | L | `app/views/notifications.py` | By design (Step 3b): only the member who created the order sees them; the page is never cached | R3 |
| CR-34 | Search time: the property filter runs in Python on the matching items | Performance | L | `app/services/search_service.py:67` | Measured with 1000 items: 0.07-0.11 s. No change | R6 |

## Coverage of the requirements

| Requirement | Code | Tests |
| --- | --- | --- |
| F1.1 Record an offer | `OfferService.create_offer`, `views/offers.py` `offer_new` | `test_step04_orders.py`, `test_step05_services.py`, `test_step10_web_pages.py`, R4 |
| F1.2 Decide on an offer | `OfferService.decide`, `offer_decide` | `test_gherkin_double_verification.py`, `test_step10_web_pages.py` |
| F1.3 Acceptance details | `Offer.accept`, `TransportService.plan`, `_details` | Gherkin "Incomplete acceptance details", `test_step10_web_pages.py` |
| F1.4 Validate the offer (items at delivery) | `Offer.receive`, `ConfirmationService.confirm_delivery`, link page (CR-01) | Gherkin "All parties confirm", `test_step06*`, R1 |
| F1.5 Consult and edit offers | `OfferService.offers` (filter, CR-07), `offer_list`, `offer_detail`, `correct_offer`, `correct_line`, `remove_line`, `offer_add_line` | `test_step10_web_pages.py`, `tests/test_step17c_offers.py` |
| F1.6 Print offer documents | `PdfService.tracking_sheet`, `referencing_sheet`, `item_sheet`, `reception_sheet` (CR-08) | `test_step11_pdf.py`, `tests/test_step17c_offers.py` |
| F1.7 Confirm the offer | `Order.request_confirmations`, `ConfirmationService`, link page | Gherkin "Double verification" (6 scenarios), `test_step03*`, `test_step09_web_base.py` |
| F2.1 Stock by place | `StockService.stock_by_place`, `stock/by_place.html` | `test_step06_stock.py`, `test_step10_web_pages.py` |
| F2.2 A4 item sheet | `PdfService.item_sheet` | `test_step11_pdf.py` |
| F2.3 Change place | `StockService.change_place`, `item_move` | `test_step06_stock.py`, `test_step10_web_pages.py` |
| F2.4 - F2.8 Redistribute (4 destinations) | `RedistributionService.record`, the 4 models, `redistribution_new` | `test_step08_redistributions.py`, `test_step10_web_pages.py`, Gherkin "Redistribute an item" |
| F2.9 Several dépôt-ventes | `ConsignmentShop`, dropdown of `ConsignmentForm`, list extended on the admin page (CR-06) | `test_step08_redistributions.py`, `tests/test_step17b_admin.py` |
| F2.10 Item history | `HistoryEvent`, `stock/item.html` | `test_step06_stock.py`, Gherkin |
| F2.11 Print stock documents | `PdfService.stock_sheet`, `shuttle_sheet` | `test_step11_pdf.py` |
| F2.12 Confirm the redistribution | `Redistribution` (Order), link page | Gherkin "Direct gift confirmed by the beneficiary and the carrier", `test_step08*`, `test_step09*` |
| F2.13 Take back from a dépôt-vente | `RedistributionService.take_back`, `item_take_back` | `test_step08*`, `test_step10*`, R2 (taken back item cannot be sold) |
| F2.7 sale and amount paid back | `ConfirmationService.confirm_sale`, link page (CR-03) | `test_step08*`, R2 |
| F3.1 - F3.4 Search | `SearchService.search`, `views/search.py` | `test_step07_search.py`, Gherkin "Search the stock", R6 |
| F4.1 - F4.7 Statistics | `StatisticsService`, `StatisticsTables`, `views/statistics.py` | `test_step12_statistics.py`, Gherkin "Nobody confirms within 7 days" |
| F4.8 Print / export PDF | `PdfService.statistics_report`, `statistics_pdf` | `test_step12_statistics.py`, `test_step11_pdf.py` |
| F5.1 Back up | `BackupService.create`, `backup_database` (cron), admin page | `test_step13_backup.py` |
| F5.2 Restore | `BackupService.restore`, `backup_restore` | `test_step13_backup.py` |
| F5.3 Archive and annual report | `PdfService.annual_report`, admin page `annual_report` (CR-10); no archive (team decision) | `test_step11_pdf.py`, `tests/test_step17b_admin.py` |
| F5.4 Settings | `ReferenceDataService`, `app/views/reference_data.py` (administrators, CR-06); members: F5.7 | `tests/test_step17b_admin.py` |
| F5.5 Log out | `logout_view` (POST), 1-hour session | Gherkin "Session expired", `test_step09_web_base.py` |
| F5.6 Log in | `AuthService.login`, `login_view`, `LoginThrottle` | Gherkin "Log in", `test_step02*`, `test_step09*` |
| F5.7 Manage accounts | `AuthService.create_member`, `update_member`, `set_member_password`, `deactivate_member`, `reactivate_member`, `change_password` (CR-05, CR-09) | `test_step02*`, `test_step10*`, R7, `tests/test_step17b_admin.py` |

| User story | Covered by | State |
| --- | --- | --- |
| US01 log in, US02 log out / timeout | F5.5, F5.6 | covered |
| US03 create, edit, disable accounts | F5.7, CR-09 | covered (since Step 17b) |
| US04 record an offer | F1.1 | covered |
| US05 list, open, correct offers | F1.5, CR-07 | covered (since Step 17c) |
| US06 Yes / No / In progress, US07 acceptance details | F1.2, F1.3 | covered |
| US08 donor confirms | F1.7 | covered |
| US09 carrier confirms pickup and delivery | F1.7, F1.4, CR-01 | covered (since Step 17) |
| US10 one item per unit, unique reference | F1.4 | covered |
| US11 tracking, referencing, reception shuttle sheets | F1.6, CR-08 | covered (since Step 17c) |
| US12 stock by place, US13 A4 item sheet, US14 change place | F2.1 - F2.3 | covered |
| US15 redistribute, US16 beneficiary confirms | F2.4 - F2.8, F2.12 | covered |
| US17 dépôt-vente confirms deposit, sale and amount | F2.7, CR-03 | covered (since Step 17) |
| US18 choose the dépôt-vente from an extensible list | F2.9, CR-06 | covered (since Step 17b) |
| US19 item history | F2.10 | covered |
| US20 stock sheet, redistribution shuttle sheet | F2.11 | covered |
| US21 search | F3 | covered (< 2 s with 1000 items) |
| US22 statistics, US23 PDF export | F4 | covered |
| US24 backups, US25 restore | F5.1, F5.2 | covered |
| US26 archive and annual report | F5.3, CR-10 | covered: the annual report (since Step 17b); no archive, by team decision |
| US27 categories and settings | F5.4, CR-06 | covered (since Step 17b, administrators) |
| US28 buyer confirms | F2.6, F2.12 | covered |
| US29 expiry after 7 days | F1.7, F2.12 | covered |
| US30 take back from a dépôt-vente | F2.13 | covered |

## Not corrected, with the reason

| # | Severity | Reason |
| --- | --- | --- |
| CR-28 login blocking per IP only | L | The rule is the specification's (per IP); blocking per account opens a denial of service on members. |
| CR-31 actor check in `create_member` | L | Defence in depth only; the only caller is admin only and the signature is used by Step 2 tests. |
