"""Offer endpoints: list (filter, search, pages), record, decide, correct, receive, PDFs."""

import pytest

from app.enums import OfferStatus
from app.models import Offer, OfferLine, Transport
from app.services import ConfirmationService
from tests.factories import (
    CarrierFactory,
    CategoryFactory,
    DonorFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    StorageLocationFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db


def new_offer(category, **changes):
    data = {
        "donor": {"name": "Leila", "phone": "22 222 222", "email": "leila@example.tn"},
        "transport_needed": True,
        "lines": [
            {
                "category": category.pk,
                "nature": "kitchen chair",
                "quantity": 4,
                "properties": "width: 0.5\ncolour: red",
            }
        ],
    }
    return data | changes


def acceptance(**changes):
    data = {
        "decision": "ACCEPT",
        "planned_location": StorageLocationFactory().pk,
        "transport_needed": True,
        "transport_date": "2099-01-15",
        "carriers": [CarrierFactory().pk],
    }
    return data | changes


def test_the_list_is_paginated_filtered_and_searched(api, django_assert_max_num_queries):
    donor = DonorFactory(name="Nadia Hamdi")
    for _ in range(52):
        OfferFactory()
    wanted = OfferFactory(donor=donor)
    refused = OfferFactory(status=OfferStatus.REFUSED)
    with django_assert_max_num_queries(7):
        data = api.get("/api/offers/").json()
    assert (data["count"], data["pages"], len(data["results"])) == (53, 2, 50)
    assert data["filter"] == "to-process" and data["filters"][0]["value"] == "to-process"
    assert api.get("/api/offers/?page=2").json()["results"][-1]["donor"] == "Nadia Hamdi"
    assert api.get("/api/offers/?status=all").json()["count"] == 54
    only = api.get("/api/offers/?status=REFUSED").json()["results"]
    assert [o["reference"] for o in only] == [refused.reference]
    assert only[0]["status"] == {"value": "REFUSED", "label": "Refused", "tone": "danger"}
    for words in ("nadia", wanted.reference.lower()):
        found = api.get(f"/api/offers/?q={words}").json()["results"]
        assert [o["reference"] for o in found] == [wanted.reference]
    assert len(api.get("/api/offers/?page_size=1000").json()["results"]) == 53  # at most 100


def test_record_an_offer(api):
    category = CategoryFactory()
    response = api.post("/api/offers/", new_offer(category))
    assert response.status_code == 201
    offer = Offer.objects.get(reference=response.json()["reference"])
    assert offer.lines.get().properties == {"width": 0.5, "colour": "red"}
    assert offer.status == OfferStatus.IN_PROGRESS


def test_the_same_submission_is_recorded_once(api):
    data = new_offer(CategoryFactory())
    first = api.post("/api/offers/", data, HTTP_X_SUBMISSION_KEY="abc")
    second = api.post("/api/offers/", data, HTTP_X_SUBMISSION_KEY="abc")
    assert (first.status_code, second.status_code) == (201, 409)
    assert Offer.objects.count() == 1


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"donor": {"phone": "1"}}, "donor.name"),
        ({"donor": {"name": "X", "phone": "1", "email": "no"}}, "donor.email"),
        ({"lines": []}, "lines"),
        ({"lines": [{"nature": "x"}]}, "lines.category"),
        ({"lines": [{"quantity": "many"}]}, "lines.0.quantity"),
    ],
)
def test_a_wrong_offer_names_the_field_and_records_nothing(api, change, field):
    response = api.post("/api/offers/", new_offer(CategoryFactory()) | change)
    assert response.status_code == 400
    assert field in response.json()["fields"], response.json()
    assert not Offer.objects.exists()


def test_the_detail_has_lines_confirmations_history_and_documents(
    api, member, django_assert_max_num_queries
):
    offer = complete_offer(created_by=member)
    offer.accept(member)
    with django_assert_max_num_queries(16):
        data = api.get(f"/api/offers/{offer.reference}/").json()
    assert data["status"]["label"] == "Awaiting confirmation"
    assert [c["party"] for c in data["confirmations"]] == ["Donor", "Carrier"]
    assert data["history"] == data["confirmations"]
    assert [d["label"] for d in data["documents"]] == [
        "Print as PDF",
        "Reception shuttle sheet (PDF)",
    ]
    assert not data["can_decide"] and not data["can_correct"]
    text = api.get(f"/api/offers/{offer.reference}/").content.decode()
    assert all(c.token not in text for c in offer.confirmations.all())
    assert api.get("/api/offers/O-1999-001/").status_code == 404


def test_accept_an_offer(api, member):
    offer = complete_offer(created_by=member)
    response = api.post(f"/api/offers/{offer.reference}/decision/", acceptance())
    assert response.status_code == 200, response.json()
    assert response.json()["status"]["value"] == "AWAITING_CONFIRMATION"
    assert response.json()["message"].startswith("Offer accepted")
    again = api.post(f"/api/offers/{offer.reference}/decision/", acceptance())
    assert again.status_code == 409


def test_an_incomplete_acceptance_highlights_the_fields_and_keeps_nothing(api):
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    before = Transport.objects.count()
    response = api.post(f"/api/offers/{offer.reference}/decision/", acceptance(carriers=[]))
    assert response.status_code == 400
    assert response.json()["fields"] == {"carriers": ["Required: at least one carrier."]}
    offer.refresh_from_db()
    assert offer.status == OfferStatus.IN_PROGRESS and Transport.objects.count() == before


def test_an_acceptance_before_the_offer_names_the_date(api):
    offer = complete_offer()
    response = api.post(
        f"/api/offers/{offer.reference}/decision/", acceptance(acceptance_date="2000-01-01")
    )
    assert response.status_code == 400 and "acceptance_date" in response.json()["fields"]


@pytest.mark.parametrize(("choice", "status"), [("REFUSE", "REFUSED"), ("PENDING", "IN_PROGRESS")])
def test_refuse_or_postpone(api, choice, status):
    offer = complete_offer()
    response = api.post(f"/api/offers/{offer.reference}/decision/", {"decision": choice})
    assert response.json()["status"]["value"] == status


def test_correct_the_offer_and_its_lines(api):
    offer = complete_offer()
    base = f"/api/offers/{offer.reference}"
    changed = api.put(
        f"{base}/",
        {
            "name": "New name",
            "phone": "1",
            "reception_date": "2026-01-03",
            "transport_needed": False,
            "version": offer.version,
        },
    )
    assert changed.status_code == 200 and changed.json()["donor"]["name"] == "New name"
    category = CategoryFactory()
    added = api.post(f"{base}/lines/", {"category": category.pk, "nature": "table"})
    assert added.status_code == 201
    line = OfferLine.objects.get(offer=offer, nature="table")
    fixed = api.put(f"{base}/lines/{line.pk}/", {"category": category.pk, "nature": "desk"})
    assert fixed.status_code == 400  # a correction replaces every field: the quantity too
    fixed = api.put(
        f"{base}/lines/{line.pk}/",
        {"category": category.pk, "nature": "desk", "quantity": 2, "version": 1},
    )
    assert [x["nature"] for x in fixed.json()["lines"]][-1] == "desk"
    assert api.delete(f"{base}/lines/{line.pk}/", {"version": 2}).status_code == 200
    last = offer.lines.get()
    kept = api.delete(f"{base}/lines/{last.pk}/", {"version": 1})
    assert kept.status_code == 400  # the last line stays
    assert api.delete(f"{base}/lines/999999/", {"version": 1}).status_code == 404


def test_confirm_the_receipt_without_transport(api, member):
    offer = complete_offer(created_by=member, transport_needed=False)
    url = f"/api/offers/{offer.reference}/receipt/"
    assert api.post(url).status_code == 409  # not confirmed yet
    offer.accept(member)
    ConfirmationService().confirm(offer.current_confirmations().get().token)
    response = api.post(url)
    assert response.status_code == 200
    assert response.json()["message"] == "Receipt confirmed: 1 item(s) entered the stock."
    assert [i["status"]["value"] for i in response.json()["items"]] == ["IN_STOCK"]


def test_the_documents_are_pdfs(api):
    offer = complete_offer(created_by=MemberFactory())
    base = f"/api/offers/{offer.reference}/pdf"
    for kind in ("tracking", "reception"):
        assert api.get(f"{base}/{kind}/")["Content-Type"] == "application/pdf"
    assert api.get(f"{base}/items/").status_code == 409
    assert api.get(f"{base}/other/").status_code == 404
