from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db import models, transaction

from app import clock
from app.enums import ConfirmationStatus, OfferStatus, PartyType
from app.exceptions import IncompleteOffer, InvalidOrderState
from app.models.order import Order
from app.models.reference_counter import ReferenceCounter
from app.permissions import require_active_member

# What `accept(member, details)` may set.
# TODO(question): the type of `details` is not specified in the reference.
DETAIL_KEYS = {"acceptance_date", "planned_location", "transport", "transport_needed"}


class Offer(Order):
    """Offer received from a donor."""

    # Added (not in the reference): "O-2026-015", for traceability. Given out when the offer is
    # created (a counter per year of the reception date) and never changed.
    reference = models.CharField(max_length=20, unique=True, editable=False)
    reception_date = models.DateField(default=clock.today)
    # `lines` is the reverse side of OfferLine.offer.
    status = models.CharField(
        max_length=25, choices=OfferStatus.choices, default=OfferStatus.IN_PROGRESS
    )
    acceptance_date = models.DateField(null=True, blank=True)
    donor = models.ForeignKey("app.Donor", on_delete=models.PROTECT)
    planned_location = models.ForeignKey(
        "app.StorageLocation", null=True, blank=True, on_delete=models.SET_NULL
    )
    transport = models.ForeignKey("app.Transport", null=True, blank=True, on_delete=models.SET_NULL)
    # Added (not in the reference): False when the donor brings the items himself. No transport,
    # no carrier to ask: only the donor confirms.
    transport_needed = models.BooleanField(default=True)
    # Added (Step 19): counts the changes of what a correction writes (the donor, the date, the
    # transport), so that a correction made from an older reading is refused.
    version = models.PositiveIntegerField(default=1)

    class Meta:
        indexes = [models.Index(fields=["status"], name="offer_status_idx")]

    def __str__(self) -> str:
        return f"Offer {self.reference} ({self.status})"

    @property
    def label(self) -> str:
        """How the offer is named to people: its reference."""
        return self.reference

    @classmethod
    def generate_reference(cls, year: int) -> str:
        """The next reference of the year: "O-2026-001", "O-2026-002"... (a number per year).

        Taken from a locked counter inside a transaction, like the item references.
        """
        return f"O-{year}-{ReferenceCounter.next_value(f'offer-{year}'):03d}"

    def save(self, *args, **kwargs):
        """Save the offer. A new offer gets its reference (any value given is replaced); the
        reference of an existing offer can never change."""
        if self._state.adding:
            year = self._meta.get_field("reception_date").to_python(self.reception_date).year
            with transaction.atomic():  # a failed insert gives the number back
                self.reference = self.generate_reference(year)
                super().save(*args, **kwargs)
            return
        stored = Offer.objects.filter(pk=self.pk).values_list("reference", flat=True).first()
        if stored is not None and stored != self.reference:
            self.reference = stored
            raise ValueError("The reference of an offer cannot change.")
        super().save(*args, **kwargs)

    def add_line(self, line) -> None:
        """Add a line to the offer (only while it is IN_PROGRESS).

        The line is validated (a nature, a category, a quantity of at least 1, properties as a
        dictionary) and saved. Raises Django's ValidationError for an invalid line and
        InvalidOrderState if the offer was already sent for confirmation or decided.
        """
        if self.status != OfferStatus.IN_PROGRESS:
            raise InvalidOrderState("Lines can only be added while the offer is in progress.")
        line.offer = self
        line.full_clean()
        line.save()

    def missing_fields(self) -> list[str]:
        """What is still missing before the offer can be accepted.

        Added (not in the reference) so that the form can highlight the missing fields. Values:
        "lines", "planned_location", "transport" (none chosen) or "carriers" (transport without
        carrier). When no transport is needed, only "lines" and "planned_location" can be missing.
        """
        missing = []
        if not self.lines.exists():
            missing.append("lines")
        if self.planned_location_id is None:
            missing.append("planned_location")
        if self.transport_needed:
            if self.transport_id is None:
                missing.append("transport")
            elif not self.transport.carriers.exists():
                missing.append("carriers")
        return missing

    def is_complete(self) -> bool:
        """Tell whether the offer has all required fields: at least one line, a planned storage
        place, and (unless `transport_needed` is False) a transport with at least one carrier."""
        return not self.missing_fields()

    def accept(self, member, details: Any = None) -> None:
        """Accept the offer and ask for the confirmations.

        `details` is a dictionary that may hold `acceptance_date` (default: today),
        `planned_location`, `transport` and `transport_needed` (False: the donor brings the items,
        so there is no transport); whatever it gives replaces what the offer had. If the
        offer is complete it is sent for confirmation (see request_confirmations): one
        confirmation for the donor and one per carrier, and the status becomes
        AWAITING_CONFIRMATION. Nothing changes otherwise.

        Raises PermissionDenied (no active member), InvalidOrderState (not IN_PROGRESS),
        ValueError (unknown key in `details`, or a transport given while none is needed),
        Django's ValidationError (the acceptance date is before the date of the offer: team
        decision of 2026-11-29, CR-11) and IncompleteOffer (missing information).
        """
        require_active_member(member)
        if self.status != OfferStatus.IN_PROGRESS:
            raise InvalidOrderState("Only an offer in progress can be accepted.")
        details = dict(details or {})
        unknown = set(details) - DETAIL_KEYS
        if unknown:
            raise ValueError(f"Unknown details: {sorted(unknown)}")
        before = (
            self.acceptance_date,
            self.planned_location,
            self.transport,
            self.transport_needed,
        )
        try:
            self.transport_needed = details.get("transport_needed", self.transport_needed)
            if not self.transport_needed and details.get("transport") is not None:
                raise ValueError("A transport was given but none is needed.")
            self.planned_location = details.get("planned_location", self.planned_location)
            self.transport = details.get("transport", self.transport)
            if not self.transport_needed:
                self.transport = None
            self.acceptance_date = details.get("acceptance_date") or clock.today()
            self._check_acceptance_date()
            missing = self.missing_fields()
            if missing:
                raise IncompleteOffer(missing)
            self.request_confirmations()
        except Exception:
            (
                self.acceptance_date,
                self.planned_location,
                self.transport,
                self.transport_needed,
            ) = before
            raise

    def _check_acceptance_date(self) -> None:
        reception = self._meta.get_field("reception_date").to_python(self.reception_date)
        if self.acceptance_date < reception:
            raise ValidationError(
                {
                    "acceptance_date": "The acceptance date cannot be before the date of the "
                    f"offer ({reception:%d/%m/%Y})."
                }
            )

    def refuse(self, member) -> None:
        """Refuse the offer (kept in the database for the statistics).

        Only an offer still IN_PROGRESS can be refused. Raises PermissionDenied (no active member)
        and InvalidOrderState.
        """
        require_active_member(member)
        if self.status != OfferStatus.IN_PROGRESS:
            raise InvalidOrderState("Only an offer in progress can be refused.")
        self.status = OfferStatus.REFUSED
        self.save(update_fields=["status"])

    def required_parties(self) -> list:
        """The donor and each carrier of the transport (none when no transport is needed): one
        entry per confirmation."""
        return [party_type for party_type, _, _ in self._party_details()]

    def receive(self, *, confirmation=None, member=None) -> list:
        """Receive the offer: its items are created and the offer becomes RECEIVED.

        Only a CONFIRMED offer, and only when the delivery is confirmed: by a carrier (the
        `confirmation` of one of the carriers of this offer, already CONFIRMED) when a transport
        is needed, or by the `member` who takes it in when the donor brings the items himself
        (TODO(question): who confirms the delivery when there is no carrier?). One item per unit of
        each line, in one transaction. Raises InvalidOrderState, PermissionDenied, ValueError (a
        confirmation that is not a carrier's of this offer).
        """
        with transaction.atomic():
            current = Offer.objects.select_for_update().get(pk=self.pk)
            if current.status != OfferStatus.CONFIRMED:
                raise InvalidOrderState("Only a confirmed offer can be received.")
            self.status = current.status
            if self.transport_needed:
                self._check_delivery_confirmation(confirmation)
            else:
                require_active_member(member)
            items = []
            for line in self.lines.order_by("pk"):
                items += line.create_items(confirmation=confirmation, member=member)
            self.status = OfferStatus.RECEIVED
            self.save(update_fields=["status"])
        return items

    def _check_delivery_confirmation(self, confirmation) -> None:
        if confirmation is None:
            raise InvalidOrderState("A carrier must confirm the delivery.")
        confirmation.refresh_from_db(fields=["status"])
        if (
            confirmation.order_id != self.pk
            or confirmation.request_round != self.confirmation_round
            or confirmation.party_type != PartyType.CARRIER
            or confirmation.status != ConfirmationStatus.CONFIRMED
        ):
            raise ValueError("This is not the confirmation of a carrier of this offer.")

    # --- Order hooks ---------------------------------------------------------------------

    def _party_details(self) -> list[tuple[str, str, str]]:
        parties = [(PartyType.DONOR, self.donor.name, self.donor.email)]
        if self.transport_needed and self.transport_id is not None:
            parties += [
                (PartyType.CARRIER, carrier.name, carrier.email)
                for carrier in self.transport.carriers.order_by("pk")
            ]
        return parties

    def _check_can_request_confirmations(self) -> None:
        if self.status != OfferStatus.IN_PROGRESS:
            raise InvalidOrderState("Only an offer in progress can be sent for confirmation.")
        missing = self.missing_fields()
        if missing:
            raise IncompleteOffer(missing)

    def _is_awaiting(self) -> bool:
        return self.status == OfferStatus.AWAITING_CONFIRMATION

    def _mark_awaiting(self) -> None:
        self.version += 1  # accepting may change the transport: older readings are stale
        self.status = OfferStatus.AWAITING_CONFIRMATION

    def _mark_confirmed(self) -> None:
        self.status = OfferStatus.CONFIRMED

    def _mark_party_refused(self) -> None:
        self.status = OfferStatus.IN_PROGRESS

    def _mark_expired(self) -> None:
        self.status = OfferStatus.EXPIRED
