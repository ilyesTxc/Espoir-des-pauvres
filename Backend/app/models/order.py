from __future__ import annotations

import datetime as dt
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.enums import PartyType

if TYPE_CHECKING:
    from app.models.confirmation import Confirmation
    from app.models.member import Member


@dataclass(kw_only=True)
class Order(ABC):
    """Abstract order needing double verification."""

    id: int
    created_by: Member
    confirmations: list[Confirmation]
    expires_at: dt.datetime | None = None

    def request_confirmations(self) -> None:
        """Create and send the confirmations."""
        raise NotImplementedError

    def all_confirmed(self) -> bool:
        """Tell whether member and all required parties confirmed."""
        raise NotImplementedError

    def on_refusal(self, party: Confirmation) -> None:
        """Handle a refusal by the party whose confirmation is given."""
        raise NotImplementedError

    def expire(self) -> None:
        """Mark the order as expired."""
        raise NotImplementedError

    @abstractmethod
    def required_parties(self) -> list[PartyType]:
        """Return the required secondary parties."""
        raise NotImplementedError
