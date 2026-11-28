from __future__ import annotations

from django.db import models

from app.enums import RequesterKind


class Requester(models.Model):
    """Requester of a direct gift."""

    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=RequesterKind.choices)

    def __str__(self) -> str:
        return self.name
