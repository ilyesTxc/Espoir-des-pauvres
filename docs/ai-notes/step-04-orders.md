# Step 4: Order, OfferLine, Offer

**Asked:** `Order`: request_confirmations, all_confirmed, on_refusal, expire, required_parties.
`OfferLine`, then `Offer`: add_line, accept, refuse, is_complete, required_parties.
Rules taken from `docs/source/sequence_1.mmd`, `sequence_2.mmd`, `activity_2_offer.mmd`.

**Rules implemented**
- `Offer.add_line(line)`: only while IN_PROGRESS; the line is validated (nature not blank,
  category, quantity >= 1, properties a dict) and saved; `ValidationError` / `InvalidOrderState`.
- `Offer.is_complete()` = at least one line, a planned storage place, a transport with at least one
  carrier. `missing_fields()` (added) lists what is missing: lines, planned_location, transport, carriers.
- `Offer.required_parties()` = the donor, then one entry per carrier (one per confirmation).
- `Offer.accept(member, details)`: details = dict with `acceptance_date` (default today),
  `planned_location`, `transport`. If complete: sends the offer for confirmation. All or nothing.
  Errors: `PermissionDenied` (no active member), `InvalidOrderState` (not IN_PROGRESS),
  `ValueError` (unknown key), `IncompleteOffer(missing)`.
- `Order.request_confirmations()`: one `Confirmation` per party (donor, each carrier), valid 7 days,
  `expires_at` set, status AWAITING_CONFIRMATION, links emailed. No email or email failure: the link
  goes to the panel of the member who created the order, the acceptance still succeeds.
- `Order.all_confirmed()`: every party of the current request confirmed.
- `Order.on_confirmation(party)` (added): when all confirmed, the offer becomes CONFIRMED.
- `Order.on_refusal(party)`: other pending links cancelled (status CANCELLED), offer back to
  IN_PROGRESS to be corrected and accepted again. Answers already given are kept.
- `Order.expire()`: only if waiting for answers and 7 days are over; pending links EXPIRED, offer
  EXPIRED (kept for statistics).
- `Offer.refuse(member)`: only IN_PROGRESS; status REFUSED (kept).
- `Offer.receive` (Step 6) and `OfferLine.create_items` (Step 6) untouched.

**Additions outside the reference (to check)**
- `Order.confirmation_round` and `Confirmation.request_round`: an offer sent again after a refusal
  starts round 2; the answers of round 1 never count (the donor must confirm again).
- `Order.on_confirmation`, `Offer.missing_fields`, `Confirmation.send_to_panel`.
- Exceptions `OrderError` > `InvalidOrderState`, `IncompleteOffer`.
- Migration 0006 (`request_round`, `confirmation_round`, quantity >= 1 validator).
- **Hardening of Step 3 found by a Step 4 test:** `Confirmation` now re-reads its status from the
  database before answering or sending, so a stale copy cannot answer a link that was cancelled.
- The "member's own confirmation" of the double verification is the act of accepting.

**Not done on purpose:** the services that drive this (`OfferService.create_offer/decide`,
`ConfirmationService.load/check_expired`, Step 5); history events (Step 6); `receive` (Step 6).

**Answers from the team (applied)**
1. A carrier is enough (a vehicle is not required).
2. Any active member can accept or refuse any offer (kept).
3. **No transport needed** works: `Offer.transport_needed` (default True; added, not in the
   reference). With False, only a line and a planned place are required, the donor is the only party
   to confirm, `required_parties()` is `[DONOR]`, and a transport set before is dropped on accept.
   Giving a transport together with `transport_needed=False` is a `ValueError`.
4. **CANCELLED status** added to `ConfirmationStatus`: pending links cancelled by a refusal become
   CANCELLED (not EXPIRED, which stays for time); answering one raises `LinkCancelled`.
   `expire()` still uses EXPIRED.

**Open questions**
1. Who confirms the delivery to the storage place when there is no carrier? (`Offer.receive`,
   Step 6; today the carrier's link does it.) Proposal: the donor's confirmation, or the member.
2. The acceptance date is today by default: should the member be asked for it?
3. Can lines still be changed after a refusal (back in IN_PROGRESS)? Yes now; only `add_line` exists
   (no removal or edit yet).
4. The refusal notice goes to `created_by`, not to the member who accepted. Same person in practice?

**Result:** ruff and bandit clean, 271 tests green (MySQL and SQLite).
