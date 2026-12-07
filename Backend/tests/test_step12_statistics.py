"""Step 12: StatisticsService and the statistics page.

A whole year (2025) is prepared through the real services, then every figure is checked. The year:

Offers received in 2025 (an offer counts in the year of its reception):
  O1 10/02 donor A: 4 chairs + 1 table -> accepted, confirmed, received 12/02 (5 items)
  O2 05/03 donor B: 2 chairs           -> refused
  O3 01/04 donor A: 1 wardrobe          -> accepted, nobody answers, expired
  O4 01/06 donor C: 1 table             -> accepted and confirmed (not delivered yet)
  O5 20/11 donor D: 1 chair             -> in progress
Offer O6 received 20/12/2024 (donor E, 2 chairs) is delivered 05/01/2025: the offer counts in 2024,
its items entered in 2025. Items: REF-0001/0002 (O6 chairs), REF-0003..0006 (O1 chairs), REF-0007
(O1 table).

Redistributions of 2025 (a redistribution counts in the year of its date):
  R1 10/03 garde-meuble REF-0001, collector Ben1          -> done (item left)
  R2 02/05 direct gift  REF-0002, beneficiary Ben2        -> done
  R3 20/05 direct gift  REF-0003, beneficiary Ben1        -> done
  R4 15/06 sale         REF-0004, 40 estimated / 35       -> done
  R5 16/06 sale         REF-0005, 30 / 25                 -> refused by the buyer (item back)
  R6 01/09 dépôt-vente  REF-0007, 100 estimated           -> done, sold 10/10 for 80
  R7 02/09 dépôt-vente  REF-0005, 50 estimated            -> nobody answers, expired
  R8 28/12 garde-meuble REF-0006                          -> still waiting
The figures are computed on 01/03/2026.
"""

import datetime as dt
from decimal import Decimal

import pytest
from django.urls import reverse
from freezegun import freeze_time

from app.enums import OfferDecision, RedistributionDestination
from app.models import Order
from app.services import (
    ConfirmationService,
    OfferService,
    RedistributionService,
    StatisticsService,
)
from app.services.statistics_service import PARTS
from tests.factories import (
    BeneficiaryFactory,
    CategoryFactory,
    ConsignmentShopFactory,
    MemberFactory,
    RequesterFactory,
    StorageLocationFactory,
)
from tests.test_step09_web_base import HttpsClient
from tests.test_step11_pdf import text_of

pytestmark = pytest.mark.django_db

D = RedistributionDestination
stats = StatisticsService()
links = ConfirmationService()
TODAY = "2026-03-01 10:00:00"


class Year:
    """The prepared data (see the module docstring)."""

    def __init__(self):
        self.member = MemberFactory(email="member@example.tn")
        self.place = StorageLocationFactory(name="Garde-meuble Nord")
        self.chairs = CategoryFactory(name="Chaises")
        self.tables = CategoryFactory(name="Tables")
        self.wardrobes = CategoryFactory(name="Armoires")
        self.ben1 = BeneficiaryFactory(name="Ben1")
        self.ben2 = BeneficiaryFactory(name="Ben2")

    def offer(self, when, phone, *lines):
        with freeze_time(when):
            return OfferService().create_offer(
                self.member,
                {"name": f"Donor {phone}", "phone": phone},
                [{"category": c, "nature": c.name, "quantity": q} for c, q in lines],
                transport_needed=False,
            )

    def accept(self, offer, when):
        with freeze_time(when):
            details = {"planned_location": self.place}
            OfferService().decide(self.member, offer.pk, OfferDecision.ACCEPT, details)

    def confirm(self, order, when):
        """Every party of the order (offer or redistribution) says yes through its link."""
        with freeze_time(when):
            for c in Order.objects.get(pk=order.pk).current_confirmations():
                links.confirm(c.token)

    def receive(self, offer, when):
        with freeze_time(when):
            return OfferService().confirm_receipt(self.member, offer.pk)

    def redistribute(self, when, reference, destination, **data):
        with freeze_time(when):
            return RedistributionService().record(self.member, reference, destination, data)


@pytest.fixture
def year():
    y = Year()
    # 2024: offer O6, delivered in January 2025
    o6 = y.offer("2024-12-20 10:00", "06", (y.chairs, 2))
    y.accept(o6, "2024-12-20 11:00")
    y.confirm(o6, "2024-12-21 10:00")
    y.receive(o6, "2025-01-05 10:00")
    # 2025: offers
    o1 = y.offer("2025-02-10 10:00", "A", (y.chairs, 4), (y.tables, 1))
    y.accept(o1, "2025-02-10 11:00")
    y.confirm(o1, "2025-02-11 10:00")
    y.receive(o1, "2025-02-12 10:00")
    o2 = y.offer("2025-03-05 10:00", "B", (y.chairs, 2))
    with freeze_time("2025-03-05 11:00"):
        OfferService().decide(y.member, o2.pk, OfferDecision.REFUSE)
    o3 = y.offer("2025-04-01 10:00", "A", (y.wardrobes, 1))
    y.accept(o3, "2025-04-01 11:00")
    with freeze_time("2025-04-09 10:00"):
        links.check_expired()
    o4 = y.offer("2025-06-01 10:00", "C", (y.tables, 1))
    y.accept(o4, "2025-06-01 11:00")
    y.confirm(o4, "2025-06-02 10:00")
    y.offer("2025-11-20 10:00", "D", (y.chairs, 1))
    # 2025: redistributions
    day = dt.date(2025, 3, 10)
    r1 = y.redistribute("2025-03-10 10:00", "REF-0001", D.GARDE_MEUBLE, deposit_date=day,
                        collector=y.ben1)  # fmt: skip
    y.confirm(r1, "2025-03-10 12:00")
    gift = {"requester": RequesterFactory(), "request_date": day}
    r2 = y.redistribute("2025-05-02 10:00", "REF-0002", D.DIRECT_GIFT, beneficiary=y.ben2, **gift)
    y.confirm(r2, "2025-05-02 12:00")
    r3 = y.redistribute("2025-05-20 10:00", "REF-0003", D.DIRECT_GIFT, beneficiary=y.ben1, **gift)
    y.confirm(r3, "2025-05-20 12:00")
    r4 = y.redistribute("2025-06-15 10:00", "REF-0004", D.BIANNUAL_SALE, buyer_name="K",
                        estimated_amount=Decimal(40), obtained_amount=Decimal(35))  # fmt: skip
    y.confirm(r4, "2025-06-15 12:00")
    r5 = y.redistribute("2025-06-16 10:00", "REF-0005", D.BIANNUAL_SALE, buyer_name="L",
                        estimated_amount=Decimal(30), obtained_amount=Decimal(25))  # fmt: skip
    with freeze_time("2025-06-16 12:00"):
        links.refuse(r5.current_confirmations().get().token, "Changed my mind")
    shop = ConsignmentShopFactory()
    r6 = y.redistribute(
        "2025-09-01 10:00", "REF-0007", D.DEPOT_VENTE, shop=shop,
        deposit_date=dt.date(2025, 9, 1), estimated_amount=Decimal(100),
    )  # fmt: skip
    y.confirm(r6, "2025-09-01 12:00")
    with freeze_time("2025-10-10 10:00"):
        links.confirm_sale(r6.current_confirmations().get().token, dt.date(2025, 10, 10), 80)
    r7 = y.redistribute("2025-09-02 10:00", "REF-0005", D.DEPOT_VENTE, shop=shop,
                        deposit_date=dt.date(2025, 9, 2), estimated_amount=Decimal(50))  # fmt: skip
    with freeze_time("2025-09-10 10:00"):
        links.check_expired()
    y.redistribute("2025-12-28 10:00", "REF-0006", D.GARDE_MEUBLE,
                   deposit_date=dt.date(2025, 12, 28), collector=y.ben2)  # fmt: skip
    assert r7 is not None
    with freeze_time(TODAY):
        yield y


# ======================================== offers ==============================================


def test_offers_received_in_the_year_and_what_became_of_them(year):
    assert stats.offers_received(2025) == {
        "received": 5,
        "accepted": 2,  # O1 received, O4 confirmed
        "refused": 1,  # O2
        "expired": 1,  # O3: expired offers are counted
        "pending": 1,  # O5
    }


def test_an_offer_counts_in_the_year_it_was_received(year):
    assert stats.offers_received(2024) == {
        "received": 1,
        "accepted": 1,
        "refused": 0,
        "expired": 0,
        "pending": 0,
    }
    assert stats.offers_received(2023)["received"] == 0


def test_offers_by_category_with_the_acceptance_ratio(year):
    assert stats.acceptance_ratio_by_category(2025) == [
        {"category": "Armoires", "received": 1, "accepted": 0, "refused": 0, "expired": 1,
         "ratio": 0.0},
        {"category": "Chaises", "received": 3, "accepted": 1, "refused": 1, "expired": 0,
         "ratio": 1 / 3},
        {"category": "Tables", "received": 2, "accepted": 2, "refused": 0, "expired": 0,
         "ratio": 1.0},
    ]  # fmt: skip


def test_donors_of_the_year_are_counted_once(year):
    assert stats.donors_count(2025) == 4  # A (twice), B, C, D
    assert stats.donors_count(2024) == 1


# ======================================== people ==============================================


def test_beneficiaries_are_the_different_people_who_received_an_item(year):
    assert stats.beneficiaries_count(2025) == 2  # Ben1 (collector R1 and gift R3), Ben2 (R2)


# ========================================= items ==============================================


def test_items_entered_in_the_year_by_category(year):
    assert stats.items_entered(2025) == {
        "total": 7,  # O6's 2 chairs (delivered 05/01/2025) + O1's 4 chairs and 1 table
        "by_category": [("Chaises", 6), ("Tables", 1)],
    }
    assert stats.items_entered(2024) == {"total": 0, "by_category": []}


def test_outflows_by_type_of_redistribution(year):
    assert stats.outflows_by_destination(2025) == [
        {"destination": D.GARDE_MEUBLE, "done": 1, "cancelled": 0, "expired": 0, "waiting": 1,
         "estimated": None, "obtained": None},
        {"destination": D.BIANNUAL_SALE, "done": 1, "cancelled": 1, "expired": 0, "waiting": 0,
         "estimated": Decimal(40), "obtained": Decimal(35)},
        {"destination": D.DEPOT_VENTE, "done": 1, "cancelled": 0, "expired": 1, "waiting": 0,
         "estimated": Decimal(100), "obtained": Decimal(80)},
        {"destination": D.DIRECT_GIFT, "done": 2, "cancelled": 0, "expired": 0, "waiting": 0,
         "estimated": None, "obtained": None},
    ]  # fmt: skip


def test_no_outflow_in_a_year_without_redistribution(year):
    assert all(row["done"] == 0 for row in stats.outflows_by_destination(2024))
    sale = stats.outflows_by_destination(2024)[1]
    assert (sale["estimated"], sale["obtained"]) == (Decimal(0), Decimal(0))


# ========================================= stock ==============================================


def test_main_categories_in_stock_at_the_end_of_the_year(year):
    # 7 items entered, 5 left (R1, R2, R3, R4 and the sale of R6): REF-0005 and REF-0006 remain
    assert stats.main_categories_in_stock(2025) == [("Chaises", 2)]
    assert stats.main_categories_in_stock(2024) == []  # nothing entered before 2025


def test_the_stock_of_the_current_year_is_the_stock_today(year):
    assert stats.main_categories_in_stock(2026) == [("Chaises", 2)]
    assert stats.main_categories_in_stock(2027) == []  # not started yet


def test_the_stock_month_by_month(year):
    rows = [(m["name"], m["entered"], m["left"], m["stock"]) for m in stats.stock_evolution(2025)]
    assert rows == [
        ("January", 2, 0, 2),
        ("February", 5, 0, 7),
        ("March", 0, 1, 6),  # R1
        ("April", 0, 0, 6),
        ("May", 0, 2, 4),  # R2, R3
        ("June", 0, 1, 3),  # R4 (R5 refused: the item came back)
        ("July", 0, 0, 3),
        ("August", 0, 0, 3),
        ("September", 0, 0, 3),  # R6 deposited: still in the stock (at the dépôt-vente)
        ("October", 0, 1, 2),  # R6 sold
        ("November", 0, 0, 2),
        ("December", 0, 0, 2),
    ]


def test_the_months_not_started_yet_are_left_out(year):
    assert [m["name"] for m in stats.stock_evolution(2026)] == ["January", "February", "March"]
    assert stats.stock_evolution(2027) == []


# ================================== everything together =======================================


def test_compute_gives_every_figure(year):
    figures = stats.compute(2025)
    assert set(figures) == {
        "offers", "categories", "donors", "beneficiaries", "items", "outflows", "stock",
        "evolution",
    }  # fmt: skip
    assert figures["donors"] == 4
    assert figures["offers"]["expired"] == 1


def test_the_years_with_data(year):
    assert stats.years() == [2026, 2025, 2024]


def test_without_data_only_the_current_year():
    with freeze_time(TODAY):
        assert stats.years() == [2026]
        assert stats.offers_received(2026)["received"] == 0
        assert stats.acceptance_ratio_by_category(2026) == []


def test_the_parts_as_tables(year):
    sections = stats.sections(2025)
    assert [title for title, _, _ in sections] == list(PARTS.values())
    offers = sections[0]
    assert offers[2][3] == ["Expired (7 days without every answer)", 1]
    categories = sections[1][2]
    assert categories[1] == ["Chaises", 3, 1, 1, 0, "33 %"]
    outflows = sections[4][2]
    assert outflows[1] == ["Bi-annual sale", 1, 1, 0, 0, "40.000 DT", "35.000 DT"]
    assert outflows[0][5:] == ["—", "—"]
    assert sections[3][2][-1] == ["Total", 7]


def test_only_the_chosen_parts(year):
    sections = stats.sections(2025, ["stock", "offers"])
    assert [title for title, _, _ in sections] == [PARTS["offers"], PARTS["stock"]]  # design order
    assert stats.sections(2025, []) == []


def test_no_method_is_left_unimplemented():
    import inspect

    assert "NotImplementedError" not in inspect.getsource(StatisticsService)


# ===================================== the page ===============================================


@pytest.fixture
def client(year):
    browser = HttpsClient()
    browser.force_login(year.member)
    return browser


def test_the_page_shows_the_current_year_by_default(client):
    response = client.get(reverse("statistics"))
    assert response.status_code == 200
    assert response.context["year"] == 2026
    assert "<h1>Statistics 2026</h1>" in response.content.decode()


def test_the_page_of_a_chosen_year(client):
    response = client.get(reverse("statistics"), {"year": 2025})
    page = response.content.decode()
    assert response.context["year"] == 2025
    for title in PARTS.values():
        assert title in page
    assert "<td>Chaises</td><td>3</td><td>1</td><td>1</td><td>0</td><td>33 %</td>" in page
    assert "<td>Donors</td><td>4</td>" in page
    assert 'name="parts"' in page
    assert reverse("statistics_pdf") in page


def test_the_page_draws_the_stock_month_by_month(client):
    response = client.get(reverse("statistics"), {"year": 2025})
    bars = response.context["bars"]
    assert bars[1] == ("February", 7, 100)  # the highest month is the full width
    assert bars[-1] == ("December", 2, 29)
    # drawn with <meter> since Step 18 (no inline style): the width in % is its value
    assert 'min="0" max="100" value="29"' in response.content.decode()


def test_a_year_not_in_the_list_shows_the_current_year_and_an_error(client):
    response = client.get(reverse("statistics"), {"year": 1990})
    assert response.context["year"] == 2026
    assert response.context["form"].errors["year"]


def test_the_pdf_of_the_chosen_parts(client):
    response = client.get(
        reverse("statistics_pdf"), {"year": 2025, "sent": 1, "parts": ["offers", "outflows"]}
    )
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == 'inline; filename="statistics-2025.pdf"'
    text = text_of(response.content)
    assert "Statistics of the year 2025" in text
    assert PARTS["offers"] in text
    assert PARTS["outflows"] in text
    assert "35.000 DT" in text
    assert PARTS["evolution"] not in text


def test_the_pdf_with_no_part_ticked_says_so(client):
    response = client.get(reverse("statistics_pdf"), {"year": 2025, "sent": 1})
    assert "No part of the statistics" in text_of(response.content)


def test_the_pdf_without_a_choice_has_every_part(client):
    text = text_of(client.get(reverse("statistics_pdf"), {"year": 2025}).content)
    for title in PARTS.values():
        assert title in text


def test_the_pdf_of_an_unknown_year_goes_back_to_the_page(client):
    response = client.get(reverse("statistics_pdf"), {"year": 1990}, follow=True)
    assert response.redirect_chain[-1][0] == reverse("statistics")
    assert "Choose a year" in [str(m) for m in response.context["messages"]][0]


@pytest.mark.parametrize("url", ["/statistics/", "/statistics/pdf/"])
def test_the_statistics_need_a_logged_in_member(url):
    response = HttpsClient().get(url)
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))
