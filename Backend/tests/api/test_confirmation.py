"""Public endpoints of a confirmation link: the same answers as the Django page, no contact
detail, no token sent back."""

import pytest
from django.test import Client
from freezegun import freeze_time

from app.enums import ItemStatus
from app.models import Item
from app.services import RedistributionService
from tests.factories import ConsignmentShopFactory, ItemFactory, complete_offer

pytestmark = pytest.mark.django_db


def waiting_offer(member):
    offer = complete_offer(created_by=member)
    offer.accept(member)
    donor, carrier = offer.current_confirmations().order_by("pk")
    return offer, donor, carrier


def url(confirmation, action=""):
    return f"/api/confirmations/{confirmation.token}/{action}"


def test_the_summary_has_no_contact_detail_and_no_token(anonymous, member):
    offer, donor, _ = waiting_offer(member)
    response = anonymous.get(url(donor))
    assert response.status_code == 200
    data = response.json()
    assert (data["step"], data["order"], data["party"]) == ("answer", offer.reference, "donor")
    assert data["lines"][0]["nature"] == "chair"
    text = response.content.decode()
    for secret in (
        donor.token,
        offer.donor.email,
        offer.donor.phone,
        offer.donor.address,
        member.email,
        member.phone,
    ):
        assert secret not in text


def test_both_confirm_then_the_carrier_confirms_the_delivery(anonymous, member):
    offer, donor, carrier = waiting_offer(member)
    assert anonymous.post(url(donor, "confirm/")).status_code == 200
    assert anonymous.post(url(carrier, "confirm/")).status_code == 200
    assert anonymous.get(url(donor)).status_code == 409
    assert anonymous.get(url(carrier)).json()["step"] == "delivery"
    response = anonymous.post(url(carrier, "delivery/"))
    assert response.json()["outcome"] == "delivered"
    assert Item.objects.filter(status=ItemStatus.IN_STOCK).count() == 1
    assert anonymous.post(url(carrier, "delivery/")).status_code == 409


def test_refuse_with_a_reason(anonymous, member):
    offer, donor, carrier = waiting_offer(member)
    empty = anonymous.post(url(donor, "refuse/"), {"reason": " "})
    assert empty.status_code == 400 and "reason" in empty.json()["fields"]
    assert anonymous.post(url(donor, "refuse/"), {"reason": "Too late"}).status_code == 200
    offer.refresh_from_db()
    assert offer.status == "IN_PROGRESS"
    cancelled = anonymous.get(url(carrier))
    assert cancelled.status_code == 410


def test_unknown_expired_and_answered_links(anonymous, member):
    assert anonymous.get("/api/confirmations/nope/").status_code == 404
    assert anonymous.post("/api/confirmations/nope/confirm/").status_code == 404
    with freeze_time("2026-03-02 09:00:00"):
        _, donor, carrier = waiting_offer(member)
    with freeze_time("2026-03-10 09:00:00"):
        response = anonymous.get(url(donor))
        assert response.status_code == 410
        assert response.json() == {"error": "This link has expired", "fields": {}}
        assert anonymous.post(url(carrier, "confirm/")).status_code == 410


def test_the_depot_vente_confirms_the_deposit_then_the_sale(anonymous, member):
    item = ItemFactory()
    deposit = RedistributionService().record(
        member,
        item.reference,
        "DEPOT_VENTE",
        {"shop": ConsignmentShopFactory(), "deposit_date": "2026-03-01"},
    )
    link = deposit.current_confirmations().get()
    anonymous.post(url(link, "confirm/"))
    assert anonymous.get(url(link)).json()["step"] == "sale"
    wrong = anonymous.post(url(link, "sale/"), {})
    assert wrong.status_code == 400 and "sale_date" in wrong.json()["fields"]
    sold = anonymous.post(url(link, "sale/"), {"sale_date": "2026-04-01", "paid_amount": "25.5"})
    assert sold.json()["outcome"] == "sold"
    item.refresh_from_db()
    assert item.status == ItemStatus.LEFT


def test_answering_needs_the_csrf_token(member):
    _, donor, _ = waiting_offer(member)
    client = Client(enforce_csrf_checks=True)
    assert client.post(url(donor, "confirm/")).status_code == 403
