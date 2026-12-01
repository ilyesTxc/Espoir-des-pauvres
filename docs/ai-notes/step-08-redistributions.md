# Step 8: redistributions

**Asked:** complete `Redistribution`, its four destinations (`GardeMeubleDeparture`, `BiannualSale`,
`ConsignmentDeposit`, `DirectGift`) and `ConsignmentShop`, with no `NotImplementedError` left; each
redistribution is an `Order` with the same double verification as an offer (7-day links, refusal,
expiry); dépôt-vente -> AT_CONSIGNMENT (still searchable), other destinations -> LEFT, every change written
in the history; `RedistributionService`. An unclear rule is not guessed: `TODO(question)`. Rules from
`class_2_redistributions.mmd`, `sequence_2.mmd`, `sequence_3.mmd`, `activity_3_redistribution.mmd` and the
module 2 use case diagram (`docs/specifications.md` does not exist).

**Rules implemented**
- `RedistributionService.start(ref)`: the item if IN_STOCK, else `InvalidItemState("This item is no longer
  in stock")` (sequence 3).
- `RedistributionService.record(member, ref, destination, data)`: `destination` is the new enum
  `RedistributionDestination`; `data` holds the fields of activity 3 (unknown key: `ValueError`). Builds the
  destination and calls `Redistribution.record()`: `full_clean` (missing or wrong data: Django's
  `ValidationError`), active member, then in one transaction: save, `item.reserve()` (history RESERVED, done by
  the member), one confirmation per party, valid 7 days, sent by email or put in the member's panel. All or
  nothing: an item reserved meanwhile gives "This item is no longer in stock" and nothing is saved.
- Parties: garde-meuble -> the collector (BENEFICIARY); bi-annual sale -> the buyer (BUYER, name required);
  dépôt-vente -> the shop (CONSIGNMENT_SHOP); direct gift -> the beneficiary, then each carrier of the optional
  transport (a transport needs a carrier, as for offers).
- Every party confirms (sequence 2): each answer writes a CONFIRMATION history entry dated with its answer
  time; the last one makes the redistribution DONE and `complete()` sends the item away: LEFT, or for a
  dépôt-vente AT_CONSIGNMENT at the shop (`move_to`, history SENT_TO_CONSIGNMENT). The member gets the "order
  confirmed" notice. The search still finds AT_CONSIGNMENT items, never LEFT ones.
- A party refuses: CANCELLED (final), the other pending links CANCELLED, the item back IN_STOCK (history
  RELEASED naming the refusal), the member told with the reason. The item can then be redistributed again.
- 7 days without every answer: `ConfirmationService.check_expired` now expires redistributions too
  (EXPIRED, links EXPIRED, item back IN_STOCK, history RELEASED); offers and redistributions in one run.
- Dépôt-vente afterwards: `ConfirmationService.confirm_sale(token, date, amount)` -> `ConsignmentDeposit.record_sale`:
  the shop's confirmed link records the sale date and the amount paid back (>= 0, at most 3 decimals) and the
  item leaves (LEFT); twice: "This item has been sold". `RedistributionService.take_back(member, ref,
  location=None)` -> `ConsignmentDeposit.take_back`: IN_STOCK at a garde-meuble (history TAKEN_BACK); a sold
  item: "This item has been sold" (sequence 3).
- `ConsignmentShop.pending_sales()`: confirmed deposits not sold whose item is still AT_CONSIGNMENT there and
  not deposited again since (a deposit is "current" only if it is the item's latest one).

**Additions outside the reference (to check)**
- `RedistributionStatus.CANCELLED` (activity 3 says "redistribution cancelled"); enum `RedistributionDestination`.
- `Item.move_to(location, member=None, *, confirmation=None)`: the dépôt-vente moves the item through its link,
  so a confirmation can replace the member (as for `reserve`, `release`, `leave`).
- `Redistribution.specific()`, `ConsignmentDeposit.is_current()`, `ConfirmationService.confirm_sale`.
- Validators: amounts of a bi-annual sale and of a deposit are >= 0. Migration 0010 (those validators and
  the CANCELLED choice; no new column).
- `check_expired` also catches stock errors, so one bad order never stops the others.
- Tests changed because the stubs are gone: `test_structure.py` (enums, `required_parties`) and
  `test_step01_reference_data.py` (`pending_sales`).

**Not done on purpose:** the shuttle sheet PDF of sequence 3 (`PdfService`, a later step); redistributions in
the statistics; the web pages; the Gherkin feature "Redistribute an item" (US15, US16), whose text is in Notion
and was not shared.

**Open questions (`TODO(question)` in the code)**
1. A refusal cancels the redistribution for good (activity 3), while a refused offer goes back "in progress".
   Is that the rule? (`redistribution.py`, `record`)
2. Redistribution reference: "#12" today; "R-<year>-<number>" like the offers? (`redistribution.py`)
3. Direct gift: must the requester confirm too? There is no REQUESTER party type. (`direct_gift.py`)
4. Bi-annual sale: is the obtained amount known when the sale is recorded, or entered later? (`biannual_sale.py`)
5. Sale at a dépôt-vente: may a member also record it (told by phone), or only the shop through its link?
   (`consignment_deposit.py`)
6. Sale date: check it (not before the deposit, not in the future)? (`consignment_deposit.py`)
7. Take-back: the use case diagram links the dépôt-vente to it. Must the shop confirm it? (`consignment_deposit.py`)
8. The shop confirms the sale with the same link as the deposit, after the 7 days (as decided for the
   carrier's delivery). Same rule for the sale? (`confirmation_service.py`)
9. Method names of `RedistributionService` are ours (start, record, take_back, from sequence 3).
   (`redistribution_service.py`)
10. Shuttle sheet (A4 PDF) printed when recording: with the PDF step? (`redistribution_service.py`)

**Result:** ruff, ruff format, bandit and `makemigrations --check` clean; 635 tests green + 2 skipped (the
two concurrency tests, SQLite); 80 tests in `tests/test_step08_redistributions.py`; the redistribution models
and `RedistributionService` 100 percent covered.
