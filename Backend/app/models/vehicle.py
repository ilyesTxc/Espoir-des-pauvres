from __future__ import annotations

from django.db import models


class Vehicle(models.Model):
    """Vehicle."""

    plate_number = models.CharField(max_length=30, unique=True)
    type = models.CharField(max_length=100, blank=True)

    def __str__(self) -> str:
        return self.plate_number
