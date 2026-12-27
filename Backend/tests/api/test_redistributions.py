"""Redistribution endpoints: record the four kinds, list, sheet, shuttle sheet."""

import datetime as dt

import pytest

from app.enums import ItemStatus
from app.services import ConfirmationService, RedistributionService
from tests.factories import (
    BeneficiaryFactory,
    CarrierFactory,
    ConsignmentShopFactory,
    ItemFactory,
    RequesterFactory,
)

pytestmark = pytest.mark.django_db


def payload(destination):
    return {
        "GARDE_MEUBLE": lambda: {
            "deposit_date": "2026-03-01",
            "collector": BeneficiaryFactory().pk,
        },
        "BIANNUAL_SALE": lambda: {"buyer_name": "Ali", "estimated_amount": "40"},
        "DEPOT_VENTE": lambda: {
            "shop": ConsignmentShopFactory().pk,
            "deposit_date": "2026-03-01",
        },
        "DIRECT_GIFT": lambda: {
            "requester": RequesterFactory().pk,
            "beneficiary": BeneficiaryFactory().pk,
            "request_date": "2026-03-01",
            "transport_date": "2026-03-05",
            "carriers": [CarrierFactory().pk],
        },
    }[destination]() | {"destination": destination}


@pytest.mark.parametrize(
    ("destination", "fact"),
    [
        ("GARDE_MEUBLE", "Collector"),
        ("BIANNUAL_SALE", "Buyer"),
        ("DEPOT_VENTE", "Sale"),
        ("DIRECT_GIFT", "Transport"),
    ],
)
def test_record_each_destination_and_read_its_sheet(api, destination, fact):
    item = ItemFactory()
    url = f"/api/items/{item.reference}/redistributions/"
    response = api.post(url, payload(destination))
    assert response.status_code == 201, response.json()
    item.refresh_from_db()
    assert item.status == ItemStatus.RESERVED
    sheet = api.get(f"/api/redistributions/{response.json()['id']}/").json()
    assert sheet["destination"]["value"] == destination and sheet["waiting"]
    assert fact in [f["label"] for f in sheet["facts"]]
    assert sheet["confirmations"][0]["status"]["label"] == "Pending"
    assert api.get(sheet["pdf_url"])["Content-Type"] == "application/pdf"
    again = api.post(url, payload(destination))
    assert again.status_code == 409
    assert again.json()["error"] == "This item is no longer in stock"


def test_wrong_data_names_the_fields_and_reserves_nothing(api):
    item = ItemFactory()
    url = f"/api/items/{item.reference}/redistributions/"
    assert "destination" in api.post(url, {}).json()["fields"]
    response = api.post(url, {"destination": "GARDE_MEUBLE"})
    assert response.status_code == 400 and "collector" in response.json()["fields"]
    gift = payload("DIRECT_GIFT") | {"carriers": [], "transport_date": "2026-03-05"}
    assert api.post(url, gift).status_code == 400
    item.refresh_from_db()
    assert item.status == ItemStatus.IN_STOCK
    assert api.post("/api/items/REF-9999/redistributions/", gift).status_code == 404


def test_the_sheet_of_a_sold_deposit(api, member):
    item = ItemFactory()
    deposit = RedistributionService().record(
        member,
        item.reference,
        "DEPOT_VENTE",
        {"shop": ConsignmentShopFactory(), "deposit_date": "2026-03-01"},
    )
    token = deposit.current_confirmations().get().token
    links = ConfirmationService()
    links.confirm(token)
    facts = {
        f["label"]: f["value"]
        for f in api.get(f"/api/redistributions/{deposit.pk}/").json()["facts"]
    }
    assert facts["Sale"] == "awaiting the sale"
    links.confirm_sale(token, dt.date(2026, 4, 2), "30")
    facts = {
        f["label"]: f["value"]
        for f in api.get(f"/api/redistributions/{deposit.pk}/").json()["facts"]
    }
    assert facts["Sale"] == "sold on 02/04/2026, 30.000 DT paid back"


def test_the_list_takes_a_fixed_number_of_queries(api, django_assert_max_num_queries):
    for destination in ("GARDE_MEUBLE", "BIANNUAL_SALE", "DEPOT_VENTE", "DIRECT_GIFT") * 3:
        item = ItemFactory()
        api.post(f"/api/items/{item.reference}/redistributions/", payload(destination))
    with django_assert_max_num_queries(11):
        data = api.get("/api/redistributions/?page_size=5").json()
    assert (data["count"], data["pages"], len(data["results"])) == (12, 3, 5)
    assert data["results"][0]["item"]["status"]["value"] == "RESERVED"
    assert api.get("/api/redistributions/999999/").status_code == 404
