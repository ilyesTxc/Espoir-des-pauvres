from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from app.models.offer import Offer


@dataclass(kw_only=True)
class Donor:
    """Donor of an offer."""

    id: int
    name: str
    phone: str
    address: str

    def offers(self) -> list[Offer]:
        """Return the offers proposed by this donor."""
        raise NotImplementedError
