"""Step 19: the API answers in under 2 seconds with 10,000 items in stock (real-time tests)."""

import time

import pytest
from django.core.management import call_command
from django.test import Client

from app.models import Member

pytestmark = pytest.mark.django_db

ITEMS = 10_000


@pytest.fixture
def api(settings):
    settings.DEBUG = True
    call_command("seed_demo", items=ITEMS)
    settings.DEBUG = False
    settings.SECURE_SSL_REDIRECT = False
    client = Client()
    client.force_login(Member.objects.get(username="member"))
    return client


@pytest.mark.perf
@pytest.mark.parametrize(
    "address",
    [
        "/api/dashboard/",
        "/api/stock/",
        "/api/stock/?page=50",
        "/api/search/",
        "/api/search/?keywords=bulk&p-TOTAL_FORMS=1&p-INITIAL_FORMS=0"
        "&p-0-name=width&p-0-operator=%3E&p-0-value=1",
        "/api/offers/?status=all",
        "/api/redistributions/",
        "/api/statistics/?year=2026",
        "/api/items/REF-5000/",
        "/api/lookups/",
    ],
)
def test_answers_in_under_2_seconds(api, address):
    started = time.perf_counter()
    response = api.get(address)
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    assert elapsed < 2, f"{address}: {elapsed:.2f} s"
    print(f"{address}: {elapsed:.3f} s")
