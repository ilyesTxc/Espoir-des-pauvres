from __future__ import annotations

import datetime as dt
from dataclasses import dataclass



@dataclass(kw_only=True)
class Vehicle:
    """Vehicle."""

    id: int
    plate_number: str
    type: str
