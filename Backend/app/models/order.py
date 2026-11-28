from __future__ import annotations

from django.db import models


class Order(models.Model):
    """Order needing double verification.

    A real table (multi-table inheritance): Offer and Redistribution extend it and
    Confirmation points to any order through a normal foreign key.
    """

    created_by = models.ForeignKey("app.Member", on_delete=models.PROTECT)
    expires_at = models.DateTimeField(null=True, blank=True)
    # `confirmations` is the reverse side of Confirmation.order.

    def __str__(self) -> str:
        return f"Order {self.pk}"

    def request_confirmations(self) -> None:
        """Create and send the confirmations."""
        raise NotImplementedError

    def all_confirmed(self) -> bool:
        """Tell whether member and all required parties confirmed."""
        raise NotImplementedError

    def on_refusal(self, party) -> None:
        """Handle a refusal by the party whose confirmation is given."""
        raise NotImplementedError

    def expire(self) -> None:
        """Mark the order as expired."""
        raise NotImplementedError

    def required_parties(self) -> list:
        """Return the required secondary parties (PartyType). Overridden by subclasses."""
        raise NotImplementedError
