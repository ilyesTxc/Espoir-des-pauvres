from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from app.enums import ConfirmationStatus, PartyType


@dataclass(kw_only=True)
class Confirmation:
    """Confirmation of an order by one party."""

    id: int
    party_type: PartyType
    party_name: str
    contact: str
    token: str
    status: ConfirmationStatus
    sent_at: dt.datetime | None = None
    answered_at: dt.datetime | None = None
    expires_at: dt.datetime

    def send(self) -> None:
        """Send the personal link."""
        raise NotImplementedError

    def confirm(self, token: str) -> None:
        """Confirm with the token."""
        raise NotImplementedError

    def refuse(self, token: str, reason: str) -> None:
        """Refuse with the token and a reason."""
        raise NotImplementedError

    def is_expired(self) -> bool:
        """Tell whether the link has expired."""
        raise NotImplementedError
