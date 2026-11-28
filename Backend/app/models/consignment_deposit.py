from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.enums import PartyType
from app.models.redistribution import Redistribution

if TYPE_CHECKING:
    from app.models.consignment_shop import ConsignmentShop
    from app.models.member import Member


@dataclass(kw_only=True)
class ConsignmentDeposit(Redistribution):
    """Deposit of an item at a dépôt-vente."""

    shop: ConsignmentShop
    deposit_date: dt.date
    estimated_amount: float
    sale_date: dt.date | None = None
    paid_amount: float | None = None

    def record_sale(self, date: dt.date, amount: float) -> None:
        """Record the sale of the item."""
        raise NotImplementedError

    def take_back(self, member: Member) -> None:
        """Take the item back before the sale is confirmed."""
        raise NotImplementedError

    def required_parties(self) -> list[PartyType]:
        """Return the required secondary parties."""
        raise NotImplementedError
