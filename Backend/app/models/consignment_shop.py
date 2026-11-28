from __future__ import annotations

from django.db import models
from django.db.models import Exists, OuterRef

from app.enums import ItemStatus, LocationKind, RedistributionStatus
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
        """The deposits here whose item is still waiting to be sold: confirmed (DONE), not sold,
        the item still AT_CONSIGNMENT here and not deposited again since. Oldest deposit first.

        An item taken back or sold is no longer pending."""
        from app.models.consignment_deposit import ConsignmentDeposit

        later = ConsignmentDeposit.objects.filter(
            item=OuterRef("item"), status=RedistributionStatus.DONE, pk__gt=OuterRef("pk")
        )
        return (
            ConsignmentDeposit.objects.filter(
                shop=self,
                status=RedistributionStatus.DONE,
                sale_date__isnull=True,
                item__status=ItemStatus.AT_CONSIGNMENT,
                item__current_location_id=self.pk,
            )
            .filter(~Exists(later))
            .order_by("deposit_date", "pk")
        )
