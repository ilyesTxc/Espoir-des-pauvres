"""Stock and search endpoints: pages, item sheet and history, change of place, take back, PDFs."""

import datetime as dt

import pytest

from app.enums import ItemStatus
from app.services import ConfirmationService, OfferService, RedistributionService
from tests.factories import (
    BeneficiaryFactory,
    CategoryFactory,
    ConsignmentShopFactory,
    ItemFactory,
    StorageLocationFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db


def _stock(places=4, items=3):
    for _ in range(places):
        place = StorageLocationFactory()
        for _ in range(items):
            ItemFactory(current_location=place, category=CategoryFactory())


def test_the_stock_by_place_is_paginated_in_a_fixed_number_of_queries(
    api, django_assert_max_num_queries
):
    place = StorageLocationFactory(name="A")
    for _ in range(51):
        ItemFactory(current_location=place, category=CategoryFactory())
    _stock()
    with django_assert_max_num_queries(10):
        data = api.get("/api/stock/").json()
    assert (data["page"], data["pages"], data["count"]) == (1, 2, 63)
    first = data["places"][0]
    assert (first["name"], first["count"], len(first["items"])) == ("A", 51, 50)
    second = api.get("/api/stock/?page=2").json()["places"][0]
    assert second["shown"] and len(second["items"]) == 1
    assert first["pdf_url"] == f"/api/stock/places/{place.pk}/pdf/"


def test_the_item_sheet_has_its_history(api, member, django_assert_max_num_queries):
    item = ItemFactory(properties={"width": 120})
    other = StorageLocationFactory(name="South")
    item.move_to(other, member)
    with django_assert_max_num_queries(10):
        data = api.get(f"/api/items/{item.reference}/").json()
    assert data["place"] == "South" and data["properties"] == {"width": 120}
    assert [e["type"] for e in data["history"]] == ["Change of place"]
    assert data["history"][0]["by"] == str(member)
    assert data["can_move"] and not data["can_take_back"]
    assert api.get("/api/items/REF-9999/").status_code == 404


def test_change_the_place(api):
    item = ItemFactory()
    other = StorageLocationFactory()
    url = f"/api/items/{item.reference}/place/"
    assert api.post(url, {}).json()["fields"]["location"]
    response = api.post(url, {"location": other.pk})
    assert response.status_code == 200 and response.json()["place"] == other.name
    assert api.post(url, {"location": other.pk}).status_code == 409  # already there


def test_take_back_from_a_depot_vente(api, member):
    item = ItemFactory()
    shop = ConsignmentShopFactory()
    deposit = RedistributionService().record(
        member,
        item.reference,
        "DEPOT_VENTE",
        {"shop": shop, "deposit_date": "2026-03-01"},
    )
    url = f"/api/items/{item.reference}/take-back/"
    assert api.post(url).status_code == 409  # still reserved
    ConfirmationService().confirm(deposit.current_confirmations().get().token)
    response = api.post(url)
    assert response.status_code == 200, response.json()
    assert response.json()["status"]["value"] == "IN_STOCK"


def test_search_by_category_keywords_and_properties(api, django_assert_max_num_queries):
    tables = CategoryFactory(name="Tables")
    small = CategoryFactory(name="Small tables", parent=tables)
    wanted = ItemFactory(category=small, description="oak table", properties={"width": 1.2})
    ItemFactory(category=tables, description="oak table", properties={"width": 0.8})
    ItemFactory(category=tables, description="oak table", status=ItemStatus.LEFT)
    query = (
        f"category={tables.pk}&keywords=oak&p-TOTAL_FORMS=1&p-INITIAL_FORMS=0"
        "&p-0-name=width&p-0-operator=%3E&p-0-value=1"
    )
    with django_assert_max_num_queries(11):
        data = api.get(f"/api/search/?{query}").json()
    assert [i["reference"] for i in data["results"]] == [wanted.reference]
    assert api.get("/api/search/?keywords=piano").json()["count"] == 0
    assert api.get("/api/search/").json()["count"] == 2  # no criterion: everything present


def test_search_reads_one_page_in_a_fixed_number_of_queries(api, django_assert_max_num_queries):
    for _ in range(55):
        ItemFactory(category=CategoryFactory())
    with django_assert_max_num_queries(8):
        data = api.get("/api/search/").json()
    assert (data["count"], data["pages"], len(data["results"])) == (55, 2, 50)


def test_search_narrowed_to_a_place_and_a_status(api, django_assert_max_num_queries):
    shop = StorageLocationFactory(name="Shop")
    here = ItemFactory(current_location=shop, status=ItemStatus.RESERVED, properties={"width": 2})
    ItemFactory(current_location=shop, properties={"width": 2})
    ItemFactory(status=ItemStatus.RESERVED, properties={"width": 2})
    narrowed = f"place={shop.pk}&status=RESERVED"
    wide = "p-TOTAL_FORMS=1&p-INITIAL_FORMS=0&p-0-name=width&p-0-operator=%3E&p-0-value=1"
    for query in (narrowed, f"{narrowed}&{wide}"):
        with django_assert_max_num_queries(10):
            data = api.get(f"/api/search/?{query}").json()
        assert [i["reference"] for i in data["results"]] == [here.reference]
    assert api.get(f"/api/search/?place={shop.pk}").json()["count"] == 2
    for wrong in ("place=x", "status=LEFT", "status=other"):
        assert api.get(f"/api/search/?{wrong}").status_code == 400


def test_a_wrong_search_is_refused(api):
    query = "p-TOTAL_FORMS=1&p-INITIAL_FORMS=0&p-0-name=width&p-0-operator=%3E&p-0-value=wide"
    response = api.get(f"/api/search/?{query}")
    assert response.status_code == 400 and "needs a number" in response.json()["error"]
    assert api.get("/api/search/?category=999999").status_code == 400


def test_the_stock_pdfs(api):
    item = ItemFactory()
    for url in (
        "/api/stock/pdf/",
        f"/api/stock/places/{item.current_location_id}/pdf/",
        f"/api/items/{item.reference}/pdf/",
    ):
        assert api.get(url)["Content-Type"] == "application/pdf", url
    assert api.get("/api/stock/places/999999/pdf/").status_code == 404


def test_a_history_entry_made_by_an_answer_carries_it(api, member):
    offer = complete_offer(created_by=member, transport_needed=False)
    offer.accept(member)
    ConfirmationService().confirm(offer.current_confirmations().get().token)
    item = OfferService().confirm_receipt(member, offer.pk)[0]
    gift = RedistributionService().record(
        member,
        item.reference,
        "GARDE_MEUBLE",
        {"collector": BeneficiaryFactory(), "deposit_date": dt.date.today()},
    )
    ConfirmationService().confirm(gift.current_confirmations().get().token)
    history = api.get(f"/api/items/{item.reference}/").json()["history"]
    answered = [e for e in history if e["confirmation"]]
    assert answered and answered[0]["confirmation"]["status"]["value"] == "CONFIRMED"
    assert all(e["kind"] for e in history)
    assert "token" not in str(history)
