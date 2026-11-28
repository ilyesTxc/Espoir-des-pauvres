from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.models.storage_location import StorageLocation

if TYPE_CHECKING:
    from app.models.consignment_deposit import ConsignmentDeposit


@dataclass(kw_only=True)
class ConsignmentShop(StorageLocation):
    """Dépôt-vente (consignment shop)."""

    phone: str
    email: str

    def pending_sales(self) -> list[ConsignmentDeposit]:
        """Return the deposits not yet sold."""
        raise NotImplementedError
