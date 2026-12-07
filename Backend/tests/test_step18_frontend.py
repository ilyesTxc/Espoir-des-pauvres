"""Step 18: the redesign of the user interface. Same pages and rules; these tests cover what the
design adds: the status badges, the menu, the home figures and the rules of the templates."""

import re
from pathlib import Path

import pytest
from django.template import Context, Template
from django.urls import reverse

from app import labels
from app.enums import (
    ConfirmationStatus,
    ItemStatus,
    OfferDecision,
    OfferStatus,
    RedistributionStatus,
)
from app.services import OfferService
from app.templatetags.ui import chart, section_of
from app.views.pages import counts
from tests.factories import (
    ItemFactory,
    MemberFactory,
    StorageLocationFactory,
    complete_offer,
)
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

TEMPLATES = Path(__file__).resolve().parent.parent / "app" / "templates"
TONES = {"success", "warning", "danger", "info", "accent", "neutral"}


def html(response) -> str:
    return response.content.decode()


@pytest.fixture
def member():
    return MemberFactory(username="sami")


@pytest.fixture
def browser(member):
    client = HttpsClient()
    client.force_login(member)
    return client


@pytest.fixture
def admin_browser():
    client = HttpsClient()
    client.force_login(MemberFactory(username="boss", is_staff=True))
    return client


# ===================================== status badges ==========================================


@pytest.mark.parametrize(
    "kind, enum",
    [
        ("offer", OfferStatus),
        ("item", ItemStatus),
        ("confirmation", ConfirmationStatus),
        ("redistribution", RedistributionStatus),
    ],
)
def test_every_status_has_one_tone_of_the_design_system(kind, enum):
    assert set(labels.TONES[kind]) == set(enum.values)
    assert set(labels.TONES[kind].values()) <= TONES


def test_the_badge_shows_the_label_with_the_colour_of_the_status():
    page = Template('{% load ui %}{% status value "offer" %}').render(
        Context({"value": OfferStatus.REFUSED})
    )
    assert page == '<span class="status status-danger">Refused</span>'


def test_an_unknown_status_is_a_neutral_badge_with_its_value():
    page = Template('{% load ui %}{% status value "offer" %}').render(Context({"value": "ODD<b>"}))
    assert page == '<span class="status status-neutral">ODD&lt;b&gt;</span>'  # escaped


# ======================================== the menu ============================================


@pytest.mark.parametrize(
    "url_name, section",
    [
        ("home", "home"),
        ("offers", "offers"),
        ("offer_detail", "offers"),
        ("offer_items_pdf", "offers"),
        ("stock", "stock"),
        ("item_detail", "stock"),
        ("search", "search"),
        ("redistributions", "redistributions"),
        ("redistribution_new", "redistributions"),
        ("shuttle_sheet_pdf", "redistributions"),
        ("statistics", "statistics"),
        ("notifications", "notifications"),
        ("administration", "administration"),
        ("account_edit", "administration"),
        ("reference_list", "administration"),
        ("annual_report", "administration"),
        ("backup_restore", "administration"),
        ("password", ""),
        ("login", ""),
        (None, ""),
    ],
)
def test_each_page_belongs_to_its_module_of_the_menu(url_name, section):
    assert section_of(url_name) == section


def test_the_current_module_is_marked_in_the_menu(browser):
    page = html(browser.get(reverse("stock")))
    assert f'<a href="{reverse("stock")}" aria-current="page">' in page
    assert page.count('aria-current="page"') == 1


def test_the_menu_collapses_without_javascript_on_small_screens(browser):
    page = html(browser.get(reverse("home")))
    assert '<details class="menu-toggle"><summary>Menu</summary></details>' in page
    assert '<nav class="sidebar" aria-label="Main menu">' in page
    assert "<script" not in page


def test_the_page_has_the_landmarks_and_one_title(browser):
    page = html(browser.get(reverse("home")))
    for landmark in ("<header", "<nav", '<main id="content"'):
        assert landmark in page
    assert page.count("<h1") == 1
    assert 'href="#content"' in page  # skip link


def test_the_name_and_the_log_out_button_stay_in_the_top_bar(browser, member):
    page = html(browser.get(reverse("home")))
    top = page[page.index('<header class="topbar">') : page.index("</header>")]
    assert member.full_name in top
    assert "Log out" in top


# ===================================== the home page ==========================================


def test_the_home_figures_come_from_the_services(member):
    offer = complete_offer(created_by=member)
    ItemFactory(line=offer.lines.get())
    ItemFactory(line=offer.lines.get())
    assert counts() == {"offers": 1, "stock": 2, "redistributions": 0}


def test_the_home_page_shows_the_figures_on_the_tiles(browser, member):
    complete_offer(created_by=member)
    page = html(browser.get(reverse("home")))
    assert "<b>1</b> to process" in page
    assert "<b>0</b> items present" in page
    assert "<b>0</b> awaiting confirmation" in page
    assert "<b>0</b> unread" in page


def test_a_member_sees_no_administration_tile(browser):
    assert "Administration" not in html(browser.get(reverse("home")))


def test_an_administrator_sees_the_administration_tile(admin_browser):
    page = html(admin_browser.get(reverse("home")))
    assert 'class="tile administration"' in page


# ================================== rules of the templates ====================================


def all_templates():
    return sorted(TEMPLATES.rglob("*.html"))


@pytest.mark.parametrize("path", all_templates(), ids=lambda p: str(p.relative_to(TEMPLATES)))
def test_the_templates_keep_the_security_rules(path):
    text = path.read_text()
    assert "|safe" not in text
    assert 'style="' not in text  # every style is in style.css
    assert "{% autoescape off" not in text
    for form in re.findall(r"<form[^>]*>", text):
        if 'method="post"' in form:
            end = text.index("</form>", text.index(form))
            assert "{% csrf_token %}" in text[text.index(form) : end], form


@pytest.mark.parametrize("path", all_templates(), ids=lambda p: str(p.relative_to(TEMPLATES)))
def test_the_pages_extend_the_base_template(path):
    text = path.read_text()
    if path.name.startswith("_") or path.parent.name == "includes" or path.name == "base.html":
        return
    assert text.startswith('{% extends "base.html" %}')


def test_the_stylesheet_is_one_file_with_the_design_tokens():
    css = (TEMPLATES.parent / "static" / "app" / "style.css").read_text()
    for token in ("--c-primary", "--c-success", "--c-warning", "--c-danger", "--c-info", "--s6"):
        assert token in css
    assert "@media print" in css
    assert "@import" not in css and "url(http" not in css  # no external font or file


# ======================================== offers ==============================================


def test_the_offers_list_shows_the_status_as_a_badge(browser, member):
    offer = complete_offer(created_by=member)
    page = html(browser.get(reverse("offers")))
    assert '<span class="status status-info">In progress</span>' in page
    assert offer.reference in page


def test_an_empty_offers_list_offers_the_next_action(browser):
    page = html(browser.get(reverse("offers")))
    assert 'class="empty"' in page
    assert reverse("offer_new") in page


def test_the_new_offer_shows_every_line_row_without_javascript(browser):
    page = html(browser.get(reverse("offer_new")))
    assert page.count("data-line>") == 5  # the script only hides the empty ones
    assert '<script src="/static/app/lines.js" defer></script>' in page
    assert 'id="add-line" hidden' in page  # the button appears with the script only


def test_the_offer_sheet_groups_the_documents_and_shows_the_confirmations(browser, member):
    offer = complete_offer(created_by=member)
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    page = html(browser.get(reverse("offer_detail", args=[offer.reference])))
    group = page[
        page.index('aria-label="Documents to print"') : page.index(
            "</div>", page.index('aria-label="Documents to print"')
        )
    ]
    assert reverse("offer_tracking_pdf", args=[offer.reference]) in group
    assert reverse("offer_reception_pdf", args=[offer.reference]) in group
    assert '<span class="status status-warning">Pending</span>' in page
    assert '<span class="status status-warning">Awaiting confirmation</span>' in page


# ========================================= stock ==============================================


def test_the_item_history_is_a_timeline_with_date_event_and_who(browser, member):
    item = ItemFactory()
    item.move_to(StorageLocationFactory(name="Garde-meuble Sud"), member)
    page = html(browser.get(reverse("item_detail", args=[item.reference])))
    timeline = page[page.index('<ol class="timeline">') : page.index("</ol>")]
    assert "<time datetime=" in timeline
    assert '<span class="event">Change of place</span>' in timeline
    assert f"By {member}" in timeline
    assert '<span class="status status-success">In stock</span>' in page


def test_the_stock_lists_each_place_with_a_link_to_it(browser):
    item = ItemFactory()
    page = html(browser.get(reverse("stock")))
    place = item.current_location
    assert f'href="#place-{place.pk}"' in page
    assert f'id="place-{place.pk}"' in page
    assert '<span class="status status-success">In stock</span>' in page


# ========================================= search =============================================


def test_no_result_shows_the_message_and_a_next_action(browser):
    page = html(browser.get(reverse("search"), {"keywords": "nothing like this"}))
    assert "No item found" in page
    assert f'href="{reverse("search")}?keywords="' in page


def test_the_properties_open_only_when_one_is_used(browser):
    closed = html(browser.get(reverse("search"), {"keywords": "chair"}))
    assert '<details class="properties">' in closed
    used = {
        "keywords": "",
        "p-TOTAL_FORMS": "3",
        "p-INITIAL_FORMS": "0",
        "p-0-name": "width",
        "p-0-operator": ">",
        "p-0-value": "1",
        "p-1-operator": "=",
        "p-2-operator": "=",
    }
    page = html(browser.get(reverse("search"), used))
    assert '<details class="properties" open>' in page


# ===================================== redistributions ========================================


def test_the_four_destinations_are_four_cards(browser):
    item = ItemFactory()
    page = html(browser.get(reverse("redistribution_new", args=[item.reference])))
    assert page.count('class="tile destination') == 4
    for destination in ("GARDE_MEUBLE", "BIANNUAL_SALE", "DEPOT_VENTE", "DIRECT_GIFT"):
        assert f'href="?destination={destination}"' in page


def test_an_empty_redistributions_list_offers_the_next_action(browser):
    page = html(browser.get(reverse("redistributions")))
    assert "No redistribution." in page
    assert 'class="empty"' in page


# ======================================= statistics ===========================================


def test_a_chart_has_one_bar_per_row_and_leaves_out_the_total():
    rows = [["Chairs", 3], ["Tables", 6], ["Total", 9]]
    assert chart(rows) == [("Chairs", 3, 6), ("Tables", 6, 6)]


def test_a_chart_ignores_the_rows_without_a_number_and_never_divides_by_zero():
    assert chart([["Estimated", "12.000 DT"], ["Ratio", "33 %"]]) == []
    assert chart([["A", 0], ["B", 0]]) == [("A", 0, 1), ("B", 0, 1)]


def test_the_statistics_page_has_the_print_export_button(browser):
    page = html(browser.get(reverse("statistics")))
    assert "Print / Export" in page
    assert f'href="{reverse("statistics_pdf")}?year=' in page
    assert 'class="table stats"' in page


# ============================== notifications and administration =============================


def test_the_administration_tabs_mark_the_current_one(admin_browser):
    page = html(admin_browser.get(reverse("reference_list", args=["carriers"])))
    assert "<h1>Administration</h1>" in page
    assert f'<a href="{reverse("reference_index")}" aria-current="page">Reference data</a>' in page
    assert page.count('aria-current="page"') == 2  # the menu and the tab


def test_without_notice_there_is_nothing_to_mark_as_read(browser):
    page = html(browser.get(reverse("notifications")))
    assert "No notification." in page
    assert "Mark all as read" not in page


# ================================ the public confirmation page ================================


def test_the_confirmation_page_has_two_large_answers_and_no_menu(member):
    offer = complete_offer(created_by=member)
    offer = OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    donor = offer.current_confirmations().get(party_type="DONOR")
    page = html(HttpsClient().get(reverse("confirmation", args=[donor.token])))
    assert '<meta name="robots" content="noindex, nofollow">' in page
    assert '<button type="submit" class="button large">I confirm</button>' in page
    assert '<button type="submit" class="button danger large">I refuse</button>' in page
    assert 'class="sidebar"' not in page
    assert offer.donor.phone not in page and offer.donor.email not in page
