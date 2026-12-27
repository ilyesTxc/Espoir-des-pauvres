"""Step 19 (code review): a value of the wrong JSON type is refused, never a server error."""

import pytest

from app.models import Offer
from app.services import RedistributionService
from tests.factories import (
    ConsignmentShopFactory,
    ItemFactory,
    OfferFactory,
    OfferLineFactory,
)

pytestmark = pytest.mark.django_db

JUNK = [123, 1.5, True, [], [1], [{}], {"a": 1}]


@pytest.fixture
def offer():
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    return offer


@pytest.mark.parametrize("junk", JUNK)
def test_a_date_of_the_wrong_type(api, offer, junk):
    response = api.put(f"/api/offers/{offer.reference}/", {"reception_date": junk})
    assert response.status_code == 400
    decision = {"decision": "ACCEPT", "transport_date": junk, "carriers": junk}
    assert api.post(f"/api/offers/{offer.reference}/decision/", decision).status_code == 400


@pytest.mark.parametrize("junk", JUNK)
def test_a_destination_of_the_wrong_type(api, junk):
    url = f"/api/items/{ItemFactory().reference}/redistributions/"
    assert api.post(url, {"destination": junk}).status_code == 400


@pytest.mark.parametrize("junk", JUNK)
def test_a_sale_date_of_the_wrong_type(api, anonymous, member, junk):
    deposit = RedistributionService().record(
        member,
        ItemFactory().reference,
        "DEPOT_VENTE",
        {"shop": ConsignmentShopFactory(), "deposit_date": "2026-03-01"},
    )
    link = f"/api/confirmations/{deposit.current_confirmations().get().token}"
    anonymous.post(f"{link}/confirm/")
    response = anonymous.post(f"{link}/sale/", {"sale_date": junk, "paid_amount": junk})
    assert response.status_code == 400
    assert anonymous.post(f"{link}/refuse/", {"reason": junk}).status_code < 500


def test_numbers_are_accepted_where_a_form_would_take_them_as_text(api):
    data = {
        "donor": {"name": "Leila", "phone": 22222222},
        "lines": [{"category": OfferLineFactory().category_id, "nature": "x", "quantity": 2}],
    }
    response = api.post("/api/offers/", data)
    assert response.status_code == 201, response.json()
    assert Offer.objects.get(reference=response.json()["reference"]).donor.phone == "22222222"
