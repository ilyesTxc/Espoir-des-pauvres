"""Checks that every class, enumeration and method of the class reference exists (Django models)."""

import inspect

import pytest
from django.db import models as dj

import app.enums as enums
import app.models as models
import app.services as services

# Names copied from the class reference.
ENUMS = {
    "OfferStatus": "IN_PROGRESS AWAITING_CONFIRMATION CONFIRMED RECEIVED REFUSED EXPIRED",
    "ItemStatus": "IN_STOCK RESERVED AT_CONSIGNMENT LEFT",
    "ConfirmationStatus": "PENDING CONFIRMED REFUSED EXPIRED CANCELLED",
    "PartyType": "DONOR CARRIER BENEFICIARY CONSIGNMENT_SHOP BUYER",
    "RedistributionStatus": "AWAITING_CONFIRMATION DONE EXPIRED CANCELLED",
    "LocationKind": "GARDE_MEUBLE DEPOT_VENTE",
    "RequesterKind": "ORGANISATION INDIVIDUAL",
    "BackupKind": "AUTO MANUAL",
    # Not in the reference: the Oui / Non / En cours choice of the member.
    "OfferDecision": "ACCEPT REFUSE PENDING",
    # Not in the reference: where a redistribution sends the item (choice of the member).
    "RedistributionDestination": "GARDE_MEUBLE BIANNUAL_SALE DEPOT_VENTE DIRECT_GIFT",
    # Not in the reference: kinds of history entries (the reference has `event_type: str`).
    "HistoryEventType": (
        "CONFIRMATION ENTERED_STOCK MOVED RESERVED RELEASED SENT_TO_CONSIGNMENT LEFT TAKEN_BACK"
    ),
    # Not in the reference: the notification panel.
    "NotificationKind": "LINK_TO_DELIVER REFUSAL ORDER_CONFIRMED",
}
CLASSES = {
    "Member": (
        "id username password_hash full_name phone is_active last_login",
        "log_in log_out change_password deactivate",
    ),
    "Donor": ("id name phone address", "offers"),
    "Order": (
        "id created_by confirmations expires_at",
        "request_confirmations all_confirmed on_refusal expire required_parties",
    ),
    "OfferLine": ("id category nature quantity description properties", "create_items"),
    "Offer": (
        "reception_date lines status acceptance_date donor planned_location transport",
        "add_line accept refuse is_complete required_parties receive",
    ),
    "Confirmation": (
        "id party_type party_name contact token status sent_at answered_at expires_at",
        "send confirm refuse is_expired",
    ),
    "Item": (
        "reference category description properties entry_date status current_location line",
        "generate_reference move_to reserve release leave take_back history",
    ),
    "Category": ("id name parent", "subcategories"),
    "StorageLocation": ("id name address kind", "items_in_stock"),
    "ConsignmentShop": ("phone email", "pending_sales"),
    "Transport": ("id date carriers vehicles", "add_carrier add_vehicle"),
    "Carrier": ("id name phone", ""),
    "Vehicle": ("id plate_number type", ""),
    "Redistribution": ("date item status", "record complete"),
    "GardeMeubleDeparture": ("deposit_date collector", "required_parties"),
    "BiannualSale": ("estimated_amount obtained_amount buyer_name buyer_phone", "required_parties"),
    "ConsignmentDeposit": (
        "shop deposit_date estimated_amount sale_date paid_amount",
        "record_sale take_back required_parties",
    ),
    "DirectGift": ("requester beneficiary request_date transport", "required_parties"),
    "Requester": ("id name kind", ""),
    "Beneficiary": ("id name phone address", ""),
    "HistoryEvent": ("id item date_time event_type description member confirmation", ""),
    "Backup": ("id created_at file_path kind checksum", "create verify_integrity restore"),
    # Not in the reference: security infrastructure for the per-IP login lockout.
    # Not in the reference: the notification panel of a member.
    # Not in the reference: counter that gives out unique item references.
    "ReferenceCounter": ("id name last_value", "next_value"),
    "Notification": (
        "id recipient kind confirmation title message link created_at read_at",
        "mark_read",
    ),
    "LoginThrottle": (
        "id ip_address failed_count locked_until",
        "is_blocked register_failure register_success",
    ),
}
SERVICES = {
    "AuthService": [],
    "OfferService": [],
    "ConfirmationService": [],
    "NotificationService": [],  # not in the reference
    "StockService": [],
    "RedistributionService": [],
    "SearchService": [],
    "StatisticsService": [
        "offers_received",
        "donors_count",
        "beneficiaries_count",
        "acceptance_ratio_by_category",
        "outflows_by_destination",
        "main_categories_in_stock",
        "stock_evolution",
    ],
    "PdfService": [
        "tracking_sheet",
        "referencing_sheet",
        "shuttle_sheet",
        "item_sheet",
        "stock_sheet",
        "statistics_report",
        "annual_report",
    ],
    "BackupService": ["create", "verify_integrity", "restore"],
    "TransportService": [],  # not in the reference (Step 10)
}


def test_enums():
    for name, values in ENUMS.items():
        enum = getattr(enums, name)
        assert issubclass(enum, dj.TextChoices)
        assert [m.name for m in enum] == values.split()
        assert all(m.value == m.name for m in enum)
    found = {
        n
        for n, o in vars(enums).items()
        if inspect.isclass(o) and issubclass(o, dj.TextChoices) and o is not dj.TextChoices
    }
    assert found == set(ENUMS)


def test_classes_match_reference():
    assert set(models.__all__) == set(CLASSES)
    assert (
        len(models.__all__) == 25
    )  # the 22 of the reference + LoginThrottle, Notification, ReferenceCounter
    for name, (attrs, methods) in CLASSES.items():
        cls = getattr(models, name)
        assert issubclass(cls, dj.Model)
        own = {f.name for f in cls._meta.get_fields()}
        missing = {a for a in attrs.split() if a not in own and not hasattr(cls, a)}
        assert not missing, (name, missing)
        for m in methods.split():
            assert callable(getattr(cls, m)), (name, m)


def test_order_hierarchy_is_real_tables():
    Order, Offer, Redistribution = models.Order, models.Offer, models.Redistribution
    assert not Order._meta.abstract
    assert issubclass(Offer, Order) and issubclass(Redistribution, Order)
    for name in ("GardeMeubleDeparture", "BiannualSale", "ConsignmentDeposit", "DirectGift"):
        assert issubclass(getattr(models, name), Redistribution)
    assert issubclass(models.ConsignmentShop, models.StorageLocation)


def test_only_the_plain_order_leaves_required_parties_to_its_subclasses():
    with pytest.raises(NotImplementedError):
        models.Order().required_parties()
    assert models.Redistribution().required_parties() == []  # no destination, nobody to ask


def test_services():
    assert set(services.__all__) == set(SERVICES)
    for name, methods in SERVICES.items():
        cls = getattr(services, name)
        for m in methods:
            with pytest.raises(NotImplementedError):
                getattr(cls(), m)()
