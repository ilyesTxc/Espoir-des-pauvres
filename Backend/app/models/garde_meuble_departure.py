from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.enums import PartyType
from app.models.redistribution import Redistribution

if TYPE_CHECKING:
    from app.models.beneficiary import Beneficiary


@dataclass(kw_only=True)
class GardeMeubleDeparture(Redistribution):
    """Departure from the garde-meuble."""

    deposit_date: dt.date
    collector: Beneficiary

    def required_parties(self) -> list[PartyType]:
        """Return the required secondary parties."""
        raise NotImplementedError
