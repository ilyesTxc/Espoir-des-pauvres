from __future__ import annotations

import datetime as dt
from dataclasses import dataclass



@dataclass(kw_only=True)
class Carrier:
    """Carrier."""

    id: int
    name: str
    phone: str
