from __future__ import annotations

from typing import Any

from django.db import models

from app import clock
from app.enums import OfferStatus
from app.models.order import Order


class Offer(Order):
    """Offer received from a donor."""

    reception_date = models.DateField(default=clock.today)
    # `lines` is the reverse side of OfferLine.offer.
    status = models.CharField(
        max_length=25, choices=OfferStatus.choices, default=OfferStatus.IN_PROGRESS
    )
    acceptance_date = models.DateField(null=True, blank=True)
    donor = models.ForeignKey("app.Donor", on_delete=models.PROTECT)
    planned_location = models.ForeignKey(
        "app.StorageLocation", null=True, blank=True, on_delete=models.SET_NULL
    )
    transport = models.ForeignKey("app.Transport", null=True, blank=True, on_delete=models.SET_NULL)

    def add_line(self, line) -> None:
        """Add a line to the offer."""
        raise NotImplementedError

    # TODO(question): type of `details` not specified; Any used.
    def accept(self, member, details: Any) -> None:
        """Accept the offer."""
        raise NotImplementedError

    def refuse(self, member) -> None:
        """Refuse the offer."""
        raise NotImplementedError

    def is_complete(self) -> bool:
        """Tell whether the offer has all required fields."""
        raise NotImplementedError

    def required_parties(self) -> list:
        """Return the required secondary parties."""
        raise NotImplementedError

    def receive(self):
        """Receive the offer and create its items."""
        raise NotImplementedError
