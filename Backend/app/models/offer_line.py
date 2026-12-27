from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction

from app import clock


class OfferLine(models.Model):
    """Line of an offer."""

    offer = models.ForeignKey("app.Offer", on_delete=models.CASCADE, related_name="lines")
    category = models.ForeignKey("app.Category", on_delete=models.PROTECT)
    nature = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    description = models.TextField(blank=True)
    properties = models.JSONField(default=dict, blank=True)
    # Added (Step 19): counts the corrections of the line (optimistic locking).
    version = models.PositiveIntegerField(default=1, editable=False)

    def __str__(self) -> str:
        return f"{self.quantity} x {self.nature}"

    def clean(self) -> None:
        """The nature must not be blank and the properties must be a dictionary."""
        if not self.nature or not self.nature.strip():
            raise ValidationError({"nature": "The nature of the item is required."})
        if not isinstance(self.properties, dict):
            raise ValidationError({"properties": "The properties must be a dictionary."})

    def create_items(self, *, confirmation=None, member=None) -> list:
        """Create one item per unit, each IN_STOCK at the planned storage place of the offer.

        Only at delivery: the offer must be CONFIRMED and the caller must say who confirmed the
        delivery (`confirmation` of the carrier, or `member`), which goes in the history.
        Offer.receive is the normal way in. Each item gets a unique reference, a copy of the
        properties and the description "nature - description", and a history: one entry per
        confirmation of the offer (with its own date and time) then the entry into stock.
        All or nothing.
        Raises InvalidOrderState (not at delivery, or the items already exist).
        """
        from app.enums import ConfirmationStatus, HistoryEventType, ItemStatus, OfferStatus
        from app.exceptions import InvalidOrderState
        from app.models.history_event import HistoryEvent
        from app.models.item import Item

        if confirmation is None and member is None:
            raise InvalidOrderState("Items are only created when the delivery is confirmed.")
        offer = self.offer
        if offer.status != OfferStatus.CONFIRMED:
            raise InvalidOrderState("Items are only created for a confirmed offer.")
        description = f"{self.nature} - {self.description}" if self.description else self.nature
        answered = list(
            offer.current_confirmations()
            .filter(status=ConfirmationStatus.CONFIRMED)
            .order_by("answered_at", "pk")
        )
        with transaction.atomic():
            if self.items.exists():
                raise InvalidOrderState("The items of this line were already created.")
            items, events = [], []
            for _ in range(self.quantity):
                item = Item.objects.create(
                    reference=Item.generate_reference(),
                    category=self.category,
                    description=description,
                    properties=dict(self.properties),
                    entry_date=clock.today(),
                    status=ItemStatus.IN_STOCK,
                    current_location=offer.planned_location,
                    line=self,
                )
                items.append(item)
                events += [
                    HistoryEvent(
                        item=item,
                        date_time=c.answered_at,
                        event_type=HistoryEventType.CONFIRMATION,
                        description=f"Confirmed by {c.get_party_type_display()} {c.party_name}",
                        confirmation=c,
                    )
                    for c in answered
                ]
                events.append(
                    HistoryEvent(
                        item=item,
                        date_time=clock.now(),
                        event_type=HistoryEventType.ENTERED_STOCK,
                        description=(
                            f"Entered the stock at {offer.planned_location.name}"
                            f" (offer {offer.reference})"
                        ),
                        member=member,
                        confirmation=confirmation,
                    )
                )
            HistoryEvent.objects.bulk_create(events)
        return items
