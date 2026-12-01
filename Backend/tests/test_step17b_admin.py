"""Step 17b: the administration pages decided by the team on 2026-11-29 (docs/code-review.md).

- CR-06 reference data (administrators only): list, create, change; delete only an unused element,
  after a confirmation;
- CR-09 change an account (name, email, phone, administrator role) and set its password; the last
  administrator keeps the role;
- CR-10 the annual report of a chosen year as a PDF;
- CR-32 the 30 latest backups are kept.
"""

import datetime as dt

import pytest
from django.core.exceptions import PermissionDenied
from django.test import Client
from django.urls import reverse
from freezegun import freeze_time

import app.services.backup_service as backup_service
from app.enums import BackupKind, LocationKind, RedistributionDestination, RequesterKind
from app.exceptions import ReferenceInUse
from app.forms import ConsignmentForm, DecisionForm, LineForm
from app.models import (
    Backup,
    Beneficiary,
    Carrier,
    Category,
    ConsignmentShop,
    Member,
    Requester,
    StorageLocation,
    Vehicle,
)
from app.services import AuthService, BackupService, RedistributionService, ReferenceDataService
from app.services.reference_data_service import KINDS
from tests.factories import (
    DEFAULT_PASSWORD,
    BeneficiaryFactory,
    CarrierFactory,
    CategoryFactory,
    ConsignmentShopFactory,
    ItemFactory,
    MemberFactory,
    RequesterFactory,
    StorageLocationFactory,
    TransportFactory,
)
from tests.test_step09_web_base import HttpsClient
from tests.test_step11_pdf import text_of

pytestmark = pytest.mark.django_db
DAY = dt.date(2026, 3, 2)
NEW_PASSWORD = "Une-phrase-longue-2026"


def html(response) -> str:
    return response.content.decode()


def messages_of(response):
    return [str(m) for m in response.context["messages"]]


@pytest.fixture
def admin():
    return MemberFactory(username="admin", is_staff=True)


@pytest.fixture
def admin_client(admin):
    client = HttpsClient()
    client.force_login(admin)
    return client


@pytest.fixture
def member():
    return MemberFactory(username="sami")


@pytest.fixture
def member_client(member):
    client = HttpsClient()
    client.force_login(member)
    return client


@pytest.fixture(autouse=True)
def backup_dir(settings, tmp_path):
    settings.BACKUP_DIR = tmp_path / "backups"
    return settings.BACKUP_DIR


# ================================ every view: administrators only ============================

ADMIN_PAGES = [
    ("reference_index", {}),
    *[("reference_list", {"kind": key}) for key in KINDS],
    *[("reference_edit", {"kind": key, "pk": 1}) for key in KINDS],
    *[("reference_delete", {"kind": key, "pk": 1}) for key in KINDS],
    ("account_edit", {"pk": 1}),
    ("account_password", {"pk": 1}),
    ("annual_report", {}),
]


@pytest.mark.parametrize(("name", "kwargs"), ADMIN_PAGES)
def test_every_new_page_refuses_an_anonymous_visitor(name, kwargs):
    client = HttpsClient()
    for method in (client.get, client.post):
        response = method(reverse(name, kwargs=kwargs))
        assert response.status_code == 302
        assert response["Location"].startswith(reverse("login"))


@pytest.mark.parametrize(("name", "kwargs"), ADMIN_PAGES)
def test_every_new_page_refuses_a_member(name, kwargs, member_client):
    for method in (member_client.get, member_client.post):
        assert method(reverse(name, kwargs=kwargs)).status_code == 403


def test_a_deactivated_administrator_is_refused(admin, admin_client):
    admin.deactivate()
    assert admin_client.get(reverse("reference_index")).status_code == 302


def test_the_services_refuse_a_member(member):
    data = ReferenceDataService()
    with pytest.raises(PermissionDenied):
        data.elements(member, KINDS["carriers"])
    with pytest.raises(PermissionDenied):
        data.save(member, Carrier(name="Ali"))
    carrier = CarrierFactory()
    with pytest.raises(PermissionDenied):
        data.delete(member, KINDS["carriers"], carrier.pk)
    assert Carrier.objects.filter(pk=carrier.pk).exists()
    with pytest.raises(PermissionDenied):
        AuthService().update_member(member, member, full_name="x", is_admin=True)
    with pytest.raises(PermissionDenied):
        AuthService().set_member_password(member, member, NEW_PASSWORD)
    member.refresh_from_db()
    assert not member.is_staff


def test_the_administration_menu_links_the_new_pages(admin_client):
    page = html(admin_client.get(reverse("administration")))
    for name in ("reference_index", "annual_report"):
        assert reverse(name) in page


def test_the_forms_need_the_csrf_token(admin):
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(admin)
    response = strict.post(
        reverse("reference_list", args=["carriers"]), {"name": "Ali"}, secure=True
    )
    assert response.status_code == 403
    assert not Carrier.objects.exists()


# ===================================== CR-06 reference data ==================================

NEW = {
    "categories": ({"name": "Furniture"}, Category, {"name": "Furniture"}),
    "storage-places": (
        {"name": "Garde-meuble Nord", "address": "Ariana"},
        StorageLocation,
        {"name": "Garde-meuble Nord", "kind": LocationKind.GARDE_MEUBLE},
    ),
    "depot-ventes": (
        {"name": "Shop Medina", "phone": "71 000 000", "email": "shop@example.tn"},
        ConsignmentShop,
        {"name": "Shop Medina", "kind": LocationKind.DEPOT_VENTE},
    ),
    "carriers": (
        {"name": "Transports Ali", "phone": "22 333 444"},
        Carrier,
        {"name": "Transports Ali"},
    ),
    "vehicles": ({"plate_number": "123 TU 4567", "type": "van"}, Vehicle, {"type": "van"}),
    "beneficiaries": ({"name": "Mounir", "address": "Sfax"}, Beneficiary, {"name": "Mounir"}),
    "requesters": (
        {"name": "Croissant Rouge", "kind": RequesterKind.ORGANISATION},
        Requester,
        {"name": "Croissant Rouge"},
    ),
}


@pytest.mark.parametrize("key", list(NEW))
def test_an_administrator_creates_an_element_of_each_list(admin_client, key):
    data, model, expected = NEW[key]
    response = admin_client.post(
        reverse("reference_list", args=[key]), {"submission": f"k-{key}", **data}, follow=True
    )
    assert model.objects.filter(**expected).count() == 1
    assert any("created" in m for m in messages_of(response))
    shown = next(iter(data.values()))
    assert shown in html(admin_client.get(reverse("reference_list", args=[key])))


@pytest.mark.parametrize("key", list(NEW))
def test_each_list_page_opens(admin_client, key):
    page = html(admin_client.get(reverse("reference_list", args=[key])))
    assert KINDS[key].title in page
    assert 'name="submission"' in page


def test_an_administrator_changes_an_element(admin_client):
    carrier = CarrierFactory(name="Ali")
    url = reverse("reference_edit", args=["carriers", carrier.pk])
    assert "Ali" in html(admin_client.get(url))
    admin_client.post(url, {"name": "Transports Ali", "phone": "", "email": ""})
    carrier.refresh_from_db()
    assert carrier.name == "Transports Ali"


def test_a_wrong_element_is_shown_with_its_errors_and_not_saved(admin_client):
    response = admin_client.post(reverse("reference_list", args=["carriers"]), {"name": ""})
    assert response.status_code == 200
    assert response.context["form"].errors["name"]
    assert not Carrier.objects.exists()
    response = admin_client.post(
        reverse("reference_list", args=["carriers"]), {"name": "A", "email": "x"}
    )
    assert response.context["form"].errors["email"]
    assert not Carrier.objects.exists()


def test_a_plate_number_is_unique(admin_client):
    Vehicle.objects.create(plate_number="123 TU 4567")
    response = admin_client.post(
        reverse("reference_list", args=["vehicles"]), {"plate_number": "123 TU 4567"}
    )
    assert response.context["form"].errors["plate_number"]
    assert Vehicle.objects.count() == 1


def test_categories_with_subcategories(admin_client):
    furniture = CategoryFactory(name="Furniture")
    admin_client.post(
        reverse("reference_list", args=["categories"]), {"name": "Chairs", "parent": furniture.pk}
    )
    chairs = Category.objects.get(name="Chairs")
    assert chairs.parent == furniture
    assert "Furniture &gt; Chairs" in html(
        admin_client.get(reverse("reference_list", args=["categories"]))
    )


def test_a_category_cannot_be_under_its_own_subcategory(admin_client):
    furniture = CategoryFactory(name="Furniture")
    chairs = CategoryFactory(name="Chairs", parent=furniture)
    url = reverse("reference_edit", args=["categories", furniture.pk])
    response = admin_client.post(url, {"name": "Furniture", "parent": chairs.pk})
    assert "cannot be under itself" in html(response)
    furniture.refresh_from_db()
    assert furniture.parent is None


def test_a_category_is_not_offered_as_its_own_parent(admin_client):
    furniture = CategoryFactory(name="Furniture")
    response = admin_client.get(reverse("reference_edit", args=["categories", furniture.pk]))
    assert furniture not in response.context["form"].fields["parent"].queryset


def test_the_new_elements_are_offered_by_the_other_forms(admin):
    data = ReferenceDataService()
    place = data.save(admin, StorageLocation(name="Garde-meuble Sud"))
    shop = data.save(admin, ConsignmentShop(name="Shop Bab Souika"))
    category = data.save(admin, Category(name="Tables"))
    assert place in DecisionForm().fields["planned_location"].queryset
    assert shop in ConsignmentForm().fields["shop"].queryset
    assert category in LineForm().fields["category"].queryset


def test_the_storage_places_list_does_not_show_the_depot_ventes(admin_client):
    StorageLocationFactory(name="Garde-meuble Nord", kind=LocationKind.GARDE_MEUBLE)
    ConsignmentShopFactory(name="Shop Medina")
    page = html(admin_client.get(reverse("reference_list", args=["storage-places"])))
    assert "Garde-meuble Nord" in page
    assert "Shop Medina" not in page


def test_an_unknown_list_or_element_is_a_404(admin_client):
    assert admin_client.get(reverse("reference_list", args=["planets"])).status_code == 404
    assert admin_client.get(reverse("reference_edit", args=["carriers", 999])).status_code == 404
    shop = ConsignmentShopFactory()
    # a dépôt-vente is not a storage place of the garde-meuble list
    assert (
        admin_client.get(reverse("reference_edit", args=["storage-places", shop.pk])).status_code
        == 404
    )


def test_an_unused_element_is_deleted_after_a_confirmation(admin_client):
    carrier = CarrierFactory(name="Ali")
    url = reverse("reference_delete", args=["carriers", carrier.pk])
    page = html(admin_client.get(url))
    assert "is not used" in page
    assert Carrier.objects.filter(pk=carrier.pk).exists()  # the GET deletes nothing
    response = admin_client.post(url, {"submission": "del-1"}, follow=True)
    assert not Carrier.objects.filter(pk=carrier.pk).exists()
    assert any("deleted" in m for m in messages_of(response))


def used_elements():
    """One used element of each list, with what uses it."""
    item = ItemFactory()
    transport = TransportFactory()
    carrier, vehicle = CarrierFactory(), Vehicle.objects.create(plate_number="999 TU 1")
    transport.add_carrier(carrier)
    transport.add_vehicle(vehicle)
    member = MemberFactory()
    gift_item = ItemFactory()
    requester, beneficiary = RequesterFactory(), BeneficiaryFactory()
    RedistributionService().record(
        member,
        gift_item.reference,
        RedistributionDestination.DIRECT_GIFT,
        {"requester": requester, "beneficiary": beneficiary, "request_date": DAY},
    )
    shop = ConsignmentShopFactory()
    shop_item = ItemFactory()
    RedistributionService().record(
        member,
        shop_item.reference,
        RedistributionDestination.DEPOT_VENTE,
        {"shop": shop, "deposit_date": DAY},
    )
    item.current_location.kind = LocationKind.GARDE_MEUBLE
    item.current_location.save()
    return {
        "categories": item.category,
        "storage-places": item.current_location,
        "depot-ventes": shop,
        "carriers": carrier,
        "vehicles": vehicle,
        "beneficiaries": beneficiary,
        "requesters": requester,
    }


@pytest.mark.parametrize("key", list(KINDS))
def test_a_used_element_cannot_be_deleted(admin_client, key):
    element = used_elements()[key]
    url = reverse("reference_delete", args=[key, element.pk])
    page = html(admin_client.get(url))
    assert "cannot be deleted: it is used by" in page
    assert 'type="submit"' not in page.split("<main")[1].split("</section>")[0]
    response = admin_client.post(url, {"submission": f"del-{key}"}, follow=True)
    assert type(element).objects.filter(pk=element.pk).exists()
    assert any("cannot be deleted: it is used by" in m for m in messages_of(response))


def test_the_usage_says_what_uses_the_element(admin):
    category = CategoryFactory(name="Chairs")
    ItemFactory(category=category)
    ItemFactory(category=category)
    CategoryFactory(name="Kitchen chairs", parent=category)
    usage = ReferenceDataService().usage(category)
    assert "2 items" in usage
    assert "1 category" in usage
    with pytest.raises(ReferenceInUse) as error:
        ReferenceDataService().delete(admin, KINDS["categories"], category.pk)
    assert '"Chairs" cannot be deleted' in str(error.value)


def test_a_form_sent_twice_creates_one_element(admin_client):
    data = {"submission": "twice", "name": "Transports Ali"}
    admin_client.post(reverse("reference_list", args=["carriers"]), data)
    second = admin_client.post(reverse("reference_list", args=["carriers"]), data, follow=True)
    assert Carrier.objects.count() == 1
    assert any("already sent" in m for m in messages_of(second))


# ======================================== CR-09 accounts =====================================


def edit(client, account, **fields):
    data = {"full_name": account.full_name, "phone": account.phone, "email": account.email}
    data.update(fields)
    if data.pop("is_admin", account.is_staff):
        data["is_admin"] = "on"
    return client.post(reverse("account_edit", args=[account.pk]), data)


def test_the_accounts_list_links_each_edit_page(admin_client, member):
    assert reverse("account_edit", args=[member.pk]) in html(
        admin_client.get(reverse("administration"))
    )


def test_an_administrator_changes_an_account(admin_client, member):
    response = edit(
        admin_client, member, full_name="Sami Trabelsi", email="sami@example.tn", phone="98 765 432"
    )
    assert response.status_code == 302
    member.refresh_from_db()
    assert (member.full_name, member.email, member.phone) == (
        "Sami Trabelsi",
        "sami@example.tn",
        "98 765 432",
    )
    assert member.username == "sami"


@pytest.mark.parametrize(
    ("fields", "field"), [({"full_name": ""}, "full_name"), ({"email": "not-an-email"}, "email")]
)
def test_a_wrong_account_change_is_refused(admin_client, member, fields, field):
    before = (member.full_name, member.email)
    response = edit(admin_client, member, **fields)
    assert response.status_code == 200
    assert response.context["form"].errors[field]
    member.refresh_from_db()
    assert (member.full_name, member.email) == before


def test_an_administrator_gives_the_administrator_role(admin_client, member, member_client):
    edit(admin_client, member, is_admin=True)
    member.refresh_from_db()
    assert member.is_admin
    assert member_client.get(reverse("administration")).status_code == 200


def test_an_administrator_removes_the_role_of_another_administrator(admin_client):
    other = MemberFactory(username="leila", is_staff=True)
    edit(admin_client, other, is_admin=False)
    other.refresh_from_db()
    assert not other.is_staff


def test_the_last_administrator_cannot_remove_their_own_role(admin_client, admin):
    response = edit(admin_client, admin, is_admin=False)
    assert response.status_code == 200
    assert "last administrator" in html(response)
    admin.refresh_from_db()
    assert admin.is_admin


def test_an_administrator_removes_their_own_role_when_another_remains(admin_client, admin):
    MemberFactory(username="leila", is_staff=True)
    edit(admin_client, admin, is_admin=False)
    admin.refresh_from_db()
    assert not admin.is_staff
    assert admin_client.get(reverse("administration")).status_code == 403


def test_a_deactivated_administrator_does_not_count_as_the_other_one(admin_client, admin):
    MemberFactory(username="old", is_staff=True, is_active=False)
    edit(admin_client, admin, is_admin=False)
    admin.refresh_from_db()
    assert admin.is_staff


def test_saving_a_member_still_never_makes_an_administrator(member):
    member.is_staff = True
    with pytest.raises(PermissionDenied):
        member.save()
    assert not Member.objects.get(pk=member.pk).is_staff


def set_password(client, account, password=NEW_PASSWORD, again=None):
    data = {"password": password, "password_again": again or password}
    return client.post(reverse("account_password", args=[account.pk]), data)


def test_an_administrator_sets_a_new_password_and_the_sessions_end(
    admin_client, member, member_client
):
    assert member_client.get(reverse("home")).status_code == 200
    response = set_password(admin_client, member)
    assert response.status_code == 302
    member.refresh_from_db()
    assert member.check_password(NEW_PASSWORD)
    assert not member.check_password(DEFAULT_PASSWORD)
    assert member_client.get(reverse("home")).status_code == 302  # their session is closed
    assert admin_client.get(reverse("administration")).status_code == 200  # not the admin's


@pytest.mark.parametrize(
    ("password", "again", "message"),
    [
        ("123", None, "too short"),
        ("password123", None, "too common"),
        (NEW_PASSWORD, "something-else-2026", "are not the same"),
    ],
)
def test_the_password_rules_apply(admin_client, member, password, again, message):
    response = set_password(admin_client, member, password, again)
    assert response.status_code == 200
    assert message in html(response)
    member.refresh_from_db()
    assert member.check_password(DEFAULT_PASSWORD)


def test_an_administrator_setting_their_own_password_logs_in_again(admin_client, admin):
    response = set_password(admin_client, admin)
    assert response["Location"] == reverse("login")
    assert admin_client.get(reverse("administration")).status_code == 302


def test_the_password_page_is_never_cached_and_never_shows_the_password(admin_client, member):
    response = set_password(admin_client, member, NEW_PASSWORD, "Xq-other-71")
    assert "no-store" in response["Cache-Control"]
    assert NEW_PASSWORD not in html(response)


# ===================================== CR-10 annual report ===================================


def test_the_annual_report_page_offers_the_years(admin_client):
    ItemFactory(entry_date=dt.date(2024, 5, 1))
    with freeze_time("2026-06-01"):
        page = html(admin_client.get(reverse("annual_report")))
    for year in ("2026", "2025", "2024"):
        assert f'value="{year}"' in page


def test_the_annual_report_pdf_of_a_chosen_year(admin_client):
    with freeze_time("2026-06-01"):
        response = admin_client.get(reverse("annual_report"), {"year": "2026"})
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == 'attachment; filename="annual-report-2026.pdf"'
    assert "no-store" in response["Cache-Control"]
    text = text_of(response.content)
    assert "Annual report 2026" in text
    assert "from 01/01/2026 to 31/12/2026" in text
    assert "Offers received and their outcome" in text
    assert "Stock evolution" in text


def test_a_year_without_data_is_refused(admin_client):
    with freeze_time("2026-06-01"):
        response = admin_client.get(reverse("annual_report"), {"year": "1990"})
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    assert response.context["form"].errors["year"]


# ===================================== CR-32 backup retention ================================


def test_the_retention_is_a_named_constant_of_30():
    assert backup_service.KEPT_BACKUPS == 30


def make_backups(admin, count, start="2026-03-01 09:00:00"):
    made = []
    for n in range(count):
        with freeze_time(dt.datetime.fromisoformat(start) + dt.timedelta(days=n)):
            made.append(BackupService().create(BackupKind.MANUAL, actor=admin))
    return made


def test_only_the_latest_backups_are_kept(admin, monkeypatch):
    monkeypatch.setattr(backup_service, "KEPT_BACKUPS", 3)
    made = make_backups(admin, 5)
    kept = list(Backup.objects.order_by("created_at"))
    assert kept == made[2:]
    assert not made[0].path.exists() and not made[1].path.exists()
    assert all(backup.path.exists() for backup in kept)


def test_the_automatic_backups_are_counted_too(admin, monkeypatch):
    monkeypatch.setattr(backup_service, "KEPT_BACKUPS", 2)
    make_backups(admin, 2)
    with freeze_time("2026-04-01 01:00:00"):
        auto = BackupService().create(BackupKind.AUTO)
    assert Backup.objects.count() == 2
    assert Backup.objects.filter(pk=auto.pk).exists()


def test_30_backups_are_kept_with_the_real_constant(admin):
    for n in range(31):  # records only: the files are not needed to count
        Backup.objects.create(
            kind=BackupKind.AUTO,
            file_path=f"old-{n}.json",
            created_at=dt.datetime(2026, 1, 1, tzinfo=dt.UTC) + dt.timedelta(days=n),
        )
    deleted = BackupService._delete_old_backups()
    assert len(deleted) == 1
    assert deleted[0].file_path == "old-0.json"
    assert Backup.objects.count() == 30


def test_restoring_the_oldest_backup_keeps_it(admin, monkeypatch):
    monkeypatch.setattr(backup_service, "KEPT_BACKUPS", 2)
    oldest, _ = make_backups(admin, 2)
    with freeze_time("2026-04-01 09:00:00"):
        BackupService().restore(admin, oldest, confirmed=True)  # its safety backup is the 3rd
    assert Backup.objects.filter(pk=oldest.pk).exists()
    assert oldest.path.exists()


def test_a_backup_file_that_cannot_be_deleted_does_not_stop_the_backup(admin, monkeypatch):
    monkeypatch.setattr(backup_service, "KEPT_BACKUPS", 1)
    first = make_backups(admin, 1)[0]
    first.path.unlink()  # already gone: nothing to delete, no error
    with freeze_time("2026-05-01 09:00:00"):
        latest = BackupService().create(BackupKind.MANUAL, actor=admin)
    assert list(Backup.objects.all()) == [latest]
