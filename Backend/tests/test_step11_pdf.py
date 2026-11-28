"""Step 11: PdfService (A4 documents with reportlab) and the "Imprimer en PDF" buttons.

Every document must be a real PDF (starts with %PDF, ends with %%EOF, not empty), A4, with the name
of the association in the header. `text_of` reads the text drawn on the pages to check the content.
"""

import base64
import datetime as dt
import inspect
import re
import zlib
from pathlib import Path

import pytest
from django.urls import reverse
from freezegun import freeze_time

from app.enums import OfferDecision, RedistributionDestination
from app.models import Item, Offer
from app.services import ConfirmationService, OfferService, PdfService, RedistributionService
from tests.factories import (
    BeneficiaryFactory,
    CarrierFactory,
    CategoryFactory,
    ConsignmentShopFactory,
    ItemFactory,
    MemberFactory,
    OfferLineFactory,
    RequesterFactory,
    StorageLocationFactory,
    TransportFactory,
    complete_offer,
)
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

pdfs = PdfService()
links = ConfirmationService()
D = RedistributionDestination
A4_BOX = b"/MediaBox [ 0 0 595.2756 841.8898 ]"  # 210 x 297 mm in points
DAY = dt.date(2026, 3, 2)


def text_of(pdf: bytes) -> str:
    """The text drawn on the pages, one line per text block.

    Streams are ASCII85 + zlib; a line is drawn in pieces (`(lit <) Tj (i) Tj ...`) that are joined
    back, a wrapped line (`T*`) counts as a space, accents are octal escapes (WinAnsi).
    """
    parts = []
    for stream in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.S):
        try:
            parts.append(zlib.decompress(base64.a85decode(stream.strip(), adobe=True)))
        except (ValueError, zlib.error):
            continue
    lines = []
    for block in re.findall(rb"\bBT\b(.*?)\bET\b", b"\n".join(parts), re.S):
        pieces = re.findall(rb"\(((?:\\.|[^\\)])*)\)\s*Tj|(T\*)", block)
        line = b"".join(b" " if wrap else _unescape(string) for string, wrap in pieces)
        # The standard PDF fonts use the WinAnsi encoding (cp1252): "é" is 0xE9, "—" is 0x97.
        lines.append(b" ".join(line.split()).decode("cp1252", errors="replace"))
    return "\n".join(lines)


def _unescape(string: bytes) -> bytes:
    string = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m.group(1), 8)]), string)
    return re.sub(rb"\\([()\\])", rb"\1", string)


def pages_of(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b", pdf))


def assert_is_a4_pdf(pdf: bytes, title: str):
    assert isinstance(pdf, bytes)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000
    assert pdf.rstrip().endswith(b"%%EOF")
    assert A4_BOX in pdf
    text = text_of(pdf)
    assert "L'espoir des Pauvres" in text  # the association's name in the header
    assert title in text


def received_offer(member=None, quantity=3):
    """An offer without transport, confirmed by the donor and received: its items exist."""
    member = member or MemberFactory()
    offer = complete_offer(transport_needed=False, created_by=member)
    offer.lines.all().delete()
    OfferLineFactory(
        offer=offer,
        category=CategoryFactory(name="Chaises"),
        nature="chaise de cuisine",
        quantity=quantity,
        properties={"largeur": 45},
    )
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    offer = Offer.objects.get(pk=offer.pk)
    links.confirm(offer.current_confirmations().get().token)
    OfferService().confirm_receipt(member, offer.pk)
    return Offer.objects.get(pk=offer.pk)


def recorded(destination, member=None, **extra):
    member = member or MemberFactory()
    data = {
        D.GARDE_MEUBLE: lambda: {
            "deposit_date": DAY,
            "collector": BeneficiaryFactory(name="Leila"),
        },
        D.BIANNUAL_SALE: lambda: {"buyer_name": "Karim", "obtained_amount": 35},
        D.DEPOT_VENTE: lambda: {
            "shop": ConsignmentShopFactory(name="Shop Medina"),
            "deposit_date": DAY,
        },
        D.DIRECT_GIFT: lambda: {
            "requester": RequesterFactory(name="Croissant Rouge"),
            "beneficiary": BeneficiaryFactory(name="Mounir"),
            "request_date": DAY,
        },
    }[destination]()
    data.update(extra)
    item = ItemFactory(description="armoire en bois")
    return RedistributionService().record(member, item.reference, destination, data)


# =============================== the service, document by document ===========================


def test_no_method_is_left_unimplemented():
    for name in (
        "tracking_sheet",
        "referencing_sheet",
        "shuttle_sheet",
        "item_sheet",
        "stock_sheet",
        "statistics_report",
        "annual_report",
    ):
        assert callable(getattr(PdfService, name))
    assert "NotImplementedError" not in inspect.getsource(PdfService)


def test_reportlab_is_a_dependency():
    requirements = (Path(__file__).resolve().parent.parent / "requirements.txt").read_text()
    assert re.search(r"^reportlab\b", requirements, re.M)


def test_the_offer_sheet(django_user_model):
    offer = received_offer()
    pdf = pdfs.tracking_sheet(offer)
    assert_is_a4_pdf(pdf, f"Fiche de suivi - offre {offer.reference}")
    text = text_of(pdf)
    for expected in (
        offer.donor.name,
        offer.donor.phone,
        "chaise de cuisine",
        "largeur : 45",
        "Donateur",
        "Reçue",
        "Objets entrés en stock",
        "REF-0001",
        "REF-0003",
    ):
        assert expected in text, expected


def test_the_offer_sheet_before_any_decision():
    offer = complete_offer()
    text = text_of(pdfs.tracking_sheet(offer))
    assert "En cours de traitement" in text
    assert "Objets entrés en stock" not in text
    assert "Aucun." in text  # no confirmation yet


def test_the_offer_sheet_shows_the_transport():
    offer = complete_offer()
    offer.transport.add_carrier(CarrierFactory(name="Transports Ali"))
    text = text_of(pdfs.tracking_sheet(offer))
    assert "Transports Ali" in text
    assert offer.transport.date.strftime("%d/%m/%Y") in text


def test_the_referencing_sheet_lists_the_new_references():
    offer = received_offer(quantity=4)
    pdf = pdfs.referencing_sheet(offer)
    assert_is_a4_pdf(pdf, f"Fiche de référencement - offre {offer.reference}")
    text = text_of(pdf)
    for reference in Item.objects.values_list("reference", flat=True):
        assert reference in text


def test_the_referencing_sheet_before_delivery_says_there_is_no_item():
    text = text_of(pdfs.referencing_sheet(complete_offer()))
    assert "les objets sont créés quand la livraison est confirmée" in text


def test_the_item_sheet_with_its_history(django_user_model):
    member = MemberFactory(full_name="Sami Trabelsi")
    received_offer(member)
    item = Item.objects.order_by("reference").first()
    item.move_to(StorageLocationFactory(name="Garde-meuble Sud"), member)
    pdf = pdfs.item_sheet(item)
    assert_is_a4_pdf(pdf, f"Fiche objet {item.reference}")
    assert pages_of(pdf) == 1
    text = text_of(pdf)
    for expected in (
        item.reference,
        "chaise de cuisine",
        "largeur",
        "Entrée en stock",
        "Changement de lieu",
        "Garde-meuble Sud",
        "Sami Trabelsi",
        "Confirmation",
    ):
        assert expected in text, expected


def test_the_item_sheets_of_an_offer_have_one_page_each():
    received_offer(quantity=3)
    pdf = pdfs.item_sheet(*Item.objects.order_by("reference"))
    assert_is_a4_pdf(pdf, "Fiches objets")
    assert pages_of(pdf) == 3


def test_an_item_sheet_needs_an_item():
    with pytest.raises(ValueError):
        pdfs.item_sheet()


def test_the_stock_sheet():
    place = StorageLocationFactory(name="Garde-meuble Nord")
    ItemFactory(current_location=place, description="canapé rouge")
    ItemFactory(current_location=place, description="lit")
    pdf = pdfs.stock_sheet([(place, list(place.items_in_stock()))])
    assert_is_a4_pdf(pdf, "État du stock")
    text = text_of(pdf)
    assert "Garde-meuble Nord" in text
    assert "canapé rouge" in text
    assert "2 objet(s) présent(s) dans 1 lieu(x)." in text


def test_a_long_stock_goes_on_several_pages_with_the_column_names_on_each():
    place = StorageLocationFactory()
    category = CategoryFactory()
    for _ in range(90):
        ItemFactory(current_location=place, category=category)
    pdf = pdfs.stock_sheet([(place, list(place.items_in_stock()))])
    pages = pages_of(pdf)
    assert pages >= 2
    assert text_of(pdf).count("Référence") == pages  # header row repeated
    assert text_of(pdf).count("L'espoir des Pauvres") == pages  # header on every page


def test_an_empty_place_prints_none():
    place = StorageLocationFactory()
    assert "Aucun." in text_of(pdfs.stock_sheet([(place, [])]))


@pytest.mark.parametrize(
    ("destination", "expected"),
    [
        (D.GARDE_MEUBLE, ["Garde-meuble (remise à un collecteur)", "Leila", "Bénéficiaire"]),
        (D.BIANNUAL_SALE, ["Vente biannuelle", "Karim", "35 DT", "Acheteur"]),
        (D.DEPOT_VENTE, ["Dépôt-vente", "Shop Medina", "Date de dépôt"]),
        (D.DIRECT_GIFT, ["Don direct", "Croissant Rouge", "Mounir"]),
    ],
)
def test_the_shuttle_sheet_of_each_destination(destination, expected):
    redistribution = recorded(destination)
    pdf = pdfs.shuttle_sheet(redistribution)
    assert_is_a4_pdf(pdf, f"Fiche navette - redistribution {redistribution.label}")
    text = text_of(pdf)
    assert redistribution.item.reference in text
    assert "armoire en bois" in text
    assert "En attente de confirmation" in text
    for value in expected:
        assert value in text, value


def test_the_shuttle_sheet_of_a_direct_gift_shows_its_transport():
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory(name="Transports Ali"))
    text = text_of(pdfs.shuttle_sheet(recorded(D.DIRECT_GIFT, transport=transport)))
    assert "Transports Ali" in text


def test_the_shuttle_sheet_of_a_sold_deposit():
    deposit = recorded(D.DEPOT_VENTE)
    links.confirm(deposit.current_confirmations().get().token)
    links.confirm_sale(deposit.current_confirmations().get().token, dt.date(2026, 4, 1), 80)
    text = text_of(pdfs.shuttle_sheet(RedistributionService().get(deposit.pk)))  # as saved now
    assert "le 01/04/2026, 80.000 DT" in text
    assert "Effectuée" in text


def test_the_statistics_report_prints_the_chosen_sections():
    sections = [
        ("Offres reçues par catégorie", ["Catégorie", "Reçues", "Acceptées"], [["Chaises", 12, 9]]),
        ("Donateurs", ["Nombre"], [[31]]),
    ]
    pdf = pdfs.statistics_report(2026, sections)
    assert_is_a4_pdf(pdf, "Statistiques 2026")
    text = text_of(pdf)
    for expected in ("Offres reçues par catégorie", "Chaises", "12", "Donateurs", "31"):
        assert expected in text


def test_a_statistics_report_without_section_says_so():
    assert "Aucune partie des statistiques" in text_of(pdfs.statistics_report(2026, []))


def test_the_annual_report():
    pdf = pdfs.annual_report(2026, [("Sorties", ["Destination", "Nombre"], [["Don direct", 7]])])
    assert_is_a4_pdf(pdf, "Rapport annuel 2026")
    text = text_of(pdf)
    assert "du 01/01/2026 au 31/12/2026" in text
    assert "Don direct" in text


def test_typed_text_is_printed_as_it_is_never_read_as_markup():
    place = StorageLocationFactory(name="Dépôt <b>A</b> & B")
    ItemFactory(current_location=place, description="lit <i>double</i> & matelas")
    text = text_of(pdfs.stock_sheet([(place, list(place.items_in_stock()))]))
    assert "lit <i>double</i> & matelas" in text
    assert "Dépôt <b>A</b> & B" in text


def test_the_association_name_comes_from_the_settings(settings):
    settings.ASSOCIATION_NAME = "Association Test"
    assert "Association Test" in text_of(pdfs.statistics_report(2026, []))


def test_the_footer_has_the_print_date_and_the_page():
    with freeze_time("2026-03-02 09:30:00"):
        text = text_of(pdfs.statistics_report(2026, []))
    assert "Imprimé le 02/03/2026 10:30" in text  # Tunis time (UTC+1)
    assert "Page 1" in text


# ================================ the "Imprimer en PDF" buttons ===============================


@pytest.fixture
def member():
    return MemberFactory(username="sami")


@pytest.fixture
def client(member):
    browser = HttpsClient()
    browser.force_login(member)
    return browser


def assert_pdf_response(response, filename):
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"] == f'inline; filename="{filename}"'
    assert "no-store" in response["Cache-Control"]  # personal data: never cached
    assert response.content.startswith(b"%PDF")


def test_the_offer_page_has_its_print_buttons(client, member):
    offer = complete_offer()
    page = client.get(reverse("offer_detail", args=[offer.reference])).content.decode()
    assert "Imprimer en PDF" in page
    assert reverse("offer_tracking_pdf", args=[offer.reference]) in page
    assert reverse("offer_items_pdf", args=[offer.reference]) not in page  # no item yet
    received = received_offer(member)
    page = client.get(reverse("offer_detail", args=[received.reference])).content.decode()
    assert reverse("offer_referencing_pdf", args=[received.reference]) in page
    assert reverse("offer_items_pdf", args=[received.reference]) in page


def test_the_offer_pdfs(client, member):
    offer = received_offer(member)
    ref = offer.reference
    assert_pdf_response(client.get(reverse("offer_tracking_pdf", args=[ref])), f"offre-{ref}.pdf")
    assert_pdf_response(
        client.get(reverse("offer_referencing_pdf", args=[ref])), f"referencement-{ref}.pdf"
    )
    response = client.get(reverse("offer_items_pdf", args=[ref]))
    assert_pdf_response(response, f"objets-{ref}.pdf")
    assert pages_of(response.content) == 3


def test_the_item_sheets_of_an_offer_without_items_go_back_to_the_offer(client):
    offer = complete_offer()
    response = client.get(reverse("offer_items_pdf", args=[offer.reference]), follow=True)
    assert response.redirect_chain[-1][0] == reverse("offer_detail", args=[offer.reference])
    assert "Aucun objet" in [str(m) for m in response.context["messages"]][0]


def test_the_item_page_prints_its_sheet(client):
    item = ItemFactory()
    page = client.get(reverse("item_detail", args=[item.reference])).content.decode()
    assert reverse("item_pdf", args=[item.reference]) in page
    assert_pdf_response(
        client.get(reverse("item_pdf", args=[item.reference])), f"objet-{item.reference}.pdf"
    )


def test_the_stock_page_prints_the_stock(client):
    ItemFactory()
    assert reverse("stock_pdf") in client.get(reverse("stock")).content.decode()
    assert_pdf_response(client.get(reverse("stock_pdf")), "stock.pdf")


def test_the_redistribution_page_prints_the_shuttle_sheet(client, member):
    garde = recorded(D.GARDE_MEUBLE, member)
    page = client.get(reverse("redistribution_detail", args=[garde.pk])).content.decode()
    assert reverse("shuttle_sheet_pdf", args=[garde.pk]) in page
    assert "fiche navette" in page
    assert_pdf_response(
        client.get(reverse("shuttle_sheet_pdf", args=[garde.pk])), f"navette-{garde.pk}.pdf"
    )


@pytest.mark.parametrize(
    "url",
    [
        "/offres/O-2026-001/pdf/suivi/",
        "/offres/O-2026-001/pdf/referencement/",
        "/offres/O-2026-001/pdf/objets/",
        "/stock/pdf/",
        "/stock/objets/REF-0001/pdf/",
        "/redistributions/1/pdf/",
    ],
)
def test_the_pdfs_need_a_logged_in_member(url):
    response = HttpsClient().get(url)
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))


@pytest.mark.parametrize(
    "url",
    [
        "/offres/O-1999-999/pdf/suivi/",
        "/offres/O-1999-999/pdf/referencement/",
        "/offres/O-1999-999/pdf/objets/",
        "/stock/objets/REF-9999/pdf/",
        "/redistributions/999/pdf/",
    ],
)
def test_an_unknown_document_is_a_404(client, url):
    assert client.get(url).status_code == 404


# ===================================== smaller cases ==========================================


def test_a_transport_needed_but_not_planned_yet():
    offer = complete_offer()
    offer.transport = None
    offer.save()
    assert "Nécessaire, pas encore prévu" in text_of(pdfs.tracking_sheet(offer))


def test_a_history_line_done_by_nobody_prints_a_dash():
    """E.g. a reservation released by the daily expiry check: no member, no link."""
    with freeze_time("2026-03-02 09:00:00"):
        garde = recorded(D.GARDE_MEUBLE)
    with freeze_time("2026-03-09 09:00:00"):
        links.check_expired()
    item = Item.objects.get(pk=garde.item_id)
    released = [line for line in text_of(pdfs.item_sheet(item)).splitlines() if "annulée" in line]
    assert released  # "Réservation annulée" is printed, with "—" for "Par"
    assert "—" in text_of(pdfs.item_sheet(item))


def test_a_redistribution_without_destination_still_prints():
    from app.models import Redistribution

    bare = Redistribution.objects.create(created_by=MemberFactory(), item=ItemFactory())
    pdf = pdfs.shuttle_sheet(bare)
    assert pdf.startswith(b"%PDF")
    assert f"Fiche navette {bare.label}" in text_of(pdf)
