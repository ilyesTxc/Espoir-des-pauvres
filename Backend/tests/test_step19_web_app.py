"""Step 19: Django serves the built web application, and seed_demo can add volume data."""

import pytest
from django.core.management import call_command

from app.models import Item

ADDRESSES = ["/app/", "/app/offers/O-2026-001/", "/confirm/some-token"]


@pytest.fixture(autouse=True)
def _plain_http(settings):
    settings.SECURE_SSL_REDIRECT = False


@pytest.mark.parametrize("address", ADDRESSES)
def test_every_address_of_the_app_gets_its_index_page(client, settings, tmp_path, address):
    settings.FRONTEND_DIST = tmp_path
    (tmp_path / "index.html").write_text("<!doctype html><div id=root></div>")
    response = client.get(address)
    assert response.status_code == 200 and b"id=root" in response.content
    assert "no-store" in response["Cache-Control"]


def test_a_message_says_the_app_is_not_built(client, settings, tmp_path):
    settings.FRONTEND_DIST = tmp_path
    response = client.get("/app/")
    assert response.status_code == 503 and b"npm run build" in response.content


@pytest.mark.django_db
def test_seed_demo_adds_volume_data_and_keeps_the_references_unique(settings):
    settings.DEBUG = True
    call_command("seed_demo", items=30)
    assert Item.objects.filter(description__startswith="bulk item").count() == 30
    assert Item.generate_reference() not in set(Item.objects.values_list("pk", flat=True))
