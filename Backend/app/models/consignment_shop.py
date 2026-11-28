from __future__ import annotations

from django.db import models

from app.enums import LocationKind
from app.models.storage_location import StorageLocation


class ConsignmentShop(StorageLocation):
    """Dépôt-vente (consignment shop)."""

    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)

    def save(self, *args, **kwargs):
        # A consignment shop is always a dépôt-vente location.
        if not self.kind:
            self.kind = LocationKind.DEPOT_VENTE
        super().save(*args, **kwargs)

    def pending_sales(self):
        """Return the deposits not yet sold. Needs ConsignmentDeposit (Step 7)."""
        raise NotImplementedError
