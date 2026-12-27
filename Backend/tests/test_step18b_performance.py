"""Step 18b: the fixes of the performance review."""

import ast
import datetime as dt
import os
import re
import secrets
import subprocess
import sys
import time
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.db import connection
from django.urls import reverse

from app.models import (
    GardeMeubleDeparture,
    HistoryEvent,
    Item,
    Member,
    Offer,
    Order,
    Redistribution,
)
from app.services import RedistributionService, SearchService, StockService
from app.views.pages import counts
from tests.factories import (
    BeneficiaryFactory,
    CategoryFactory,
    DonorFactory,
    ItemFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    StorageLocationFactory,
)
from tests.test_step11_pdf import text_of

pytestmark = pytest.mark.django_db
BACKEND = Path(__file__).resolve().parent.parent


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
    with django_assert_max_num_queries(12):
        assert browser.get(reverse("stock")).status_code == 200


# ================================ 2. paginated lists ======================================


def _items(count, **fields):
    """`count` items inserted in one go, numbered from REF-000001."""
    place = fields.pop("current_location", None) or StorageLocationFactory()
    category, line = CategoryFactory(), OfferLineFactory()
    Item.objects.bulk_create(
        [
            Item(
                reference=f"REF-{n:06d}",
                category=category,
                description=f"kitchen chair {n}",
                properties={"width": n % 300},
                current_location=place,
                line=line,
                **fields,
            )
            for n in range(1, count + 1)
        ],
        batch_size=2000,
    )


def _rows(response):
    return response.content.decode().count("<tr><td>")


@pytest.mark.parametrize("query", ["keywords=", "p-TOTAL_FORMS=1&p-INITIAL_FORMS=0&p-0-name=width"
                                   "&p-0-operator=%3E%3D&p-0-value=0"])  # fmt: skip
def test_the_search_page_shows_50_rows_a_page(browser, query):
    _items(120)
    first = browser.get(f"{reverse('search')}?{query}")
    last = browser.get(f"{reverse('search')}?{query}&page=3")
    assert [_rows(first), _rows(last)] == [50, 20]
    assert [i.reference for i in last.context["results"]][0] == "REF-000101"
    html = first.content.decode()
    assert "(120)" in html and "page=2" in html and "Page 1 of 3" in html


def test_the_stock_page_shows_50_items_a_page_over_the_places(browser):
    north, south, empty = (StorageLocationFactory(name=n) for n in ("A north", "B south", "C"))
    _items(60, current_location=north)
    ItemFactory(current_location=south, description="the last one")
    first = browser.get(reverse("stock"))
    second = browser.get(reverse("stock") + "?page=2")
    assert [_rows(first), _rows(second)] == [50, 11]
    one, two = first.content.decode(), second.content.decode()
    assert "60 items" in one and "60 items" in two  # the whole place, not only the page
    assert f'id="place-{south.pk}"' not in one and f'id="place-{empty.pk}"' not in one
    assert f'id="place-{south.pk}"' in two and f'id="place-{empty.pk}"' in two
    assert f'href="?page=2#place-{south.pk}"' in one  # the menu lists every place


def test_an_empty_stock_still_shows_every_place(browser):
    place = StorageLocationFactory()
    assert f'id="place-{place.pk}"' in browser.get(reverse("stock")).content.decode()


def test_the_offers_list_shows_50_rows_a_page(browser):
    for _ in range(51):
        OfferFactory()
    first = browser.get(reverse("offers"))
    second = browser.get(reverse("offers") + "?page=2")
    assert [len(first.context["offers"]), len(second.context["offers"])] == [50, 1]
    assert "51 offers" in first.content.decode()


def test_the_redistributions_list_shows_50_rows_a_page_in_the_same_order(browser):
    collector = BeneficiaryFactory()
    for n in range(51):
        GardeMeubleDeparture.objects.create(
            created_by=MemberFactory(),
            item=ItemFactory(),
            deposit_date=dt.date(2026, 3, 1),
            collector=collector,
            status="DONE" if n % 2 else "AWAITING_CONFIRMATION",
        )
    pages = [browser.get(reverse("redistributions") + f"?page={n}") for n in (1, 2)]
    shown = [r.pk for page in pages for r, _ in page.context["rows"]]
    assert len(pages[0].context["rows"]) == 50
    assert shown == [r.pk for r in RedistributionService().to_follow()]


@pytest.mark.perf
def test_every_list_answers_in_under_2_seconds_with_50000_items(browser, member):
    _items(50_000)
    donor = DonorFactory()
    for _ in range(300):
        OfferFactory(donor=donor, created_by=member)
    collector = BeneficiaryFactory()
    for item in Item.objects.order_by("reference")[:300]:
        GardeMeubleDeparture.objects.create(
            created_by=member, item=item, deposit_date=dt.date(2026, 3, 1), collector=collector
        )
    prop = "p-TOTAL_FORMS=1&p-INITIAL_FORMS=0&p-0-name=width&p-0-operator=%3E&p-0-value=150"
    for url in (
        reverse("search") + "?" + prop,
        reverse("stock"),
        reverse("search") + "?keywords=",
        reverse("offers") + "?status=all",
        reverse("redistributions"),
    ):
        start = time.perf_counter()
        response = browser.get(url)
        seconds = time.perf_counter() - start
        assert response.status_code == 200
        assert seconds < 2, f"{url} took {seconds:.2f} s"
        assert len(response.content) < 100_000, url


# ============================== 3. search by property =====================================


def test_a_property_search_builds_only_the_items_of_the_page(browser, monkeypatch):
    _items(300)
    built = []
    from_db = Item.from_db.__func__
    monkeypatch.setattr(
        Item,
        "from_db",
        classmethod(lambda cls, *a, **kw: built.append(1) or from_db(cls, *a, **kw)),
    )
    results = SearchService().search({"properties": [("width", ">", 100)]})
    assert len(results) == 199 and not built  # counted from the properties alone
    assert [i.reference for i in results[50:100]] == [f"REF-{n:06d}" for n in range(151, 201)]
    assert len(built) == 50


def test_a_property_search_with_more_results_than_sql_variables_can_be_read_whole():
    _items(40_000)
    results = SearchService().search({"properties": [("width", ">=", 0)]})
    assert len(list(results)) == 40_000


# ============================= 4. references in number order ==============================


def test_references_past_9999_stay_in_number_order(browser):
    place, category, line = StorageLocationFactory(), CategoryFactory(), OfferLineFactory()
    for reference in ("REF-10000", "REF-9999"):
        ItemFactory(reference=reference, category=category, current_location=place, line=line)
    wanted = ["REF-9999", "REF-10000"]

    def shown(response):
        return re.findall(r">(REF-\d+)</a>", response.content.decode())

    assert [i.reference for i in place.items_in_stock()] == wanted
    assert [i.reference for i in StockService().stock_by_place()[0][1]] == wanted
    assert shown(browser.get(reverse("stock"))) == wanted
    assert shown(browser.get(reverse("search") + "?keywords=")) == wanted
    offer_page = browser.get(reverse("offer_detail", args=[line.offer.reference]))
    assert [i.reference for i in offer_page.context["items"]] == wanted


@pytest.mark.parametrize(
    "sheet", ["offer_tracking_pdf", "offer_referencing_pdf", "offer_items_pdf"]
)
def test_the_printed_sheets_list_references_in_number_order(browser, sheet):
    line = OfferLineFactory()
    for reference in ("REF-10000", "REF-9999"):
        ItemFactory(reference=reference, line=line)
    text = text_of(browser.get(reverse(sheet, args=[line.offer.reference])).content)
    assert text.index("REF-9999") < text.index("REF-10000")


# ===================================== 5. indexes =========================================


@pytest.mark.parametrize(
    ("model", "columns"),
    [
        (Item, ["status"]),
        (Item, ["current_location_id", "status"]),
        (Offer, ["status"]),
        (Redistribution, ["status"]),
        (Order, ["expires_at"]),  # the status of an offer and its expiry are in two tables
        (HistoryEvent, ["event_type", "date_time"]),
    ],
)
def test_the_filtered_columns_are_indexed(model, columns):
    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, model._meta.db_table)
    assert columns in [c["columns"] for c in constraints.values() if c["index"]]


# ================================ 6. repository hygiene ===================================


def test_the_built_front_end_and_its_packages_are_ignored():
    lines = (BACKEND.parent / ".gitignore").read_text().splitlines()
    assert "node_modules/" in lines and "Frontend/dist/" in lines


@pytest.mark.parametrize(
    ("variable", "password"), [(None, "demo-password-1"), ("another-pass-42", "another-pass-42")]
)
def test_the_demo_password_comes_from_the_environment(settings, monkeypatch, variable, password):
    settings.DEBUG = True  # seed_demo refuses to run without
    if variable:
        monkeypatch.setenv("DEMO_PASSWORD", variable)
    else:
        monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    call_command("seed_demo", verbosity=0, stdout=StringIO())
    for username in ("admin", "member"):
        assert Member.objects.get(username=username).check_password(password)


def test_bandit_finds_nothing():
    command = [sys.executable, "-m", "bandit", "-q", "-r", "app", "config", "manage.py"]
    result = subprocess.run(command, cwd=BACKEND, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


# ================================ 7. production settings ==================================

PRODUCTION_VARIABLES = ("DEBUG=0", "SECRET_KEY=", "ALLOWED_HOSTS=")


def test_check_deploy_passes_with_the_settings_from_the_environment():
    environment = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings",
        "DEBUG": "0",
        "SECRET_KEY": secrets.token_urlsafe(50),
        "ALLOWED_HOSTS": "espoir.example.tn",
        "SECURE_HSTS_SECONDS": "",  # the default, whatever the .env of this machine says
    }
    command = [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"]
    result = subprocess.run(command, cwd=BACKEND, env=environment, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("document", ["../README.md", ".env.example"])
def test_the_production_variables_are_documented(document):
    text = (BACKEND / document).read_text()
    block = text[text.index("Production variables") :][:900]
    for variable in PRODUCTION_VARIABLES:
        assert variable in block
    assert "check --deploy" in block


# ============================ home page: count in the database ============================


def test_the_home_page_counts_the_waiting_redistributions_in_the_database(
    member, monkeypatch, django_assert_max_num_queries
):
    collector = BeneficiaryFactory()
    for status in ("AWAITING_CONFIRMATION", "AWAITING_CONFIRMATION", "DONE"):
        GardeMeubleDeparture.objects.create(
            created_by=member,
            item=ItemFactory(),
            deposit_date=dt.date(2026, 3, 1),
            collector=collector,
            status=status,
        )
    # Without a destination: not in the list of the redistributions, so not counted either.
    Redistribution.objects.create(created_by=member, item=ItemFactory())

    def load_everything(self):
        raise AssertionError("the home page must not load the redistributions")

    monkeypatch.setattr(RedistributionService, "to_follow", load_everything)
    with django_assert_max_num_queries(3):
        assert counts()["redistributions"] == 2


# ================================ one stock PDF per place =================================


def test_every_place_of_the_stock_page_has_its_print_button(browser):
    places = [StorageLocationFactory(), StorageLocationFactory()]
    ItemFactory(current_location=places[0])
    html = browser.get(reverse("stock")).content.decode()
    for place in places:  # an empty place too
        assert f'href="{reverse("stock_place_pdf", args=[place.pk])}"' in html
    assert f'href="{reverse("stock_pdf")}"' in html  # the whole stock stays


def test_the_pdf_of_a_place_lists_only_its_present_items(browser):
    north, south = StorageLocationFactory(name="North"), StorageLocationFactory(name="South")
    category = CategoryFactory()
    for reference in ("REF-10000", "REF-9999"):
        ItemFactory(reference=reference, category=category, current_location=north)
    ItemFactory(reference="REF-0001", current_location=south)
    ItemFactory(reference="REF-0002", current_location=north, status="LEFT")
    response = browser.get(reverse("stock_place_pdf", args=[north.pk]))
    assert response["Content-Type"] == "application/pdf"
    assert f'filename="stock-place-{north.pk}.pdf"' in response["Content-Disposition"]
    text = text_of(response.content)
    assert "North" in text and "South" not in text
    assert "REF-0001" not in text and "REF-0002" not in text
    assert text.index("REF-9999") < text.index("REF-10000")


def test_the_pdf_of_a_place_is_for_members_and_known_places(browser, client):
    assert browser.get(reverse("stock_place_pdf", args=[999_999])).status_code == 404
    client.logout()
    place = StorageLocationFactory()
    response = client.get(reverse("stock_place_pdf", args=[place.pk]))
    assert response.status_code == 302 and reverse("login") in response.url


# ============================ the real-time tests run apart ===============================


def test_every_real_time_test_is_marked_perf():
    unmarked = []
    for path in sorted((BACKEND / "tests").glob("test_*.py")):
        for node in ast.parse(path.read_text()).body:
            if not isinstance(node, ast.FunctionDef) or not node.name.startswith("test_"):
                continue
            timed = any(getattr(n, "attr", "") == "perf_counter" for n in ast.walk(node))
            marked = any("perf" in ast.unparse(d).split(".") for d in node.decorator_list)
            if timed and not marked:
                unmarked.append(f"{path.name}::{node.name}")
    assert unmarked == []


def test_the_perf_tests_are_left_out_of_the_default_run_and_have_their_own_ci_job():
    config = (BACKEND / "pytest.ini").read_text()
    assert '-m "not perf"' in config and "perf:" in config
    workflow = (BACKEND.parent / ".github/workflows/ci.yml").read_text()
    job = workflow.split("\n  backend-perf:\n")[1]
    job = re.split(r"\n  [a-z-]+:\n", job)[0]
    assert "continue-on-error: true" in job and "pytest -m perf" in job


# ============================== HTTPS ended by a proxy (option) ===========================


@pytest.mark.parametrize(
    ("value", "header"), [("", None), ("0", None), ("1", ("HTTP_X_FORWARDED_PROTO", "https"))]
)
def test_the_proxy_header_is_trusted_only_when_asked(value, header):
    environment = {
        **os.environ,
        "DEBUG": "0",
        "SECRET_KEY": secrets.token_urlsafe(50),
        "SECURE_PROXY_SSL_HEADER": value,
    }
    code = "from config import settings; print(getattr(settings, 'SECURE_PROXY_SSL_HEADER', None))"
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND, env=environment, capture_output=True, text=True
    )
    assert result.stdout.strip() == str(header), result.stderr
    assert "SECURE_PROXY_SSL_HEADER" in (BACKEND / ".env.example").read_text()
