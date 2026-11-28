from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.enums import OfferStatus, PartyType
from app.models.order import Order

if TYPE_CHECKING:
    from app.models.donor import Donor
    from app.models.item import Item
    from app.models.member import Member
    from app.models.offer_line import OfferLine
    from app.models.storage_location import StorageLocation
    from app.models.transport import Transport


@dataclass(kw_only=True)
class Offer(Order):
    """Offer received from a donor."""

    reception_date: dt.date
    lines: list[OfferLine]
    status: OfferStatus
    acceptance_date: dt.date | None = None
    donor: Donor
    planned_location: StorageLocation | None = None
    transport: Transport | None = None

    def add_line(self, line: OfferLine) -> None:
        """Add a line to the offer."""
        raise NotImplementedError

    # TODO(question): type of `details` not specified; Any used.
    def accept(self, member: Member, details: Any) -> None:
        """Accept the offer."""
        raise NotImplementedError

    def refuse(self, member: Member) -> None:
        """Refuse the offer."""
        raise NotImplementedError

    def is_complete(self) -> bool:
        """Tell whether the offer has all required fields."""
        raise NotImplementedError

    def required_parties(self) -> list[PartyType]:
        """Return the required secondary parties."""
        raise NotImplementedError

    def receive(self) -> list[Item]:
        """Receive the offer and create its items."""
        raise NotImplementedError
