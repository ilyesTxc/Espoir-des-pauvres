from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from app.enums import OfferDecision, OfferStatus
from app.exceptions import InvalidOrderState
from app.models import Donor, Offer, OfferLine
from app.permissions import require_active_member

DONOR_KEYS = {"name", "phone", "address", "email"}
LINE_KEYS = {"category", "nature", "quantity", "description", "properties"}
# The offers a member still has something to do with. Refused and expired offers disappear from the
# lists but stay in the database for the statistics. TODO(question): is CONFIRMED (waiting for the
# delivery) still "to process", and RECEIVED no longer?
TO_PROCESS = (
    OfferStatus.IN_PROGRESS,
    OfferStatus.AWAITING_CONFIRMATION,
    OfferStatus.CONFIRMED,
)


class OfferService:
    """Business service: create offers, decide on offers (sequence diagram 1)."""

    def create_offer(
        self, member, donor_data: dict, lines: list[dict], *, transport_needed: bool = True
    ) -> Offer:
        """Record an offer (status IN_PROGRESS) with its donor and its 1 to n lines.

        `donor_data`: name and phone (required), address and email (optional). The donor is
        looked up by phone; an existing donor is reused (its blank address or email is filled in,
        nothing is overwritten), otherwise a new donor is saved.
        `lines`: dictionaries with `category` (a Category), `nature` (required), `quantity`
        (default 1), `description`, `properties`.
        Everything is saved together or nothing is. Raises PermissionDenied (no active member),
        ValueError (unknown key) and Django's ValidationError (missing or invalid data).
        """
        require_active_member(member)
        self._check_keys(donor_data, DONOR_KEYS, "donor")
        for line in lines:
            self._check_keys(line, LINE_KEYS, "line")
        if not lines:
            raise ValidationError({"lines": "An offer needs at least one line."})
        with transaction.atomic():
            donor = self._find_or_create_donor(donor_data)
            offer = Offer.objects.create(
                created_by=member, donor=donor, transport_needed=transport_needed
            )
            for fields in lines:
                offer.add_line(OfferLine(**fields))
        return offer

    def decide(self, member, offer_id: int, decision: str, details=None) -> Offer:
        """Record the acceptance choice of the member: Oui, Non or En cours de traitement.

        - REFUSE: the offer is refused and kept for the statistics.
        - PENDING: nothing changes, the decision comes later.
        - ACCEPT: `details` (see Offer.accept) completes the offer; if it is complete it is sent
          for confirmation (donor and each carrier, valid 7 days); otherwise IncompleteOffer
          lists the missing fields and the offer stays IN_PROGRESS.
        Raises ValueError (unknown decision), Offer.DoesNotExist, PermissionDenied and
        InvalidOrderState (the offer is not IN_PROGRESS).
        """
        if decision not in OfferDecision.values:
            raise ValueError(f"Unknown decision: {decision!r}")
        offer = Offer.objects.get(pk=offer_id)
        if decision == OfferDecision.REFUSE:
            offer.refuse(member)
        elif decision == OfferDecision.ACCEPT:
            offer.accept(member, details)
        else:
            require_active_member(member)
        return offer

    def add_line(self, member, reference: str, line: dict) -> OfferLine:
        """Add a line to an offer still in progress (see Offer.add_line). `line` as in
        create_offer. Raises PermissionDenied, ValueError (unknown key), Offer.DoesNotExist,
        InvalidOrderState and Django's ValidationError."""
        require_active_member(member)
        self._check_keys(line, LINE_KEYS, "line")
        offer = self.get_offer(reference)
        new_line = OfferLine(**line)
        offer.add_line(new_line)
        return new_line

    def get_offer(self, reference: str) -> Offer:
        """The offer with this reference ("O-2026-015"). Raises Offer.DoesNotExist."""
        return Offer.objects.get(reference=reference)

    def confirm_receipt(self, member, offer_id: int) -> list:
        """The member confirms that the items of an offer without transport arrived (the donor
        brought them). For an offer with a transport the carrier confirms the delivery instead
        (ConfirmationService.confirm_delivery). Returns the new items.
        TODO(question): who confirms the delivery when there is no carrier?
        """
        offer = Offer.objects.get(pk=offer_id)
        if offer.transport_needed:
            raise InvalidOrderState("The carrier confirms the delivery of this offer.")
        return offer.receive(member=member)

    def can_decide(self, offer: Offer) -> bool:
        """Lines are added and the decision is taken only while the offer is IN_PROGRESS (the rule
        of Offer.add_line and Offer.accept); the offer sheet shows those forms then."""
        return offer.status == OfferStatus.IN_PROGRESS

    def can_confirm_receipt(self, offer: Offer) -> bool:
        """The member confirms the receipt of a CONFIRMED offer without transport (the rule of
        confirm_receipt and Offer.receive); the offer sheet shows the button then."""
        return offer.status == OfferStatus.CONFIRMED and not offer.transport_needed

    def offers_to_process(self):
        """The list of offers to process: in progress, waiting for confirmation, or confirmed and
        waiting for the delivery. Refused, expired and received offers are not in it (they stay in
        the database for the statistics). Oldest first."""
        return Offer.objects.filter(status__in=TO_PROCESS).order_by("reception_date", "pk")

    @staticmethod
    def _check_keys(data: dict, allowed: set, what: str) -> None:
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"Unknown {what} fields: {sorted(unknown)}")

    @classmethod
    def _find_or_create_donor(cls, data: dict) -> Donor:
        """The donor with this phone, completed (blank address or email), or a new donor."""
        fields = {key: (data.get(key) or "").strip() for key in DONOR_KEYS}
        cls._check_donor(fields)
        donor = Donor.objects.filter(phone=fields["phone"]).order_by("pk").first()
        if donor is None:
            return Donor.objects.create(**fields)
        cls._complete_donor(donor, fields)
        return donor

    @staticmethod
    def _check_donor(fields: dict) -> None:
        """Name and phone required, email valid if given. Raises Django's ValidationError."""
        errors = {}
        if not fields["name"]:
            errors["name"] = "The name of the donor is required."
        if not fields["phone"]:
            errors["phone"] = "The phone number of the donor is required."
        if fields["email"]:
            try:
                validate_email(fields["email"])
            except ValidationError:
                errors["email"] = "Enter a valid email address."
        if errors:
            raise ValidationError(errors)

    @staticmethod
    def _complete_donor(donor: Donor, fields: dict) -> None:
        """Fill in the blank address or email of a known donor; nothing is overwritten."""
        changed = [key for key in ("address", "email") if fields[key] and not getattr(donor, key)]
        for key in changed:
            setattr(donor, key, fields[key])
        if changed:
            donor.save(update_fields=changed)
