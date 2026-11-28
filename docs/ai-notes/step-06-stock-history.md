# Step 6: Item, HistoryEvent, StockService, items at delivery

**Asked:** `Item`: generate_reference (unique, in a transaction), move_to, reserve, release, leave,
take_back, history. `HistoryEvent` append only. `OfferLine.create_items` and `Offer.receive`: one
item per unit, only when the carrier confirms delivery. `StorageLocation.items_in_stock`,
`StockService`. Tests: 4 chairs -> 4 items with 4 references; no items before delivery; every state
change writes a HistoryEvent; two simultaneous reference requests never collide.
Rules from `docs/source/class_3_stock_history.mmd`, sequence 3, activity 3 and the Gherkin.

**Life of an item** (activity 3): IN_STOCK -> RESERVED -> LEFT; RESERVED -> AT_CONSIGNMENT (dépôt-vente)
-> LEFT (sold) or back IN_STOCK (taken back); a cancelled reservation goes back IN_STOCK. Anything else
raises `InvalidItemState` and writes nothing. The row is locked and its state re-read in each change.

**Rules implemented**
- `Item.generate_reference()`: "REF-0001", "REF-0002"... (format from the Gherkin "REF-0042"), from a
  locked counter row inside a transaction; a rolled-back transaction leaves no gap.
- `reserve`, `release`, `leave`, `move_to(location, member)`, `take_back(member, location=None)`:
  each writes ONE `HistoryEvent` in the same transaction. `move_to`: a garde-meuble only from IN_STOCK;
  a dépôt-vente only from RESERVED (-> AT_CONSIGNMENT). `take_back`: only AT_CONSIGNMENT -> IN_STOCK at a
  garde-meuble (the only one if there is just one, else it must be given); a sold item cannot come back.
- `Item.history()`: the item's events, oldest first.
- `HistoryEvent`: update or delete raise `HistoryIsAppendOnly` (a `ValueError`), also for queryset
  `update/delete/bulk_update`; deleting an item, member or confirmation named in the history is refused (PROTECT).
- `OfferLine.create_items(confirmation=, member=)`: one item per unit IN_STOCK at the offer's planned
  place; only for a CONFIRMED offer and only if the caller says who confirmed the delivery; description
  "nature - description"; properties copied; one history entry per confirmation of the offer (dated with
  the confirmation's own answer time) then ENTERED_STOCK; all or nothing; never twice.
- `Offer.receive(confirmation=, member=)`: CONFIRMED only; with a transport the delivery must be confirmed by
  a CONFIRMED carrier confirmation of this offer's current request; without transport by an active member.
  Offer becomes RECEIVED, in one transaction.
- `ConfirmationService.confirm_delivery(token)`: the carrier reuses the personal link after the order is
  confirmed (the 7 days of the link do not apply to the delivery). `OfferService.confirm_receipt(member, offer_id)`
  for an offer without transport.
- `StorageLocation.items_in_stock()`: items here that have not left (IN_STOCK, RESERVED, AT_CONSIGNMENT).
- `StockService` (names are ours): `get_item`, `items_at`, `stock_by_place`, `change_place`, `take_back`.

**Additions outside the reference (to check)**
- `ReferenceCounter` model (the 25th class: 22 of the reference + LoginThrottle, Notification, ReferenceCounter) and its row created by migration 0008.
- Enum `HistoryEventType` (the reference has `event_type: str`); exceptions `StockError` > `InvalidItemState`,
  `LocationRequired`, and `HistoryIsAppendOnly`.
- `HistoryEvent.member` is now optional (a delivery is confirmed by a carrier, not by a member: the
  `confirmation` says who); `HistoryEvent.confirmation` is PROTECT instead of SET_NULL (SET_NULL would edit history).
- Optional keyword arguments `member=` / `confirmation=` on `reserve`, `release`, `leave` to say who did it.
- Migration 0008 (also changes HistoryEvent options, member, confirmation, event_type).

**Bugs found by the tests**
- `take_back` looked for the destination garde-meuble before checking the item's state, so an item that was
  not at a dépôt-vente got "say which garde-meuble" instead of the real error. State is now checked first.
- The reference counter deadlocked on MySQL when many requests arrived together (an INSERT on every call
  fights for InnoDB locks). Fixed by creating the row in a migration, so a call is a single row lock.
  The simultaneous-requests test runs on MySQL; it is skipped on SQLite (one writer at a time, no row locks).

**Gherkin:** the last skipped scenario ("the carrier confirms the delivery -> 4 items with unique
references -> each confirmation recorded in the history with its date and time") now passes. All scenarios of
"Double verification of an accepted offer" and "Log in" run, none skipped.

**Answers from the team (applied)**
1. The member confirms the receipt of an offer without transport (`OfferService.confirm_receipt`): kept.
2. The carrier confirms the delivery with the same personal link as the order: kept.
3. A taken-back item goes to a garde-meuble (never to a dépôt-vente): already the rule, kept.
4. The stock by place includes reserved items and items at a dépôt-vente: kept.
5. **Each offer has a reference, for traceability.** `Offer.reference` = `O-<year>-<number>`, e.g.
   "O-2026-015" (the Gherkin example). The year is the year of the reception date; a counter per year
   (`ReferenceCounter` "offer-2026"), 3 digits and more if needed (O-2026-1000). Given when the offer is
   created, inside the same transaction (a failed creation gives the number back), never changed
   (`ValueError` if someone tries), a reference given by hand is replaced. Migration 0009 gives a reference
   to existing offers (oldest first, a number per year) and sets the counters, checked on a scratch database.
   - `Offer.label` / `Order.label`: how an order is named to people ("O-2026-015", or "#12" for a plain order);
     the refusal and "order confirmed" notices now use it instead of the database number.
   - `OfferService.get_offer(reference)`.
   - The ENTERED_STOCK entry of each item names the offer ("... (offer O-2026-015)").
   - Messages say "order O-2026-015" / "la commande O-2026-015" (they said "order #12" / "n°12").

**Open questions**
1. A reference counter row for a new year is created when its first offer is saved. If two first offers of a
   year were saved at the very same moment on MySQL they could deadlock once (the transaction fails, retry).
   Practically impossible for this charity; a yearly job could create next year's row in advance. Worth it?
2. The reference is not shown to donors or carriers yet (their link emails do not mention it). Add it?
3. An item deleted? Never possible once it has a history (always). Is "delete" ever needed (data errors)?
4. Redistributions will need a reference too? (`R-<year>-<number>` by the same rule.) Decide in Step 7.

**Result:** ruff and bandit clean, 462 tests green on MySQL, 460 + 2 skipped (the two concurrency tests) on SQLite.
