from __future__ import annotations

import datetime as dt
from abc import abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.enums import RedistributionStatus
from app.models.order import Order

if TYPE_CHECKING:
    from app.models.item import Item


@dataclass(kw_only=True)
class Redistribution(Order):
    """Abstract redistribution of an item."""

    date: dt.date
    item: Item
    status: RedistributionStatus

    def record(self) -> None:
        """Record the redistribution."""
        raise NotImplementedError

    def complete(self) -> None:
        """Complete the redistribution."""
        raise NotImplementedError
