from __future__ import annotations

from django.db import models


class OfferLine(models.Model):
    """Line of an offer."""

    offer = models.ForeignKey("app.Offer", on_delete=models.CASCADE, related_name="lines")
    category = models.ForeignKey("app.Category", on_delete=models.PROTECT)
    nature = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True)
    properties = models.JSONField(default=dict, blank=True)

    def __str__(self) -> str:
        return f"{self.quantity} x {self.nature}"

    def create_items(self):
        """Create one item per unit."""
        raise NotImplementedError
