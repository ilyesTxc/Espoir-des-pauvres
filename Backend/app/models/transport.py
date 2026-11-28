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
        """Add a carrier (adding the same carrier twice has no effect)."""
        self.carriers.add(carrier)

    def add_vehicle(self, vehicle) -> None:
        """Add a vehicle (adding the same vehicle twice has no effect)."""
        self.vehicles.add(vehicle)
