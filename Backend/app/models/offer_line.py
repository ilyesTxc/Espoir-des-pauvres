from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.item import Item


@dataclass(kw_only=True)
class OfferLine:
    """Line of an offer."""

    id: int
    category: Category
    nature: str
    quantity: int
    description: str
    properties: dict

    def create_items(self) -> list[Item]:
        """Create one item per unit."""
        raise NotImplementedError
