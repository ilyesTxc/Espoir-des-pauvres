from __future__ import annotations

from django.db import models


class Transport(models.Model):
    """Transport of goods."""

    date = models.DateField()
    carriers = models.ManyToManyField("app.Carrier", blank=True)
    vehicles = models.ManyToManyField("app.Vehicle", blank=True)

    def __str__(self) -> str:
        return f"Transport {self.date}"

    def add_carrier(self, carrier) -> None:
        """Add a carrier."""
        raise NotImplementedError

    def add_vehicle(self, vehicle) -> None:
        """Add a vehicle."""
        raise NotImplementedError
