"""The list behind each bar of the statistics has exactly what the bar counts (Step 20)."""

import datetime as dt

import pytest

from app.enums import OfferDecision
from app.services import ConfirmationService, OfferService, RedistributionService
from tests.factories import BeneficiaryFactory, MemberFactory, complete_offer

pytestmark = pytest.mark.django_db

YEAR = dt.date.today().year


@pytest.fixture
def a_year(member):
    """One offer in progress, one refused, one received; one of its items handed over."""
    complete_offer(created_by=member)
    OfferService().decide(member, complete_offer(created_by=member).pk, OfferDecision.REFUSE)
    items = []
    for _ in range(2):  # two deliveries: one item leaves, the other stays in stock
        offer = complete_offer(created_by=member, transport_needed=False)
        offer.accept(member)
        ConfirmationService().confirm(offer.current_confirmations().get().token)
        items += OfferService().confirm_receipt(member, offer.pk)
    gift = RedistributionService().record(
        member,
        items[0].reference,
        "GARDE_MEUBLE",
        {"collector": BeneficiaryFactory(), "deposit_date": dt.date.today()},
    )
    for answer in gift.current_confirmations():
        ConfirmationService().confirm(answer.token)


def test_every_bar_opens_a_list_of_its_size(api, a_year, django_assert_max_num_queries):
    sections = api.get(f"/api/statistics/?year={YEAR}").json()["sections"]
    seen = set()
    for section in [s for s in sections if s["clickable"]]:
        for row, bar in enumerate(section["bars"]):
            url = f"/api/statistics/details/?year={YEAR}&section={section['key']}&row={row}"
            with django_assert_max_num_queries(45):
                data = api.get(url).json()
            assert data["count"] == bar["value"], (section["key"], bar)
            assert all(entry["link"].startswith("/app/") for entry in data["results"])
            if bar["value"]:
                seen.add(section["key"])
    assert seen == {"offers", "categories", "items", "outflows", "stock", "evolution"}


def test_the_lists_are_for_members_and_refuse_what_does_not_exist(api, client, a_year):
    base = f"/api/statistics/details/?year={YEAR}"
    for wrong in ("&section=people&row=0", "&section=offers&row=99", "&section=offers&row=x"):
        assert api.get(base + wrong).status_code == 404, wrong
    assert client.get(f"{base}&section=offers&row=0", secure=True).status_code == 401
    assert api.post(base, {}).status_code == 405
    client.force_login(MemberFactory())
    assert client.get(f"{base}&section=offers&row=0", secure=True).status_code == 200
