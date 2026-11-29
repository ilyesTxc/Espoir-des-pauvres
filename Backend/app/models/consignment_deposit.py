from __future__ import annotations

import datetime as dt
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction

from app.enums import ConfirmationStatus, ItemStatus, PartyType, RedistributionStatus
from app.exceptions import InvalidItemState, InvalidOrderState
from app.models.redistribution import Redistribution

SOLD = "This item has been sold"  # message of sequence diagram 3


class ConsignmentDeposit(Redistribution):
    """Deposit of an item at a dépôt-vente, which confirms.

    Confirmed: the item is AT_CONSIGNMENT at the dépôt-vente (counted as a departure but still
    searchable). Then either the dépôt-vente confirms the sale (`record_sale`: the item leaves,
    LEFT) or a member takes the item back first (`take_back`: IN_STOCK at a garde-meuble).
    """

    shop = models.ForeignKey("app.ConsignmentShop", on_delete=models.PROTECT)
    deposit_date = models.DateField()
    estimated_amount = models.DecimalField(
        max_digits=10, decimal_places=3, default=0, validators=[MinValueValidator(0)]
    )
    sale_date = models.DateField(null=True, blank=True)
    paid_amount = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    def required_parties(self) -> list:
        """The dépôt-vente."""
        return super().required_parties()

    def is_current(self) -> bool:
        """Tell whether the item is at the dépôt-vente because of this deposit: the deposit is
        DONE, it is the item's latest one, and the item is AT_CONSIGNMENT at this shop."""
        if self.status != RedistributionStatus.DONE:
            return False
        self.item.refresh_from_db(fields=["status", "current_location"])
        if self.item.status != ItemStatus.AT_CONSIGNMENT or self.item.current_location_id != (
            self.shop_id
        ):
            return False
        latest = (
            ConsignmentDeposit.objects.filter(
                item_id=self.item_id, status=RedistributionStatus.DONE
            )
            .order_by("-pk")
            .values_list("pk", flat=True)
            .first()
        )
        return latest == self.pk

    def record_sale(self, date: dt.date, amount, *, confirmation=None) -> None:
        """The dépôt-vente confirms the sale and the amount paid back: the item leaves (LEFT).

        `confirmation` is the dépôt-vente's own confirmation of this deposit (its personal link,
        see ConfirmationService.confirm_sale). Raises InvalidItemState ("This item has been sold",
        or the item is no longer there), InvalidOrderState (no confirmation of this dépôt-vente)
        and Django's ValidationError (date or amount wrong).

        TODO(question): may a member also record the sale (e.g. told by phone)? Today only the
        dépôt-vente, through its link (use case "Confirm the sale and the amount paid back (link)").
        The sale date is not compared with the other dates (team decision of 2026-11-29, CR-11:
        only the transport and acceptance dates are checked).
        """
        self._check_shop_confirmation(confirmation)
        if not isinstance(date, dt.date) or isinstance(date, dt.datetime):
            raise ValidationError({"sale_date": "The date of the sale is required."})
        paid = _amount(amount)
        with transaction.atomic():
            locked = ConsignmentDeposit.objects.select_for_update().get(pk=self.pk)
            if locked.sale_date is not None:
                raise InvalidItemState(SOLD)
            if not locked.is_current():
                raise InvalidItemState("The item is no longer at this dépôt-vente.")
            self.sale_date, self.paid_amount = date, paid
            self.save(update_fields=["sale_date", "paid_amount"])
            self.item.leave(confirmation=confirmation)

    def take_back(self, member, location=None) -> None:
        """Take the item back from the dépôt-vente before it is sold: IN_STOCK at a garde-meuble
        (`location`, by default the only one; see Item.take_back).

        Raises InvalidItemState ("This item has been sold", or the item is no longer there),
        PermissionDenied (no active member) and LocationRequired.

        TODO(question): the use case diagram links the dépôt-vente to "Take back an item". Must it
        confirm the take-back (a link)? Sequence diagram 3 shows none, so today the member alone
        does it.
        """
        with transaction.atomic():
            locked = ConsignmentDeposit.objects.select_for_update().get(pk=self.pk)
            if locked.sale_date is not None:
                raise InvalidItemState(SOLD)
            if not locked.is_current():
                raise InvalidItemState("The item is no longer at this dépôt-vente.")
            self.item.take_back(member, location)

    # --- helpers -------------------------------------------------------------------------

    def _party_details(self) -> list[tuple[str, str, str]]:
        return [(PartyType.CONSIGNMENT_SHOP, self.shop.name, self.shop.email)]

    def _send_item_away(self, confirmation) -> None:
        self.item.move_to(self.shop, confirmation=confirmation)

    def _check_shop_confirmation(self, confirmation) -> None:
        if confirmation is None:
            raise InvalidOrderState("The dépôt-vente confirms the sale through its link.")
        confirmation.refresh_from_db(fields=["status"])
        if (
            confirmation.order_id != self.pk
            or confirmation.request_round != self.confirmation_round
            or confirmation.party_type != PartyType.CONSIGNMENT_SHOP
            or confirmation.status != ConfirmationStatus.CONFIRMED
        ):
            raise InvalidOrderState(
                "This is not the confirmation of the dépôt-vente of the deposit."
            )


def _amount(value) -> Decimal:
    """The amount paid back: a number of at least 0, at most 3 decimals (millimes)."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationError({"paid_amount": "The amount must be a number."}) from None
    if isinstance(value, bool) or not amount.is_finite() or amount < 0:
        raise ValidationError({"paid_amount": "The amount must be a number of at least 0."})
    if amount != amount.quantize(Decimal("0.001")):
        raise ValidationError({"paid_amount": "The amount has at most 3 decimals."})
    return amount
