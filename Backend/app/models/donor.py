from __future__ import annotations

from django.db import models


class Donor(models.Model):
    """Donor of an offer."""

    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    def __str__(self) -> str:
        return self.name

    def offers(self):
        """Return the offers proposed by this donor."""
        return self.offer_set.all()
