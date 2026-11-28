from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from app.enums import PartyType
from app.models.redistribution import Redistribution


@dataclass(kw_only=True)
class BiannualSale(Redistribution):
    """Item sold at the bi-annual sale."""

    estimated_amount: float
    obtained_amount: float
    buyer_name: str
    buyer_phone: str

    def required_parties(self) -> list[PartyType]:
        """Return the required secondary parties."""
        raise NotImplementedError
