from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist
from django.db import models, transaction

from app import clock
from app.enums import ConfirmationStatus
from app.exceptions import DeliveryFailed, InvalidOrderState
from app.models.confirmation import Confirmation


class Order(models.Model):
    """Order needing double verification: the association member and every required secondary
    party must confirm it.

    A real table (multi-table inheritance): Offer and Redistribution extend it and Confirmation
    points to any order through a normal foreign key. Subclasses say who must confirm
    (`_party_details`) and how their own status moves (the `_mark_*` hooks).
    """

    created_by = models.ForeignKey("app.Member", on_delete=models.PROTECT)
    expires_at = models.DateTimeField(null=True, blank=True)
    # Added (not in the reference): number of times confirmations were requested. The answers
    # of an earlier round never count for a later one.
    confirmation_round = models.PositiveSmallIntegerField(default=0)
    # `confirmations` is the reverse side of Confirmation.order (all rounds, kept for history).

    class Meta:
        indexes = [models.Index(fields=["expires_at"], name="order_expires_at_idx")]

    def __str__(self) -> str:
        return f"Order {self.pk}"

    @property
    def label(self) -> str:
        """How the order is named to people ("#12"); an offer is named by its reference."""
        return f"#{self.pk}"

    # --- what subclasses provide ---------------------------------------------------------

    def required_parties(self) -> list:
        """Return the required secondary parties (PartyType), one per confirmation.

        Overridden by subclasses.
        """
        raise NotImplementedError

    def _party_details(self) -> list[tuple[str, str, str]]:
        """(party type, name, email) of each party that must confirm, in the same order as
        `required_parties`. Overridden by subclasses."""
        raise NotImplementedError

    def _check_can_request_confirmations(self) -> None:
        raise NotImplementedError

    def _is_awaiting(self) -> bool:
        raise NotImplementedError

    def _mark_awaiting(self) -> None:
        raise NotImplementedError

    def _mark_confirmed(self) -> None:
        raise NotImplementedError

    def _mark_party_refused(self) -> None:
        raise NotImplementedError

    def _mark_expired(self) -> None:
        raise NotImplementedError

    # --- rules shared by every order -----------------------------------------------------

    def specific(self) -> Order:
        """This order as its most specific class (an Offer, a redistribution...).

        A Confirmation only knows its order as a plain Order; the rules live in the subclasses.
        """
        if type(self) is not Order:
            return self
        for name in ("offer", "redistribution"):
            try:
                child = getattr(self, name)
            except ObjectDoesNotExist:
                continue
            return child.specific()
        return self

    def current_confirmations(self):
        """The confirmations of the latest request."""
        return self.confirmations.filter(request_round=self.confirmation_round)

    def request_confirmations(self) -> None:
        """Create and send the confirmations (one per required party), valid 7 days.

        The order then waits for the answers. A party without an email, or whose email cannot be
        sent, gets its link in the notification panel of the member who created the order.
        Raises InvalidOrderState if the order cannot be sent for confirmation now.
        """
        with transaction.atomic():
            self._check_can_request_confirmations()
            parties = self._party_details()
            if not parties:
                raise InvalidOrderState("There is no party to ask.")
            self.confirmation_round += 1
            self.expires_at = clock.now() + clock.LINK_VALIDITY
            created = [
                Confirmation.objects.create(
                    order=self,
                    party_type=party_type,
                    party_name=name,
                    contact=email,
                    request_round=self.confirmation_round,
                )
                for party_type, name, email in parties
            ]
            self._mark_awaiting()
            self.save()
        for confirmation in created:
            try:
                confirmation.send()
            except DeliveryFailed:
                confirmation.send_to_panel()

    def all_confirmed(self) -> bool:
        """Tell whether every required party confirmed (the member's own confirmation is the act
        of sending the order for confirmation)."""
        required = self.required_parties()
        current = list(self.current_confirmations())
        return (
            bool(required)
            and len(current) == len(required)
            and all(c.status == ConfirmationStatus.CONFIRMED for c in current)
        )

    def on_confirmation(self, party: Confirmation) -> None:
        """A party confirmed: when all of them did, the order becomes confirmed.

        Added (not in the reference): the diagrams ask the order to check `all_confirmed()` and
        move on; this is that step. Raises ValueError if `party` is not a confirmed confirmation of
        the current request, InvalidOrderState if the order is not waiting for answers.
        """
        with transaction.atomic():
            self._check_party(party, ConfirmationStatus.CONFIRMED)
            if not self._is_awaiting():
                raise InvalidOrderState("The order is not waiting for confirmations.")
            if self.all_confirmed():
                self._mark_confirmed()
                self.save()

    def on_refusal(self, party: Confirmation) -> None:
        """Handle a refusal by the party whose confirmation is given.

        The other pending links are cancelled (status CANCELLED) and the order goes back to
        its starting state, to be corrected and sent again. The member was already told by
        Confirmation.refuse. Raises ValueError if `party` is not a refused confirmation of the
        current request, InvalidOrderState if the order is not waiting for answers.
        """
        with transaction.atomic():
            self._check_party(party, ConfirmationStatus.REFUSED)
            if not self._is_awaiting():
                raise InvalidOrderState("The order is not waiting for confirmations.")
            self._end_pending_confirmations(ConfirmationStatus.CANCELLED)
            self._mark_party_refused()
            self.save()

    def expire(self) -> None:
        """Mark the order as expired: 7 days passed and not everybody confirmed.

        The pending links become EXPIRED; the answers already given are kept. Raises
        InvalidOrderState if the order is not waiting for answers or the 7 days are not over.
        """
        with transaction.atomic():
            if not self._is_awaiting():
                raise InvalidOrderState("The order is not waiting for confirmations.")
            if self.expires_at is None or clock.now() < self.expires_at:
                raise InvalidOrderState(f"The {clock.LINK_VALIDITY.days} days are not over yet.")
            self._end_pending_confirmations(ConfirmationStatus.EXPIRED)
            self._mark_expired()
            self.save()

    # --- helpers -------------------------------------------------------------------------

    def _end_pending_confirmations(self, status: str) -> None:
        """Close the links not answered yet: EXPIRED (time is over) or CANCELLED (refusal)."""
        self.current_confirmations().filter(status=ConfirmationStatus.PENDING).update(status=status)

    def _check_party(self, party: Confirmation, status: str) -> None:
        party.refresh_from_db(fields=["status"])
        if party.order_id != self.pk or party.request_round != self.confirmation_round:
            raise ValueError("This is not a confirmation of the current request of this order.")
        if party.status != status:
            raise ValueError(f"The confirmation is {party.status}, not {status}.")
