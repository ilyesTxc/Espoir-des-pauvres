from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist
from django.db import models, transaction

from app import clock
from app.enums import HistoryEventType, ItemStatus, RedistributionStatus
from app.exceptions import InvalidItemState, InvalidOrderState
from app.models.history_event import HistoryEvent
from app.models.order import Order
from app.permissions import require_active_member

NOT_IN_STOCK = "This item is no longer in stock"  # message of sequence diagram 3
# The four destinations (multi-table inheritance: one child row per redistribution).
DESTINATIONS = ("gardemeubledeparture", "biannualsale", "consignmentdeposit", "directgift")


class Redistribution(Order):
    """Redistribution of an item (base of the four destinations).

    Life (activity diagram 3, sequence diagrams 2 and 3): `record` reserves the item and sends a
    personal link, valid 7 days, to every required party; the status is AWAITING_CONFIRMATION.
    - every party confirms: DONE, and the item leaves (`complete`): LEFT, or AT_CONSIGNMENT for a
      dépôt-vente (still searchable);
    - a party refuses: CANCELLED (final), the item is back IN_STOCK;
    - 7 days without every answer: EXPIRED (daily check), the item is back IN_STOCK.
    Every change of the item, and every answer of a party, is written in the item's history.
    Refused and expired redistributions stay in the database for the statistics.

    TODO(question): offers get a reference ("O-2026-015"); a redistribution is named "#12" (its
    number) for now. Give it "R-<year>-<number>" (question 4 of Step 6)?
    """

    date = models.DateField(default=clock.today)
    item = models.ForeignKey("app.Item", on_delete=models.PROTECT)
    status = models.CharField(
        max_length=25,
        choices=RedistributionStatus.choices,
        default=RedistributionStatus.AWAITING_CONFIRMATION,
    )

    class Meta:
        indexes = [models.Index(fields=["status"], name="redistribution_status_idx")]

    def __str__(self) -> str:
        return f"{type(self).__name__} {self.label} ({self.status})"

    def specific(self) -> Order:
        """This redistribution as its destination class (GardeMeubleDeparture, ...)."""
        if type(self) is not Redistribution:
            return self
        for name in DESTINATIONS:
            try:
                return getattr(self, name)
            except ObjectDoesNotExist:
                continue
        return self

    def record(self) -> None:
        """Record the redistribution: the item is reserved and every required party gets its
        personal link (valid 7 days). Saves the redistribution. All or nothing.

        TODO(question): a refusal cancels the redistribution for good (activity diagram 3), while a
        refused offer goes back "in progress" to be corrected. Is that the rule? Today a new
        redistribution has to be recorded.

        Raises Django's ValidationError (missing or wrong data), PermissionDenied (`created_by` is
        not an active member), InvalidItemState ("This item is no longer in stock") and
        InvalidOrderState (already recorded).

        Dates (team decision of 2026-11-29, CR-11): the transport of a direct gift is not before
        its request date (DirectGift.clean); the other dates are not compared.
        """
        self.full_clean()
        require_active_member(self.created_by)
        if self.confirmation_round or self.status != RedistributionStatus.AWAITING_CONFIRMATION:
            raise InvalidOrderState("This redistribution was already recorded.")
        before = (self.confirmation_round, self.expires_at, self.status)
        try:
            with transaction.atomic():
                self.save()
                try:
                    self.item.reserve(member=self.created_by)
                except InvalidItemState:
                    raise InvalidItemState(NOT_IN_STOCK) from None
                self.request_confirmations()
        except Exception:
            self.confirmation_round, self.expires_at, self.status = before
            raise

    def complete(self, *, confirmation=None) -> None:
        """Complete a confirmed (DONE) redistribution: the item leaves the association (LEFT).

        A deposit at a dépôt-vente sends it there instead (AT_CONSIGNMENT). `confirmation` is the
        answer that completed it (written in the history). Called once, when the last party
        confirms. Raises InvalidOrderState (not DONE) and InvalidItemState (already completed).
        """
        if self.status != RedistributionStatus.DONE:
            raise InvalidOrderState("Only a confirmed redistribution can be completed.")
        self._send_item_away(confirmation)

    def required_parties(self) -> list:
        """The parties (PartyType) who must confirm, one per confirmation. Set by each destination;
        a redistribution without a destination has none."""
        return [party_type for party_type, _, _ in self._party_details()]

    # --- Order rules, with the item ------------------------------------------------------

    def on_confirmation(self, party) -> None:
        """A party confirmed: written in the item's history; when every party has, the
        redistribution is DONE and completed."""
        with transaction.atomic():
            super().on_confirmation(party)
            HistoryEvent.objects.create(
                item=self.item,
                date_time=party.answered_at or clock.now(),
                event_type=HistoryEventType.CONFIRMATION,
                description=f"Confirmed by {party.get_party_type_display()} {party.party_name}",
                confirmation=party,
            )
            if self.status == RedistributionStatus.DONE:
                self.complete(confirmation=party)

    def on_refusal(self, party) -> None:
        """A party refused: the redistribution is CANCELLED, the other links too, and the item is
        back IN_STOCK (the history names the refusal)."""
        with transaction.atomic():
            super().on_refusal(party)
            self.item.release(confirmation=party)

    def expire(self) -> None:
        """7 days and not every party confirmed: EXPIRED, and the item is back IN_STOCK."""
        with transaction.atomic():
            super().expire()
            self.item.release()

    # --- what each destination provides --------------------------------------------------

    def _party_details(self) -> list[tuple[str, str, str]]:
        specific = self.specific()
        return [] if specific is self else specific._party_details()

    def _send_item_away(self, confirmation) -> None:
        self.item.leave(confirmation=confirmation)

    # --- Order hooks ---------------------------------------------------------------------

    def _check_can_request_confirmations(self) -> None:
        if self.confirmation_round or self.status != RedistributionStatus.AWAITING_CONFIRMATION:
            raise InvalidOrderState("Confirmations were already requested for this redistribution.")
        self.item.refresh_from_db(fields=["status"])
        if self.item.status != ItemStatus.RESERVED:
            raise InvalidOrderState("The item must be reserved first (see record).")

    def _is_awaiting(self) -> bool:
        return self.status == RedistributionStatus.AWAITING_CONFIRMATION and bool(
            self.confirmation_round
        )

    def _mark_awaiting(self) -> None:
        self.status = RedistributionStatus.AWAITING_CONFIRMATION

    def _mark_confirmed(self) -> None:
        self.status = RedistributionStatus.DONE

    def _mark_party_refused(self) -> None:
        self.status = RedistributionStatus.CANCELLED

    def _mark_expired(self) -> None:
        self.status = RedistributionStatus.EXPIRED
