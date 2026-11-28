from __future__ import annotations

from django.db import models

from app.models.redistribution import Redistribution


class GardeMeubleDeparture(Redistribution):
    """Departure from the garde-meuble."""

    deposit_date = models.DateField()
    collector = models.ForeignKey("app.Beneficiary", on_delete=models.PROTECT)

    def required_parties(self) -> list:
        """Return the required secondary parties."""
        raise NotImplementedError
