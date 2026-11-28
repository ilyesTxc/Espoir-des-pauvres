from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from app.enums import RequesterKind


@dataclass(kw_only=True)
class Requester:
    """Requester of a direct gift."""

    id: int
    name: str
    kind: RequesterKind
