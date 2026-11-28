from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from app.models.carrier import Carrier
    from app.models.vehicle import Vehicle


@dataclass(kw_only=True)
class Transport:
    """Transport of goods."""

    id: int
    date: dt.date
    carriers: list[Carrier]
    vehicles: list[Vehicle]

    def add_carrier(self, carrier: Carrier) -> None:
        """Add a carrier."""
        raise NotImplementedError

    def add_vehicle(self, vehicle: Vehicle) -> None:
        """Add a vehicle."""
        raise NotImplementedError
