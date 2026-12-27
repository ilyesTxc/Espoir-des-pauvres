"""Step 18b: the fixes of the performance review."""

import pytest
from django.urls import reverse

from app.services import StockService
from tests.factories import CategoryFactory, ItemFactory, MemberFactory, StorageLocationFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def member():
    return MemberFactory()


@pytest.fixture
def browser(client, member, settings):
    settings.SECURE_SSL_REDIRECT = False  # the test client speaks plain HTTP
    client.force_login(member)
    return client


# ================================ 1. no N+1 queries =======================================


def _stock(places=8, items_per_place=3):
    for _ in range(places):
        place = StorageLocationFactory()
        for _ in range(items_per_place):
            ItemFactory(current_location=place, category=CategoryFactory())


def test_the_items_of_a_place_come_with_their_category_and_place(django_assert_max_num_queries):
    _stock(places=1)
    place = ItemFactory().current_location
    with django_assert_max_num_queries(1):
        for item in place.items_in_stock():
            assert item.category.name and item.current_location.name


def test_the_stock_by_place_takes_a_fixed_number_of_queries(django_assert_max_num_queries):
    _stock()
    with django_assert_max_num_queries(2):
        for _place, items in StockService().stock_by_place():
            for item in items:
                assert item.category.name and item.current_location.name


def test_the_stock_page_takes_a_fixed_number_of_queries(browser, django_assert_max_num_queries):
    _stock()
    with django_assert_max_num_queries(10):
        assert browser.get(reverse("stock")).status_code == 200
