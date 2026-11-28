from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.enums import LocationKind

if TYPE_CHECKING:
    from app.models.item import Item


@dataclass(kw_only=True)
class StorageLocation:
    """Place where items are stored."""

    id: int
    name: str
    address: str
    kind: LocationKind

    def items_in_stock(self) -> list[Item]:
        """Return the items currently stored here."""
        raise NotImplementedError
