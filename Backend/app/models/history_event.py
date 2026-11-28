from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from app.models.confirmation import Confirmation
    from app.models.item import Item
    from app.models.member import Member


@dataclass(kw_only=True)
class HistoryEvent:
    """Append-only history entry of an item."""

    id: int
    item: Item
    date_time: dt.datetime
    event_type: str
    description: str
    member: Member
    confirmation: Confirmation | None = None
