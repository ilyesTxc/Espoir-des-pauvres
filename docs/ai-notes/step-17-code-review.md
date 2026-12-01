# Step 17: code review

**Asked:** step 4 of the work plan of the README: a full review along four axes (functional coverage of F1-F5
and of the user stories, validation, robustness, security / OWASP Top 10) with file:line, severity and state;
bandit and `check --deploy` with production variables; the search in under 2 seconds with 1000 items; correct
the high and medium points with a test each, without changing a business rule decided by the team;
`docs/code-review.md` (grid, coverage table, tool results, points not corrected).

**Measured first:** bandit 1.9.4 `-q -r app -x app/migrations`: no issue. `check --deploy --fail-level WARNING`
with `DEBUG=0`, a 64-character random `SECRET_KEY` and `ALLOWED_HOSTS`: no issue. Both again after the
corrections: same.

**Found and corrected** (details and evidence in `docs/code-review.md`)
- CR-01 (high): the carrier could not confirm the delivery of an offer on the web (an answered link showed
  "already answered"), so an offer with transport never entered the stock through the site.
  `ConfirmationService.follow_up(token)` tells what an answered link can still do; the link page then offers
  "I confirm the delivery" (`confirm_delivery`, which existed). Shared check `_follow_up_link` for the delivery
  and the sale.
- CR-02 (high): the notification panel had no page, so the links of the parties without email (or whose email
  failed) could not be passed on. New `/notifications/` page (links to pass on, notices, mark as read), menu
  entry with an unread badge, home tile.
- CR-03 (medium): the dépôt-vente could not confirm the sale and the amount paid back on the web. Same follow-up
  page, with a sale date and amount form; the service's errors are shown on it.
- CR-04 (medium): a double click saved an offer or a line twice. Hidden `submission` key per page shown,
  `app/views/once.py` saves it in the same transaction (new model `FormSubmission`, unique key, migration
  0011); a second sending says "already saved". `tests/test_structure.py` lists the new technical model (as for
  LoginThrottle and Notification).
- CR-05 (medium): no page to change one's own password. `/password/` (link on the member's name): current
  password checked, password rules, the other sessions end, this one stays open.
- Added `TODO(question)` for the date orders that no rule defines (CR-11); corrected the docstring of
  `AuthService.create_member` ("open to any visitor" while only the admin page calls it).

**Tests:** `tests/test_step17_review.py`, 86 tests: R1 delivery (7), R2 sale (9), R3 panel (11), R4 double
sending (6), R5 access control generated from the URL list (35 addresses refuse an anonymous visitor in GET and
POST, the 7 administration addresses refuse a member, and the list itself), R6 search with 1000 items
(0.07-0.11 s), R7 password change (9).

**Readings used (to check)**
- The delivery and the sale reuse the party's personal link (decided for the delivery in Step 6; the sale was
  already written that way with a `TODO(question)`), with no 7-day limit, as in the services.
- A form sent without the `submission` key (another client) is processed as before.
- The panel lists every link still to pass on and the last 50 notices.

**Not done on purpose** (reasons in `docs/code-review.md`): reference data pages (Step 10 question 2), the list
of all offers and the correction of an offer, the reception shuttle sheet, editing an account, the annual
report page, date checks, login blocking per account, backup retention.

**Open questions**
1. Reference data (categories, places, carriers, vehicles, beneficiaries, requesters, dépôt-ventes): pages for
   the members or for the administrators only? (high: today the Django shell is needed)
2. Which date orders must be refused (transport before acceptance or in the past, hand-over or deposit before
   the entry in stock, request after the redistribution, sale before the deposit)?
3. Offers: should the list show all offers (with a filter), and which fields may be corrected after the
   acceptance?
4. Accounts: which fields may an administrator edit, and may they reset a member's password?
5. The reception shuttle sheet of an offer: what must it contain?
6. Login blocking: per IP only (today), or also per account?

**Result:** `pytest -q`: 996 passed (910 + 86), 2 skipped (the concurrency tests, SQLite), 0 failure; `ruff check
.`, `ruff format --check .`: clean; `makemigrations --check --dry-run`: no changes (migration 0011 included).
