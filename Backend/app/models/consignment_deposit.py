from __future__ import annotations

import datetime as dt

from django.db import models

from app.models.redistribution import Redistribution


class ConsignmentDeposit(Redistribution):
    """Deposit of an item at a dépôt-vente."""

    shop = models.ForeignKey("app.ConsignmentShop", on_delete=models.PROTECT)
    deposit_date = models.DateField()
    estimated_amount = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    sale_date = models.DateField(null=True, blank=True)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)

    def record_sale(self, date: dt.date, amount) -> None:
        """Record the sale of the item."""
        raise NotImplementedError

    def take_back(self, member) -> None:
        """Take the item back before the sale is confirmed."""
        raise NotImplementedError

    def required_parties(self) -> list:
        """Return the required secondary parties."""
        raise NotImplementedError
