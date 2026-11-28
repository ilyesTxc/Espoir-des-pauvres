from __future__ import annotations

import logging

from django.db import transaction

from app import clock
from app.enums import (
    ConfirmationStatus,
    NotificationKind,
    OfferStatus,
    PartyType,
    RedistributionStatus,
)
from app.exceptions import InvalidToken, OrderError, StockError
from app.messages import order_confirmed_message
from app.models import Confirmation, ConsignmentDeposit, Offer, Order, Redistribution
from app.services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class ConfirmationService:
    """Business service: create confirmations, handle links, daily expiry check of the offers
    and the redistributions (sequence diagram 2)."""

    def request_confirmations(self, order: Order) -> None:
        """Ask every required party of the order to confirm (see Order.request_confirmations)."""
        order.specific().request_confirmations()

    def load(self, token: str) -> Confirmation:
        """Open a personal link: return the confirmation while it can still be answered.

        Raises InvalidToken (unknown or empty token), LinkExpired (more than 7 days old; the
        confirmation then becomes EXPIRED), LinkCancelled or AlreadyAnswered. Use
        `confirmation.order.specific()` to show the order summary.
        """
        if not isinstance(token, str) or not token:
            raise InvalidToken("Invalid link.")
        confirmation = Confirmation.objects.select_related("order").filter(token=token).first()
        if confirmation is None:
            raise InvalidToken("Invalid link.")
        confirmation.require_open()
        return confirmation

    def confirm(self, token: str) -> Order:
        """The party confirms. When every party has confirmed, the order is confirmed and the
        association member is notified. Returns the order."""
        confirmation = self.load(token)
        with transaction.atomic():
            order = self._lock_order(confirmation)
            confirmation.confirm(token)
            order.on_confirmation(confirmation)
            if order.all_confirmed():
                title, message = order_confirmed_message(order=order.label)
                NotificationService().notify(
                    order.created_by, NotificationKind.ORDER_CONFIRMED, title, message
                )
        return order

    def refuse(self, token: str, reason: str) -> Order:
        """The party refuses with a reason. The order goes back to its starting state, the other
        pending links are cancelled and the member is told (by Confirmation.refuse).
        Returns the order."""
        confirmation = self.load(token)
        with transaction.atomic():
            order = self._lock_order(confirmation)
            confirmation.refuse(token, reason)
            order.on_refusal(confirmation)
        return order

    def confirm_delivery(self, token: str) -> list:
        """The carrier confirms the delivery to the storage place: the items are created.

        The carrier uses the same personal link as for the order, after the order is confirmed.
        The 7 days of the link do not apply (the delivery can be later). Returns the new items.
        Raises InvalidToken (unknown token, or a token that is not a confirmed carrier of an offer
        of the current request) and InvalidOrderState (the offer is not CONFIRMED: not confirmed
        yet, or already received).
        """
        if not isinstance(token, str) or not token:
            raise InvalidToken("Invalid link.")
        confirmation = Confirmation.objects.select_related("order").filter(token=token).first()
        if confirmation is None:
            raise InvalidToken("Invalid link.")
        order = confirmation.order.specific()
        if (
            not isinstance(order, Offer)
            or confirmation.party_type != PartyType.CARRIER
            or confirmation.status != ConfirmationStatus.CONFIRMED
            or confirmation.request_round != order.confirmation_round
        ):
            raise InvalidToken("Invalid link.")
        return order.receive(confirmation=confirmation)

    def confirm_sale(self, token: str, date, amount) -> None:
        """The dépôt-vente confirms the sale of a deposited item and the amount paid back: the
        item leaves (LEFT). See ConsignmentDeposit.record_sale.

        The dépôt-vente uses the same personal link as for the deposit, after the deposit is
        confirmed; the 7 days of the link do not apply (the sale can be months later).
        TODO(question): same link, as decided for the carrier's delivery (Step 6)? Not decided for
        the sale.
        Raises InvalidToken (unknown token, or not the confirmed dépôt-vente of a deposit of the
        current request), InvalidItemState (already sold, or the item is no longer there) and
        Django's ValidationError (date or amount).
        """
        if not isinstance(token, str) or not token:
            raise InvalidToken("Invalid link.")
        confirmation = Confirmation.objects.select_related("order").filter(token=token).first()
        if confirmation is None:
            raise InvalidToken("Invalid link.")
        order = confirmation.order.specific()
        if (
            not isinstance(order, ConsignmentDeposit)
            or confirmation.party_type != PartyType.CONSIGNMENT_SHOP
            or confirmation.status != ConfirmationStatus.CONFIRMED
            or confirmation.request_round != order.confirmation_round
        ):
            raise InvalidToken("Invalid link.")
        order.record_sale(date, amount, confirmation=confirmation)

    def check_expired(self) -> list[Order]:
        """Daily job: expire the orders still waiting for answers 7 days after they were sent.

        The pending links become EXPIRED, the answers already given are kept, the order is
        hidden from the lists to process but kept for the statistics. Returns the orders expired.
        One order failing does not stop the others.
        """
        expired = []
        for order in self._waiting_orders():
            try:
                with transaction.atomic():
                    order.expire()
            except (OrderError, StockError):
                logger.exception("Order %s could not be expired.", order.pk)
                continue
            expired.append(order)
        return expired

    @staticmethod
    def _waiting_orders() -> list[Order]:
        """Offers and redistributions still waiting for answers whose 7 days are over."""
        now = clock.now()
        offers = Offer.objects.filter(status=OfferStatus.AWAITING_CONFIRMATION, expires_at__lte=now)
        redistributions = Redistribution.objects.filter(
            status=RedistributionStatus.AWAITING_CONFIRMATION,
            confirmation_round__gt=0,
            expires_at__lte=now,
        )
        orders = [*offers, *(r.specific() for r in redistributions)]
        return sorted(orders, key=lambda order: (order.expires_at, order.pk))

    @staticmethod
    def _lock_order(confirmation: Confirmation) -> Order:
        """The order of the confirmation, locked so that two answers at once cannot both miss
        the other one (no effect on SQLite)."""
        return Order.objects.select_for_update().get(pk=confirmation.order_id).specific()
