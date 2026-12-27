"""The read-only figures behind the dashboard of the web application (Step 20)."""

import datetime as dt

import pytest
from django.utils import timezone

from app.enums import ItemStatus
from app.models import Offer
from app.services import StatisticsService
from tests.factories import ItemFactory, MemberFactory, OfferFactory, complete_offer

pytestmark = pytest.mark.django_db

URL = "/api/statistics/monthly/"


def test_offers_and_departures_by_month(api, django_assert_max_num_queries):
    year = dt.date.today().year
    gone = ItemFactory(status=ItemStatus.LEFT)  # comes with its own offer
    gone.historyevent_set.create(event_type="LEFT", description="Left", date_time=timezone.now())
    before = Offer.objects.filter(reception_date__year=year, reception_date__month=1).count()
    for day in (dt.date(year, 1, 5), dt.date(year, 1, 20), dt.date(year - 1, 1, 3)):
        OfferFactory(reception_date=day)
    with django_assert_max_num_queries(45):  # three per month for the evolution, fixed
        data = api.get(URL).json()
    assert data["year"] == year
    assert data["months"][0] == {
        "month": 1,
        "name": "January",
        "offers": before + 2,
        "redistributed": 0 if dt.date.today().month > 1 else 1,
    }
    evolution = StatisticsService().stock_evolution(year)
    assert [m["redistributed"] for m in data["months"]] == [m["left"] for m in evolution]
    assert sum(m["redistributed"] for m in data["months"]) == 1


def test_the_figures_are_for_members_only_and_read_only(client):
    assert client.get(URL, secure=True).status_code == 401
    client.force_login(MemberFactory())
    assert client.post(URL, secure=True).status_code == 405


def test_an_unknown_year_is_refused(api):
    assert api.get(f"{URL}?year=1900").status_code == 400


def test_the_redistributions_can_be_limited_to_one_status(api, django_assert_max_num_queries):
    complete_offer()
    with django_assert_max_num_queries(8):
        data = api.get("/api/redistributions/?status=AWAITING_CONFIRMATION").json()
    assert data["count"] == 0
    assert api.get("/api/redistributions/?status=nope").status_code == 400
