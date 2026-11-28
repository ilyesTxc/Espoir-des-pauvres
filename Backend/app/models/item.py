from __future__ import annotations

from django.db import models

from app import clock
from app.enums import ItemStatus


class Item(models.Model):
    """Donated item in stock."""

    reference = models.CharField(max_length=50, primary_key=True)
    category = models.ForeignKey("app.Category", on_delete=models.PROTECT)
    description = models.TextField(blank=True)
    properties = models.JSONField(default=dict, blank=True)
    entry_date = models.DateField(default=clock.today)
    status = models.CharField(
        max_length=20, choices=ItemStatus.choices, default=ItemStatus.IN_STOCK
    )
    current_location = models.ForeignKey("app.StorageLocation", on_delete=models.PROTECT)
    line = models.ForeignKey("app.OfferLine", on_delete=models.PROTECT, related_name="items")

    def __str__(self) -> str:
        return self.reference

    @classmethod
    def generate_reference(cls) -> str:
        """Generate a unique item reference."""
        raise NotImplementedError

    def move_to(self, location, member) -> None:
        """Move the item to a storage location."""
        raise NotImplementedError

    def reserve(self) -> None:
        """Mark the item as reserved."""
        raise NotImplementedError

    def release(self) -> None:
        """Release a reservation."""
        raise NotImplementedError

    def leave(self) -> None:
        """Mark the item as left."""
        raise NotImplementedError

    def take_back(self, member) -> None:
        """Take the item back from a dépôt-vente."""
        raise NotImplementedError

    def history(self):
        """Return the history events of the item."""
        raise NotImplementedError
