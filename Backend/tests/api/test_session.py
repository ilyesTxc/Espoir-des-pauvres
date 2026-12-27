"""Session endpoints: CSRF, log in (lockout, 1-hour session), log out, me, password, dashboard,
lookups."""

import datetime as dt

import pytest
from django.test import Client
from freezegun import freeze_time

from tests.factories import (
    DEFAULT_PASSWORD,
    CategoryFactory,
    ItemFactory,
    MemberFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db


def credentials(username="sami", password=DEFAULT_PASSWORD):
    return {"username": username, "password": password}


@pytest.fixture
def sami():
    return MemberFactory(username="sami", full_name="Sami Ben Ali")


def test_csrf_sets_the_cookie(anonymous):
    assert anonymous.get("/api/csrf/").status_code == 200
    assert "csrftoken" in anonymous.cookies


def test_a_post_without_the_csrf_token_is_refused_with_the_error_shape(sami):
    client = Client(enforce_csrf_checks=True)
    response = client.post("/api/login/", credentials(), content_type="application/json")
    assert response.status_code == 403
    assert "security token" in response.json()["error"]
    client.get("/api/csrf/")
    response = client.post(
        "/api/login/",
        credentials(),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )
    assert response.status_code == 200


def test_log_in_and_out(anonymous, sami):
    response = anonymous.post("/api/login/", credentials())
    assert response.status_code == 200
    assert response.json() == {
        "username": "sami",
        "name": "Sami Ben Ali",
        "is_admin": False,
        "unread": 0,
    }
    assert anonymous.cookies["sessionid"]["httponly"]
    assert anonymous.get("/api/me/").status_code == 200
    assert anonymous.post("/api/logout/").status_code == 200
    assert anonymous.get("/api/me/").status_code == 401


@pytest.mark.parametrize(
    "data", [credentials(password="wrong-password"), credentials(username="nobody")]
)
def test_a_wrong_login_gives_the_one_message(anonymous, sami, data):
    response = anonymous.post("/api/login/", data)
    assert response.status_code == 401
    assert response.json()["error"] == "Invalid username or password"
    assert anonymous.get("/api/me/").status_code == 401


def test_missing_fields_are_named(anonymous):
    response = anonymous.post("/api/login/", {})
    assert response.status_code == 400
    assert set(response.json()["fields"]) == {"username", "password"}


def test_five_failures_lock_the_address(anonymous, sami):
    for _ in range(5):
        anonymous.post("/api/login/", credentials(password="wrong-password"))
    response = anonymous.post("/api/login/", credentials())
    assert response.status_code == 401
    assert response.json()["error"].startswith("Too many failed attempts.")


def test_the_session_ends_after_one_hour_without_activity(anonymous, sami):
    with freeze_time("2026-03-02 09:00:00") as now:
        anonymous.post("/api/login/", credentials())
        now.tick(dt.timedelta(minutes=59))
        assert anonymous.get("/api/me/").status_code == 200
        now.tick(dt.timedelta(minutes=61))
        assert anonymous.get("/api/me/").status_code == 401


def test_change_the_password(api, member):
    data = {
        "old_password": DEFAULT_PASSWORD,
        "new_password": "a-much-better-pass-1",
        "new_password_again": "a-much-better-pass-1",
    }
    response = api.post("/api/password/", data)
    assert response.status_code == 200
    assert api.get("/api/me/").status_code == 200  # this session stays open
    member.refresh_from_db()
    assert member.check_password("a-much-better-pass-1")
    assert "a-much-better-pass-1" not in response.content.decode()


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"old_password": "not-my-password"}, "old_password"),
        ({"new_password": "123", "new_password_again": "123"}, "new_password"),
        ({"new_password_again": "something-else-9"}, "new_password_again"),
    ],
)
def test_a_refused_password_change_names_the_field(api, change, field):
    data = {
        "old_password": DEFAULT_PASSWORD,
        "new_password": "a-much-better-pass-1",
        "new_password_again": "a-much-better-pass-1",
    }
    response = api.post("/api/password/", data | change)
    assert response.status_code == 400
    assert field in response.json()["fields"]


def test_the_dashboard_counts(api, member):
    offer = complete_offer(created_by=member)
    ItemFactory(line=offer.lines.get())
    assert api.get("/api/dashboard/").json() == {
        "offers": 1,
        "stock": 1,
        "redistributions": 0,
        "unread": 0,
    }


def test_the_lookups_take_a_fixed_number_of_queries(api, django_assert_max_num_queries):
    for _ in range(5):
        CategoryFactory()
        complete_offer()
    with django_assert_max_num_queries(13):
        data = api.get("/api/lookups/").json()
    assert set(data) == {
        "categories",
        "places",
        "carriers",
        "vehicles",
        "shops",
        "beneficiaries",
        "requesters",
        "storage_places",
        "item_statuses",
    }
    assert len(data["categories"]) == 10 and data["places"][0]["name"]
