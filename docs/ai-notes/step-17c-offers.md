# Step 17c: offers list, correction, reception shuttle sheet, dates (team decisions of 2026-11-29)

**Asked:** apply the team decisions on three points of the code review: CR-07 the Offers page lists every
offer with a filter by state (default: to process), an offer is corrected (all its fields and its lines) only
while it is IN_PROGRESS, before its acceptance, otherwise a clear refusal; CR-08 the reception shuttle sheet of
an offer (A4 PDF: offer reference, donor, carriers and transport date, lines with nature, quantity and
description, signature boxes of the donor, the carrier and the association member); CR-11 the dates: transport
date >= request date, acceptance date >= date of the offer, with a clear error on the form. Rules in the
services, none in the views; remove the matching `TODO(question)`; English pages, a "Reception shuttle sheet
(PDF)" button, once and CSRF; tests in `tests/test_step17c_offers.py`; update `docs/code-review.md`.

**Done**
- CR-07: `OfferService.offers(filter_key)` (`OFFER_FILTERS`: "to-process" (default, `TO_PROCESS`, its
  `TODO(question)` removed), "all", each status; oldest first), `OfferFilterForm` and the filter on the Offers
  page. `OfferService.check_correctable` (IN_PROGRESS only, message `NOT_CORRECTABLE`), `correct_offer`
  (donor name and phone required, email valid, date of the offer, transport needed; the offer is locked),
  `correct_line` (every field replaced, validated by the model), `remove_line` (the last line stays: "An offer
  needs at least one line", the rule of the creation). Pages `offer_edit`, `offer_line_edit`,
  `offer_line_delete` (POST); "Correct the offer" and "Correct" on each line of the offer sheet while in progress.
- CR-08: `PdfService.reception_sheet(offer)` and `pdf_layout.signatures(roles)` (a box per role with name,
  date and room to sign); view `offer_reception_pdf`, button on the offer page.
- CR-11: `Offer._check_acceptance_date` in `Offer.accept` (the default date "today" too; the offer is left
  unchanged), `DirectGift.clean` (`transport_date` before `request_date` refused). The forms show the error on
  the field (`acceptance_date` of the decision, `transport_date` of the direct gift); the transport planned for
  a refused gift is undone (same transaction). The date `TODO(question)` were removed (`transport_service.py`,
  `redistribution.py`, `consignment_deposit.py`): only these two date orders are checked.
- Test data: `tests/factories.py` now gives a test offer a date not after 2026-01-02 (`OFFERS_FROM`; a test
  frozen earlier gets its frozen day) and a test transport the date 2026-03-15, so that the existing tests,
  which accept offers and plan gifts in March 2026, respect the new rules. No assertion of an existing test was
  changed.

**Tests:** `tests/test_step17c_offers.py`, 58 tests: access (the new pages refuse an anonymous visitor, CSRF,
the services refuse a visitor), the list (default, all, each status, unknown filter, order), the correction
(offer, line, errors, last line, line of another offer 404, every status after the acceptance refused on the
pages and in the service, correction again after a refusal by the donor, double sending), the reception sheet
(button, content, without transport, transport not planned, 404), the dates (valid and invalid for offers and
direct gifts, in the services and on the forms).

**Readings used (to check)**
- "Date de transport >= date de la demande" is read for the direct gift (the only order with a request date);
  "date de l'offre" is its `reception_date`.
- Correcting the donor corrects the donor's record, so the other offers of the same person show it too.
- "Correct" the lines includes removing one, never the last one.

**Not done on purpose:** the signature boxes of the redistribution shuttle sheet (`PdfService.shuttle_sheet`,
its `TODO(question)` stays: the decision is about the reception sheet).

**Open questions**
1. Should the transport date of an offer also be checked (not before the date of the offer or of its
   acceptance)? Not in the decision, so not checked.
2. The redistribution shuttle sheet: the same signature boxes (association member, receiving person)?
3. Correcting the donor's phone gives the offer's donor a new phone; another donor may already have it (the
   donors are found by phone). Refuse, or move the offer to that donor?

**Result:** `pytest -q`: 1184 passed, 2 skipped (the concurrency tests, SQLite), 0 failure; `ruff check .`,
`ruff format --check .`: clean; `makemigrations --check --dry-run`: no changes; bandit: no issue; radon: no
function of rank C.
