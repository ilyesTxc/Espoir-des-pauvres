"""Administration endpoints: accounts, reference data, annual report, backup and restore."""

import pytest

from app.models import Carrier, Category, Member
from app.services.reference_data_service import KINDS
from tests.factories import (
    DEFAULT_PASSWORD,
    CarrierFactory,
    CategoryFactory,
    ItemFactory,
    MemberFactory,
)

pytestmark = pytest.mark.django_db

ACCOUNTS = "/api/administration/accounts/"
PASSWORD = "a-much-better-pass-1"


def test_the_accounts_are_paginated_without_passwords(admin_api, django_assert_max_num_queries):
    for _ in range(55):
        MemberFactory()
    with django_assert_max_num_queries(7):
        response = admin_api.get(ACCOUNTS)
    data = response.json()
    assert (data["count"], data["pages"]) == (56, 2)
    assert "password" not in response.content.decode() and "md5" not in response.content.decode()


def test_create_change_deactivate_and_reactivate(admin_api):
    response = admin_api.post(
        ACCOUNTS, {"username": "amal", "full_name": "Amal", "password": PASSWORD}
    )
    assert response.status_code == 201 and PASSWORD not in response.content.decode()
    pk = response.json()["id"]
    assert response.json()["is_admin"] is False
    taken = admin_api.post(
        ACCOUNTS, {"username": "amal", "full_name": "Amal", "password": PASSWORD}
    )
    assert taken.status_code == 400 and "username" in taken.json()["fields"]
    changed = admin_api.put(f"{ACCOUNTS}{pk}/", {"full_name": "Amal B", "is_admin": True})
    assert changed.json()["is_admin"] is True
    assert admin_api.post(f"{ACCOUNTS}{pk}/deactivate/").json()["is_active"] is False
    assert admin_api.post(f"{ACCOUNTS}{pk}/reactivate/").json()["is_active"] is True
    assert admin_api.get(f"{ACCOUNTS}999999/").status_code == 404


def test_the_last_administrator_keeps_the_role(admin_api, admin):
    response = admin_api.put(f"{ACCOUNTS}{admin.pk}/", {"full_name": "Boss", "is_admin": False})
    assert response.status_code == 400 and "is_admin" in response.json()["fields"]


def test_set_a_password(admin_api, admin):
    member = MemberFactory()
    url = f"{ACCOUNTS}{member.pk}/password/"
    weak = admin_api.post(url, {"password": "1", "password_again": "1"})
    assert weak.status_code == 400 and "password" in weak.json()["fields"]
    response = admin_api.post(url, {"password": PASSWORD, "password_again": PASSWORD})
    assert response.json()["logged_out"] is False
    member.refresh_from_db()
    assert member.check_password(PASSWORD)
    own = admin_api.post(
        f"{ACCOUNTS}{admin.pk}/password/",
        {"password": PASSWORD, "password_again": PASSWORD},
    )
    assert own.json()["logged_out"] is True
    assert admin_api.get("/api/me/").status_code == 401


def test_the_kinds_of_reference_data(admin_api):
    kinds = admin_api.get("/api/administration/reference/").json()["kinds"]
    assert [k["key"] for k in kinds] == list(KINDS)


@pytest.mark.parametrize("kind", list(KINDS))
def test_every_list_has_its_fields_and_takes_few_queries(
    admin_api, kind, django_assert_max_num_queries
):
    for _ in range(3):
        CategoryFactory()
        CarrierFactory()
    with django_assert_max_num_queries(7):
        data = admin_api.get(f"/api/administration/reference/{kind}/").json()
    assert data["fields"] and "results" in data


def test_create_change_and_delete_an_element(admin_api):
    url = "/api/administration/reference/carriers/"
    data = {"name": "Ali", "phone": "20", "email": "ali@example.tn"}
    created = admin_api.post(url, data)
    assert created.status_code == 201, created.json()
    one = f"{url}{created.json()['id']}/"
    assert admin_api.get(one).json()["values"]["name"] == "Ali"
    assert admin_api.put(one, data | {"name": "Ali B"}).json()["label"] == "Ali B"
    assert admin_api.put(one, data | {"email": "nope"}).status_code == 400
    assert admin_api.delete(one).json()["message"] == 'Carrier "Ali B" deleted.'
    assert not Carrier.objects.exists()
    assert admin_api.get(one).status_code == 404
    assert admin_api.get("/api/administration/reference/planets/").status_code == 404


def test_a_used_element_is_not_deleted(admin_api):
    category = ItemFactory().category
    url = f"/api/administration/reference/categories/{category.pk}/"
    assert admin_api.get(url).json()["usage"]
    response = admin_api.delete(url)
    assert response.status_code == 409 and "cannot be deleted" in response.json()["error"]
    assert Category.objects.filter(pk=category.pk).exists()


def test_the_annual_report(admin_api):
    year = admin_api.get("/api/statistics/years/").json()["years"][0]
    response = admin_api.get(f"/api/administration/annual-report/?year={year}")
    assert response["Content-Type"] == "application/pdf"
    assert admin_api.get("/api/administration/annual-report/?year=1900").status_code == 400


@pytest.mark.django_db(transaction=True)
def test_back_up_download_and_restore(admin_api, admin, settings, tmp_path):
    settings.BACKUP_DIR = tmp_path
    url = "/api/administration/backups/"
    created = admin_api.post(url)
    assert created.status_code == 201, created.json()
    pk = created.json()["id"]
    assert [b["id"] for b in admin_api.get(url).json()["results"]] == [pk]
    assert admin_api.get(f"{url}{pk}/download/")["Content-Disposition"].startswith("attachment")
    CarrierFactory()
    refused = admin_api.post(f"{url}{pk}/restore/", {})
    assert refused.status_code == 400 and "confirm" in refused.json()["fields"]
    assert Carrier.objects.exists()
    response = admin_api.post(f"{url}{pk}/restore/", {"confirm": True})
    assert response.status_code == 200, response.json()
    assert not Carrier.objects.exists()
    assert admin_api.get("/api/me/").status_code == 401  # every session ended
    assert Member.objects.get(pk=admin.pk).check_password(DEFAULT_PASSWORD)


def test_a_damaged_backup_is_not_downloaded(admin_api, settings, tmp_path):
    settings.BACKUP_DIR = tmp_path
    pk = admin_api.post("/api/administration/backups/").json()["id"]
    for file in tmp_path.iterdir():
        file.write_text("broken")
    assert admin_api.get(f"/api/administration/backups/{pk}/download/").status_code == 409
    restore = admin_api.post(f"/api/administration/backups/{pk}/restore/", {"confirm": True})
    assert restore.status_code == 409
