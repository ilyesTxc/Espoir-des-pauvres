"""Checks that every class, enumeration and method of the class reference exists."""
import dataclasses
import inspect

import pytest

import app.enums as enums
import app.models as models
import app.services as services

# Names copied from the class reference.
ENUMS = {
    "OfferStatus": "IN_PROGRESS AWAITING_CONFIRMATION CONFIRMED RECEIVED REFUSED EXPIRED",
    "ItemStatus": "IN_STOCK RESERVED AT_CONSIGNMENT LEFT",
    "ConfirmationStatus": "PENDING CONFIRMED REFUSED EXPIRED",
    "PartyType": "DONOR CARRIER BENEFICIARY CONSIGNMENT_SHOP BUYER",
    "RedistributionStatus": "AWAITING_CONFIRMATION DONE EXPIRED",
    "LocationKind": "GARDE_MEUBLE DEPOT_VENTE",
    "RequesterKind": "ORGANISATION INDIVIDUAL",
    "BackupKind": "AUTO MANUAL",
}
CLASSES = {
    "Member": ("id username password_hash full_name phone is_active last_login", "log_in log_out change_password deactivate"),
    "Donor": ("id name phone address", "offers"),
    "Order": ("id created_by confirmations expires_at", "request_confirmations all_confirmed on_refusal expire required_parties"),
    "OfferLine": ("id category nature quantity description properties", "create_items"),
    "Offer": ("reception_date lines status acceptance_date donor planned_location transport", "add_line accept refuse is_complete required_parties receive"),
    "Confirmation": ("id party_type party_name contact token status sent_at answered_at expires_at", "send confirm refuse is_expired"),
    "Item": ("reference category description properties entry_date status current_location line", "generate_reference move_to reserve release leave take_back history"),
    "Category": ("id name parent", "subcategories"),
    "StorageLocation": ("id name address kind", "items_in_stock"),
    "ConsignmentShop": ("phone email", "pending_sales"),
    "Transport": ("id date carriers vehicles", "add_carrier add_vehicle"),
    "Carrier": ("id name phone", ""),
    "Vehicle": ("id plate_number type", ""),
    "Redistribution": ("date item status", "record complete"),
    "GardeMeubleDeparture": ("deposit_date collector", "required_parties"),
    "BiannualSale": ("estimated_amount obtained_amount buyer_name buyer_phone", "required_parties"),
    "ConsignmentDeposit": ("shop deposit_date estimated_amount sale_date paid_amount", "record_sale take_back required_parties"),
    "DirectGift": ("requester beneficiary request_date transport", "required_parties"),
    "Requester": ("id name kind", ""),
    "Beneficiary": ("id name phone address", ""),
    "HistoryEvent": ("id item date_time event_type description member confirmation", ""),
    "Backup": ("id created_at file_path kind checksum", "create verify_integrity restore"),
}
SERVICES = {
    "AuthService": [], "OfferService": [], "ConfirmationService": [],
    "StockService": [], "RedistributionService": [], "SearchService": [],
    "StatisticsService": "offers_received donors_count beneficiaries_count acceptance_ratio_by_category outflows_by_destination main_categories_in_stock stock_evolution".split(),
    "PdfService": "tracking_sheet referencing_sheet shuttle_sheet item_sheet stock_sheet statistics_report annual_report".split(),
    "BackupService": ["create", "verify_integrity", "restore"],
}


def test_enums():
    for name, values in ENUMS.items():
        assert [m.name for m in getattr(enums, name)] == values.split()
    found = {n for n, o in vars(enums).items()
             if inspect.isclass(o) and issubclass(o, enums.Enum) and o is not enums.Enum}
    assert found == set(ENUMS)


def test_classes_match_reference():
    assert set(models.__all__) == set(CLASSES)
    assert len(models.__all__) == 22
    for name, (attrs, methods) in CLASSES.items():
        cls = getattr(models, name)
        assert dataclasses.is_dataclass(cls)
        own = {f.name for f in dataclasses.fields(cls)}
        assert set(attrs.split()) <= own, (name, set(attrs.split()) - own)
        for m in methods.split():
            assert callable(getattr(cls, m)), (name, m)


def test_abstract_classes():
    for name in ("Order", "Redistribution"):
        assert inspect.isabstract(getattr(models, name))


def test_services():
    assert set(services.__all__) == set(SERVICES)
    for name, methods in SERVICES.items():
        cls = getattr(services, name)
        for m in methods:
            with pytest.raises(NotImplementedError):
                getattr(cls(), m)()
