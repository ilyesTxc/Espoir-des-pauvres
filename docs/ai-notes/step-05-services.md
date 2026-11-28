# Step 5: OfferService and ConfirmationService

**Asked:** `create_offer`, `decide`, `request_confirmations`, `load(token)`, `check_expired`
(sequence diagrams 1 and 2). Tests: the feature "Double verification of an accepted offer" without
item creation; the daily check expires only the offers that are 7 days old.
The Gherkin text is in Notion (specification sheet). First version of the scenarios was written from
the diagrams; once the real feature was shared, the tests were rewritten to match it scenario by
scenario: `tests/test_gherkin_double_verification.py` (Feature: Double verification of an accepted
offer, US06 US07 US08 US10) and `tests/test_gherkin_login.py` (Feature: Log in, US01 US02).

**Gherkin alignment (what changed because of the real text)**
- Messages are now exactly "Invalid username or password" and "This link has expired" (no final period).
- New `OfferService.offers_to_process()` (the scenario "Nobody confirms within 7 days" says the expired
  offer no longer appears in the list of offers to process): IN_PROGRESS, AWAITING_CONFIRMATION and
  CONFIRMED; refused, expired and received offers are kept in the database but not listed.
- 1 scenario part is a visible skipped test, for Step 6: "the carrier confirms the delivery -> 4 items with
  unique references -> each confirmation recorded in the history with date and time".
- Features "Redistribute an item" (US15, US16) and "Search the stock" (US21) come with Steps 7 and 8.

**OfferService**
- `create_offer(member, donor_data, lines, *, transport_needed=True)`: finds the donor by phone
  (reuses it, filling blank address/email, never overwriting), else saves a new donor; saves the
  offer IN_PROGRESS with its 1..n lines; all or nothing. Name and phone required, email valid if given.
- `decide(member, offer_id, decision, details=None)`: decision is `OfferDecision` (ACCEPT = Oui,
  REFUSE = Non, PENDING = En cours). ACCEPT sends the offer for confirmation or raises
  `IncompleteOffer(missing)` and leaves it IN_PROGRESS.

**ConfirmationService**
- `request_confirmations(order)`: delegates to the order (works from a plain `Order` row).
- `load(token)`: returns the confirmation while it can be answered; `InvalidToken`, `LinkExpired`
  (the confirmation becomes EXPIRED), `LinkCancelled`, `AlreadyAnswered` otherwise.
- `confirm(token)` and `refuse(token, reason)` (sequence 2, not in the method list but needed by
  the feature): confirm/refuse, then `order.on_confirmation` / `order.on_refusal`; the order row is
  locked (`select_for_update`) so two simultaneous answers cannot both miss the other. When the last
  party confirms, the member gets an ORDER_CONFIRMED notice (panel + email).
- `check_expired()`: expires every offer waiting for answers whose `expires_at` has passed
  (exactly 7 days included); one failure does not stop the others; returns the orders expired.
  Idempotent.

**Additions outside the reference (to check)**
- Enum `OfferDecision`; `NotificationKind.ORDER_CONFIRMED`; `NotificationService.notify`
  (panel entry + email); `Order.specific()` (a Confirmation only knows a plain `Order`);
  `Confirmation.require_open()` made public; messages for "order confirmed". Migration 0007.
- Business rule of the diagram kept: `Offer.accept` itself calls `request_confirmations`, so
  `decide` does not call the confirmation service a second time.

**Not done on purpose:** history events (Step 6: `HistoryEvent.item` is required, and an order has
no item yet); redistributions in `check_expired` (Step 7); items on delivery (Step 6).

**Bug found by a test:** `create_offer` ignored its `transport_needed` argument (fixed).

**Open questions**
1. Gherkin names the offer "O-2026-015" (and an item "REF-0042"). Offers have no reference field
   in the class reference. Should an offer get a reference like O-<year>-<number>? Not built.
2. In "The donor refuses" no reason is mentioned, but a refusal requires one (decided earlier:
   the reason is typed by the party and sent to the member). Keep it required?
3. Who runs `check_expired` every day? A management command plus a cron/systemd timer is needed
   (not built). Build `python manage.py check_expired` now?
4. Should the member be told when an offer expires (the diagrams only notify refusals and confirmation)?
5. Is CONFIRMED (waiting for the delivery) still "to process"? Currently yes.
6. A donor found by phone keeps its old name even if the member typed another. OK?

**Result:** ruff and bandit clean, 344 tests green + 1 skipped (Step 6), MySQL and SQLite.
