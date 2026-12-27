from __future__ import annotations

from django.db import models

from app.enums import ItemStatus, LocationKind


class StorageLocation(models.Model):
    """Place where items are stored."""

    name = models.CharField(max_length=200)
    address = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=LocationKind.choices)

    def __str__(self) -> str:
        return self.name

    def items_in_stock(self):
        """Return the items currently stored here: those that have not left (IN_STOCK, RESERVED,
        and AT_CONSIGNMENT for a dépôt-vente), by category then reference."""
        from app.models.item import BY_REFERENCE, Item

        return (
            Item.objects.filter(current_location=self)
            .exclude(status=ItemStatus.LEFT)
            .select_related("category", "current_location")
            .order_by("category__name", *BY_REFERENCE)
        )
