from __future__ import annotations

from django.db import models

from app import clock
from app.enums import RedistributionStatus
from app.models.order import Order


class Redistribution(Order):
    """Redistribution of an item (base of the four destinations)."""

    date = models.DateField(default=clock.today)
    item = models.ForeignKey("app.Item", on_delete=models.PROTECT)
    status = models.CharField(
        max_length=25,
        choices=RedistributionStatus.choices,
        default=RedistributionStatus.AWAITING_CONFIRMATION,
    )

    def record(self) -> None:
        """Record the redistribution."""
        raise NotImplementedError

    def complete(self) -> None:
        """Complete the redistribution."""
        raise NotImplementedError

    def required_parties(self) -> list:
        """Return the required secondary parties. Overridden by each destination."""
        raise NotImplementedError
