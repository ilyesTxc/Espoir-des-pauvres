from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.enums import ItemStatus

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.history_event import HistoryEvent
    from app.models.member import Member
    from app.models.offer_line import OfferLine
    from app.models.storage_location import StorageLocation


@dataclass(kw_only=True)
class Item:
    """Donated item in stock."""

    reference: str
    category: Category
    description: str
    properties: dict
    entry_date: dt.date
    status: ItemStatus
    current_location: StorageLocation
    line: OfferLine

    @classmethod
    def generate_reference(cls) -> str:
        """Generate a unique item reference."""
        raise NotImplementedError

    def move_to(self, location: StorageLocation, member: Member) -> None:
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

    def take_back(self, member: Member) -> None:
        """Take the item back from a dépôt-vente."""
        raise NotImplementedError

    def history(self) -> list[HistoryEvent]:
        """Return the history events of the item."""
        raise NotImplementedError
