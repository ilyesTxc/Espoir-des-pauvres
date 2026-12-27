"""Statistics and notification endpoints."""

import pytest

from app.enums import NotificationKind
from app.models import Notification
from tests.factories import MemberFactory, NotificationFactory, complete_offer

pytestmark = pytest.mark.django_db


def test_the_years_and_the_parts(api):
    data = api.get("/api/statistics/years/").json()
    assert data["years"] and data["parts"][0] == {
        "key": "offers",
        "title": "Offers received and their outcome",
    }


def test_the_statistics_of_a_year(api, member):
    complete_offer(created_by=member)
    data = api.get("/api/statistics/?year=2026").json()
    assert data["year"] == 2026
    assert [s["key"] for s in data["sections"]] == [
        "offers",
        "categories",
        "people",
        "items",
        "outflows",
        "stock",
        "evolution",
    ]
    assert data["sections"][0]["bars"][0] == {"label": "Received", "value": 1}
    assert api.get("/api/statistics/?year=1900").status_code == 400


def test_the_statistics_pdf(api):
    year = api.get("/api/statistics/years/").json()["years"][0]
    response = api.get(f"/api/statistics/pdf/?year={year}&sent=1&parts=offers")
    assert response["Content-Type"] == "application/pdf"
    assert api.get("/api/statistics/pdf/").status_code == 400


def test_notifications_are_the_members_own_and_paginated(
    api, member, django_assert_max_num_queries
):
    for _ in range(55):
        NotificationFactory(recipient=member)
    NotificationFactory(recipient=MemberFactory())
    offer = complete_offer(created_by=member)
    offer.donor.email = ""
    offer.donor.save()
    offer.accept(member)  # the donor has no email: the link goes to the panel
    with django_assert_max_num_queries(10):
        data = api.get("/api/notifications/").json()
    assert (data["count"], data["pages"], data["unread"]) == (56, 2, 56)
    assert [p["party"] for p in data["pending"]] == [offer.donor.name]
    assert data["pending"][0]["link"].endswith(
        offer.current_confirmations().get(party_type="DONOR").token
    )


def test_mark_one_or_all_as_read(api, member):
    mine = NotificationFactory(recipient=member, kind=NotificationKind.REFUSAL)
    NotificationFactory(recipient=member)
    other = NotificationFactory(recipient=MemberFactory())
    assert api.post(f"/api/notifications/{mine.pk}/read/").json() == {"unread": 1}
    assert api.post(f"/api/notifications/{other.pk}/read/").status_code == 404
    assert api.post("/api/notifications/read/").json() == {"unread": 0}
    assert Notification.objects.get(pk=other.pk).read_at is None
