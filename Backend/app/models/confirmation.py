from __future__ import annotations

import secrets

from django.db import models

from app import clock
from app.enums import ConfirmationStatus, PartyType


def _new_token() -> str:
    return secrets.token_urlsafe(32)


def _default_expiry():
    return clock.now() + clock.LINK_VALIDITY


class Confirmation(models.Model):
    """Confirmation of an order by one party."""

    order = models.ForeignKey("app.Order", on_delete=models.CASCADE, related_name="confirmations")
    party_type = models.CharField(max_length=20, choices=PartyType.choices)
    party_name = models.CharField(max_length=200)
    contact = models.CharField(max_length=200)
    token = models.CharField(max_length=64, unique=True, default=_new_token)
    status = models.CharField(
        max_length=20,
        choices=ConfirmationStatus.choices,
        default=ConfirmationStatus.PENDING,
    )
    sent_at = models.DateTimeField(null=True, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(default=_default_expiry)

    def __str__(self) -> str:
        return f"{self.party_type} {self.party_name} ({self.status})"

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
