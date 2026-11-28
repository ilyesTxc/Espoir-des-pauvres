from __future__ import annotations

from django.db import models

from app.enums import LocationKind


class StorageLocation(models.Model):
    """Place where items are stored."""

    name = models.CharField(max_length=200)
    address = models.TextField(blank=True)
    kind = models.CharField(max_length=20, choices=LocationKind.choices)

    def __str__(self) -> str:
        return self.name

    def items_in_stock(self):
        """Return the items currently stored here. Needs Item rules (Step 6)."""
        raise NotImplementedError
