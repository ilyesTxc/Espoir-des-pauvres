# Step 16: refactoring

**Asked:** step 3 of the work plan of the README, without changing the behaviour: install radon, run
`radon cc app -s -n C` and `radon mi app -s`, list the code smells with file:line (too long or complex methods,
duplicated code, classes that do too much, magic numbers, bad names, business logic in views, unused imports),
fix them one by one with `pytest -q` after each fix, no existing test changed; `docs/refactoring.md` (before |
problem | after | why, code extracts, radon before and after); exactly 910 passed and 2 skipped.

**Measured first (nothing changed):** radon 6.0.1 installed in `Backend/.venv`. Four functions of rank C:
`OfferService._find_or_create_donor` C (16), `SearchService._property_conditions` C (12), views `search` C (12)
and `offer_new` C (12). Every file rank A in maintainability, the lowest `pdf_service.py` (39.73). `ruff check`
(F401) found no unused import.

**Fixed (one by one, 910 passed and 2 skipped after each)**
- S1 `_property_conditions`: the check of one condition is `_checked_condition`.
- S2 `_find_or_create_donor`: split into find or create, `_check_donor` and `_complete_donor`.
- S3 view `search`: `SearchForm.criteria(properties)` and `_property_rows(query)`.
- S4 view `offer_new`: `DonorForm.donor_data()` and `LineFormSet.filled_lines()` (`BaseLineFormSet`).
- S5 the active member rule (3 copies in the models, 4 inline in the services): `app/permissions.py`
  `require_active_member`.
- S6 the "object or 404" lookups of the views (6 copies): `app/views/lookups.py`.
- S7 "7 days" written in 7 texts: `clock.LINK_VALIDITY.days` in the code, `{{ link_days }}` in the templates
  (context processor `app.context_processors.link_validity`, added to `TEMPLATES`); `NEW_OFFER_LINE_ROWS`,
  `PROPERTY_ROWS` for the empty rows of the forms.
- S8 rules of the offer sheet in the view: `OfferService.can_decide`, `OfferService.can_confirm_receipt`.
- S9 names: `links` -> `service` (confirmation view), `t` -> `texts` (emails), `o` -> `offers`, `r` ->
  `redistribution`.
- S10 `pdf_service.py`: the A4 layout moved to `app/services/pdf_layout.py` (`STYLES`, `Document`, `text`,
  `cell`, `facts`, `table`).
- S11 `StatisticsService`: the tables moved to `app/services/statistics_tables.py` (`PARTS`,
  `StatisticsTables`); `sections` delegates, `PARTS` is still importable from `statistics_service`.

**After:** no function of rank C or worse (was 4); average complexity A (2.48 -> 2.38); maintainability of
`pdf_service.py` 39.73 -> 53.91, `statistics_service.py` 51.61 -> 59.17, `views/offers.py` 48.35 -> 52.26;
`forms.py` 52.84 -> 49.79 (it now holds the form reading taken from the views). Details in
`docs/refactoring.md`.

**Readings used (to check)**
- "Behaviour does not change" includes the texts: every message and page shows the same words ("7 days"), the
  same errors in the same order, the same PDF content.
- `views/access.py` keeps its own active member test: it redirects to the login page, it does not raise.
- The robustness of `require_active_member` is the one of the models (`getattr(member, "is_active", False)`);
  the services used `member.is_active`. Same result for any member or None.

**Not done on purpose:** the PDF column widths (layout values next to their tables); `_details` (offers) and
`_record` (redistributions), which plan the transport from the form in the view's transaction (moving them
changes the services' API); the B-rank functions that follow a diagram step by step. No test changed.

**Open questions**
1. Move `_details` / `_record` (transport planned from the form) into OfferService / RedistributionService, with
   a new argument for the transport data?
2. radon is installed in the venv only, not in `requirements.txt`: add it (or a `requirements-dev.txt`) and a
   CI check "no function of rank C"?

**Result:** `pytest -q`: 910 passed, 2 skipped (same as before); `ruff check .` and `ruff format --check .`:
clean; `makemigrations --check --dry-run`: no changes.
