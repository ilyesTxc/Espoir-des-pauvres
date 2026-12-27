"""The two counts of the home page: public, read only, cached, and nothing about a person."""

import datetime as dt

import pytest
from django.core.cache import cache
from django.utils import timezone

from app.enums import ItemStatus
from tests.factories import DonorFactory, ItemFactory, OfferFactory
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

URL = "/api/public/figures/"
YEAR = dt.date.today().year


@pytest.fixture(autouse=True)
def empty_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def visitor():
    return HttpsClient()


def test_anyone_reads_the_counts_of_the_current_year(visitor):
    assert visitor.get(URL).json() == {"year": YEAR, "offers": 0, "redistributed": 0}
    cache.clear()
    gone = ItemFactory(status=ItemStatus.LEFT)  # comes with its own offer
    gone.historyevent_set.create(event_type="LEFT", description="Left", date_time=timezone.now())
    OfferFactory(reception_date=dt.date(YEAR - 1, 5, 1))  # another year: not counted
    before = visitor.get(URL).json()
    assert before == {"year": YEAR, "offers": 1, "redistributed": 1}


def test_it_is_read_only(visitor):
    for method in ("post", "put", "delete"):
        assert getattr(visitor, method)(URL).status_code == 405


def test_the_counts_are_kept_ten_minutes(visitor, django_assert_max_num_queries):
    OfferFactory()
    with django_assert_max_num_queries(40):  # three a month for the departures: fixed
        first = visitor.get(URL).json()
    OfferFactory()
    with django_assert_max_num_queries(0):
        assert visitor.get(URL).json() == first
    cache.clear()  # as after the ten minutes
    assert visitor.get(URL).json()["offers"] == first["offers"] + 1


def test_nothing_personal_is_given(visitor):
    donor = DonorFactory(name="Zohra Secret", phone="99 888 777", email="zohra@example.tn")
    offer = OfferFactory(donor=donor)
    response = visitor.get(URL)
    assert set(response.json()) == {"year", "offers", "redistributed"}
    assert all(type(value) is int for value in response.json().values())
    text = response.content.decode()
    for secret in (
        donor.name,
        donor.phone,
        donor.email,
        offer.reference,
        offer.created_by.username,
    ):
        assert secret not in text
    assert "sessionid" not in response.cookies
