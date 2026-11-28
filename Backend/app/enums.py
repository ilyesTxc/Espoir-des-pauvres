"""Enumerations of the backend."""
from enum import Enum


class OfferStatus(Enum):
    """OfferStatus."""

    IN_PROGRESS = "IN_PROGRESS"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    RECEIVED = "RECEIVED"
    REFUSED = "REFUSED"
    EXPIRED = "EXPIRED"


class ItemStatus(Enum):
    """ItemStatus."""

    IN_STOCK = "IN_STOCK"
    RESERVED = "RESERVED"
    AT_CONSIGNMENT = "AT_CONSIGNMENT"
    LEFT = "LEFT"


class ConfirmationStatus(Enum):
    """ConfirmationStatus."""

    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REFUSED = "REFUSED"
    EXPIRED = "EXPIRED"


class PartyType(Enum):
    """PartyType."""

    DONOR = "DONOR"
    CARRIER = "CARRIER"
    BENEFICIARY = "BENEFICIARY"
    CONSIGNMENT_SHOP = "CONSIGNMENT_SHOP"
    BUYER = "BUYER"


class RedistributionStatus(Enum):
    """RedistributionStatus."""

    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    DONE = "DONE"
    EXPIRED = "EXPIRED"


class LocationKind(Enum):
    """LocationKind."""

    GARDE_MEUBLE = "GARDE_MEUBLE"
    DEPOT_VENTE = "DEPOT_VENTE"


class RequesterKind(Enum):
    """RequesterKind."""

    ORGANISATION = "ORGANISATION"
    INDIVIDUAL = "INDIVIDUAL"


class BackupKind(Enum):
    """BackupKind."""

    AUTO = "AUTO"
    MANUAL = "MANUAL"
