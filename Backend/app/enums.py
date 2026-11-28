"""Enumerations of the backend (Django TextChoices)."""

from django.db import models


class OfferStatus(models.TextChoices):
    IN_PROGRESS = "IN_PROGRESS"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    RECEIVED = "RECEIVED"
    REFUSED = "REFUSED"
    EXPIRED = "EXPIRED"


class ItemStatus(models.TextChoices):
    IN_STOCK = "IN_STOCK"
    RESERVED = "RESERVED"
    AT_CONSIGNMENT = "AT_CONSIGNMENT"
    LEFT = "LEFT"


class ConfirmationStatus(models.TextChoices):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REFUSED = "REFUSED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class PartyType(models.TextChoices):
    DONOR = "DONOR"
    CARRIER = "CARRIER"
    BENEFICIARY = "BENEFICIARY"
    CONSIGNMENT_SHOP = "CONSIGNMENT_SHOP"
    BUYER = "BUYER"


class RedistributionStatus(models.TextChoices):
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    DONE = "DONE"
    EXPIRED = "EXPIRED"
    # Added (not in the reference): refused by a party; activity diagram 3 says "redistribution
    # cancelled" (EXPIRED stays for time, as for the confirmations).
    CANCELLED = "CANCELLED"


class LocationKind(models.TextChoices):
    GARDE_MEUBLE = "GARDE_MEUBLE"
    DEPOT_VENTE = "DEPOT_VENTE"


class RequesterKind(models.TextChoices):
    ORGANISATION = "ORGANISATION"
    INDIVIDUAL = "INDIVIDUAL"


class BackupKind(models.TextChoices):
    AUTO = "AUTO"
    MANUAL = "MANUAL"


class NotificationKind(models.TextChoices):
    LINK_TO_DELIVER = "LINK_TO_DELIVER"
    REFUSAL = "REFUSAL"
    ORDER_CONFIRMED = "ORDER_CONFIRMED"


class OfferDecision(models.TextChoices):
    """The acceptance choice of the member: Oui / Non / En cours de traitement."""

    ACCEPT = "ACCEPT"
    REFUSE = "REFUSE"
    PENDING = "PENDING"


class RedistributionDestination(models.TextChoices):
    """Where an item goes (sequence diagram 3). Not in the reference: the choice of the member."""

    GARDE_MEUBLE = "GARDE_MEUBLE"
    BIANNUAL_SALE = "BIANNUAL_SALE"
    DEPOT_VENTE = "DEPOT_VENTE"
    DIRECT_GIFT = "DIRECT_GIFT"


class HistoryEventType(models.TextChoices):
    """Kinds of history entries of an item (the reference only says `event_type: str`)."""

    CONFIRMATION = "CONFIRMATION"
    ENTERED_STOCK = "ENTERED_STOCK"
    MOVED = "MOVED"
    RESERVED = "RESERVED"
    RELEASED = "RELEASED"
    SENT_TO_CONSIGNMENT = "SENT_TO_CONSIGNMENT"
    LEFT = "LEFT"
    TAKEN_BACK = "TAKEN_BACK"
