from __future__ import annotations

from django.db import models

from app.enums import PartyType
from app.models.redistribution import Redistribution


class GardeMeubleDeparture(Redistribution):
    """Departure from the garde-meuble: the item is handed over to a collector (a beneficiary),
    who confirms. Confirmed: the item leaves (LEFT)."""

    deposit_date = models.DateField()
    collector = models.ForeignKey("app.Beneficiary", on_delete=models.PROTECT)

    def required_parties(self) -> list:
        """The collector."""
        return super().required_parties()

    def _party_details(self) -> list[tuple[str, str, str]]:
        return [(PartyType.BENEFICIARY, self.collector.name, self.collector.email)]
