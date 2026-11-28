from __future__ import annotations

from django.db import models

from app.models.redistribution import Redistribution


class BiannualSale(Redistribution):
    """Item sold at the bi-annual sale."""

    estimated_amount = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    obtained_amount = models.DecimalField(max_digits=10, decimal_places=3, default=0)
    buyer_name = models.CharField(max_length=200, blank=True)
    buyer_phone = models.CharField(max_length=30, blank=True)
    buyer_email = models.EmailField(blank=True)

    def required_parties(self) -> list:
        """Return the required secondary parties."""
        raise NotImplementedError
