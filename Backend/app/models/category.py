from __future__ import annotations

import datetime as dt
from dataclasses import dataclass



@dataclass(kw_only=True)
class Category:
    """Item category."""

    id: int
    name: str
    parent: Category | None = None

    def subcategories(self) -> list[Category]:
        """Return the direct subcategories."""
        raise NotImplementedError
