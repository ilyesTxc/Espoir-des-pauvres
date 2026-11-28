from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.enums import PartyType
from app.models.redistribution import Redistribution

if TYPE_CHECKING:
    from app.models.beneficiary import Beneficiary
    from app.models.requester import Requester
    from app.models.transport import Transport


@dataclass(kw_only=True)
class DirectGift(Redistribution):
    """Direct gift to a beneficiary."""

    requester: Requester
    beneficiary: Beneficiary
    request_date: dt.date
    transport: Transport | None = None

    def required_parties(self) -> list[PartyType]:
        """Return the required secondary parties."""
        raise NotImplementedError
