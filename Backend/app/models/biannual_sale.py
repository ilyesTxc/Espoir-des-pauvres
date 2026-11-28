from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from app.enums import PartyType
from app.models.redistribution import Redistribution


class BiannualSale(Redistribution):
    """Item sold at the bi-annual sale. The buyer confirms; confirmed: the item leaves (LEFT)."""

    estimated_amount = models.DecimalField(
        max_digits=10, decimal_places=3, default=0, validators=[MinValueValidator(0)]
    )
    # TODO(question): is the obtained amount known when the sale is recorded (activity diagram 3
    # asks for it then), or entered later? Today it is given at record time (0 by default).
    obtained_amount = models.DecimalField(
        max_digits=10, decimal_places=3, default=0, validators=[MinValueValidator(0)]
    )
    buyer_name = models.CharField(max_length=200, blank=True)
    buyer_phone = models.CharField(max_length=30, blank=True)
    buyer_email = models.EmailField(blank=True)

    def clean(self) -> None:
        """The buyer must be named: they are the party who confirms."""
        if not self.buyer_name or not self.buyer_name.strip():
            raise ValidationError({"buyer_name": "The name of the buyer is required."})

    def required_parties(self) -> list:
        """The buyer."""
        return super().required_parties()

    def _party_details(self) -> list[tuple[str, str, str]]:
        return [(PartyType.BUYER, self.buyer_name, self.buyer_email)]
