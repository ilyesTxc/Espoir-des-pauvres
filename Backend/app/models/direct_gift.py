from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import models

from app.enums import PartyType
from app.models.redistribution import Redistribution


class DirectGift(Redistribution):
    """Direct gift to a beneficiary, asked by a requester, with an optional transport.

    The beneficiary and each carrier of the transport confirm (as for an offer: the donor and each
    carrier). Confirmed: the item leaves (LEFT).

    TODO(question): must the requester confirm too? There is no REQUESTER party type and the use
    case diagram links only the beneficiary and the carrier to the confirmation, so today it does
    not.
    """

    requester = models.ForeignKey("app.Requester", on_delete=models.PROTECT)
    beneficiary = models.ForeignKey("app.Beneficiary", on_delete=models.PROTECT)
    request_date = models.DateField()
    transport = models.ForeignKey("app.Transport", null=True, blank=True, on_delete=models.SET_NULL)

    def clean(self) -> None:
        """A transport needs at least one carrier (as for an offer)."""
        if self.transport_id is not None and not self.transport.carriers.exists():
            raise ValidationError({"transport": "A transport needs at least one carrier."})

    def required_parties(self) -> list:
        """The beneficiary, then each carrier of the transport (if any)."""
        return super().required_parties()

    def _party_details(self) -> list[tuple[str, str, str]]:
        parties = [(PartyType.BENEFICIARY, self.beneficiary.name, self.beneficiary.email)]
        if self.transport_id is not None:
            parties += [
                (PartyType.CARRIER, carrier.name, carrier.email)
                for carrier in self.transport.carriers.order_by("pk")
            ]
        return parties
