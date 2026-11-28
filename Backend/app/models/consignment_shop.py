from __future__ import annotations

from django.db import models

from app.models.storage_location import StorageLocation


class ConsignmentShop(StorageLocation):
    """Dépôt-vente (consignment shop)."""

    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)

    def pending_sales(self):
        """Return the deposits not yet sold."""
        raise NotImplementedError
