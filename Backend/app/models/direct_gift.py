from __future__ import annotations

from django.db import models

from app.models.redistribution import Redistribution


class DirectGift(Redistribution):
    """Direct gift to a beneficiary."""

    requester = models.ForeignKey("app.Requester", on_delete=models.PROTECT)
    beneficiary = models.ForeignKey("app.Beneficiary", on_delete=models.PROTECT)
    request_date = models.DateField()
    transport = models.ForeignKey("app.Transport", null=True, blank=True, on_delete=models.SET_NULL)

    def required_parties(self) -> list:
        """Return the required secondary parties."""
        raise NotImplementedError
