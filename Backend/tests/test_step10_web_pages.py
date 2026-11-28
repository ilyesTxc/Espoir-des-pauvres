"""Step 10: the business pages (offers, stock, search, redistributions, administration).

The pages read the forms and call the services; the rules are tested in the earlier steps. Here: the
pages show the right things, send the right data to the services, and show their errors.
"""

import datetime as dt
from decimal import Decimal

import pytest
from django.urls import reverse

from app.enums import (
    ConfirmationStatus,
    HistoryEventType,
    ItemStatus,
    OfferDecision,
    OfferStatus,
    PartyType,
    RedistributionDestination,
    RedistributionStatus,
)
from app.models import (
    ConsignmentDeposit,
    Donor,
    GardeMeubleDeparture,
    Item,
    Member,
    Offer,
    Redistribution,
    Transport,
)
from app.services import (
    ConfirmationService,
    OfferService,
    RedistributionService,
    SearchService,
)
from tests.factories import (
    DEFAULT_PASSWORD,
    BeneficiaryFactory,
    CarrierFactory,
    CategoryFactory,
    ConsignmentShopFactory,
    ItemFactory,
    MemberFactory,
    OfferLineFactory,
    RequesterFactory,
    StorageLocationFactory,
    complete_offer,
)
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

D = RedistributionDestination
links = ConfirmationService()
DAY = "2026-03-10"


@pytest.fixture
def member():
    return MemberFactory(username="sami", email="sami@example.tn")


@pytest.fixture
def client(member):
    browser = HttpsClient()
    browser.post(reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD})
    return browser


@pytest.fixture
def admin_client():
    MemberFactory(username="boss", is_staff=True)
    browser = HttpsClient()
    browser.post(reverse("login"), {"username": "boss", "password": DEFAULT_PASSWORD})
    return browser


def html(response) -> str:
    return response.content.decode()


def messages_of(response) -> list[str]:
    return [str(m) for m in response.context["messages"]]


def new_offer_data(lines=(), **donor):
    """The POST of the new offer sheet: the donor, then 5 line rows (empty ones ignored)."""
    data = {
        "donor-name": "Amel",
        "donor-phone": "22 111 222",
        "donor-address": "Sfax",
        "donor-email": "amel@example.tn",
        "transport_needed": "on",
        "lines-TOTAL_FORMS": "5",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
    }
    data.update({f"donor-{k}": v for k, v in donor.items()})
    for index, line in enumerate(lines):
        data.update({f"lines-{index}-{k}": v for k, v in line.items()})
    return data


def accept_data(place=None, carriers=(), transport_date=DAY, transport_needed=True):
    data = {"decision": OfferDecision.ACCEPT, "transport_date": transport_date or ""}
    if place is not None:
        data["planned_location"] = place.pk
    if transport_needed:
        data["transport_needed"] = "on"
    if carriers:
        data["carriers"] = [c.pk for c in carriers]
    return data


def reload(obj):
    return type(obj).objects.get(pk=obj.pk)


# ===================================== access =================================================


@pytest.mark.parametrize(
    "url",
    [
        "/offres/",
        "/offres/nouvelle/",
        "/offres/O-2026-001/",
        "/stock/",
        "/stock/objets/REF-0001/",
        "/recherche/",
        "/redistributions/",
        "/redistributions/1/",
        "/redistributions/nouvelle/REF-0001/",
        "/administration/",
    ],
)
def test_every_new_page_needs_a_logged_in_member(url):
    response = HttpsClient().get(url)
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))


def test_the_menu_has_the_redistributions(client):
    page = html(client.get(reverse("home")))
    for name in ("offers", "stock", "search", "redistributions", "statistics"):
        assert reverse(name) in page


@pytest.mark.parametrize(
    "name",
    ["offer_decide", "offer_add_line", "offer_receive", "item_move", "item_take_back"],
)
def test_actions_only_accept_post(client, name):
    reference = "O-2026-001" if name.startswith("offer") else "REF-0001"
    assert client.get(reverse(name, args=[reference])).status_code == 405


def test_forms_need_the_csrf_token(member):
    browser = HttpsClient(enforce_csrf_checks=True)
    browser.force_login(member)
    assert browser.post(reverse("offer_new"), new_offer_data()).status_code == 403


# ====================================== offers ================================================


def test_the_list_shows_the_offers_to_process_only(client, member):
    waiting = complete_offer()
    refused = complete_offer()
    OfferService().decide(member, refused.pk, OfferDecision.REFUSE)
    page = html(client.get(reverse("offers")))
    assert waiting.reference in page
    assert "En cours de traitement" in page
    assert refused.reference not in page
    assert reverse("offer_new") in page


def test_the_new_offer_sheet_has_the_donor_and_five_lines(client):
    page = html(client.get(reverse("offer_new")))
    assert 'name="csrfmiddlewaretoken"' in page
    assert 'name="donor-phone"' in page
    assert 'name="lines-4-nature"' in page
    assert 'name="lines-5-nature"' not in page


def test_recording_an_offer_with_its_lines(client, member):
    chairs = CategoryFactory(name="Chaises")
    tables = CategoryFactory(name="Tables")
    lines = [
        {"category": chairs.pk, "nature": "chaise", "quantity": "4", "properties": "largeur: 45"},
        {"category": tables.pk, "nature": "table", "description": "bois", "properties": ""},
    ]
    response = client.post(reverse("offer_new"), new_offer_data(lines), follow=True)
    offer = Offer.objects.get()
    assert response.redirect_chain[-1][0] == reverse("offer_detail", args=[offer.reference])
    assert f"Offre {offer.reference} enregistrée" in messages_of(response)[0]
    assert offer.status == OfferStatus.IN_PROGRESS
    assert offer.created_by == member
    assert offer.donor.name == "Amel"
    chair, table = offer.lines.order_by("pk")
    assert (chair.nature, chair.quantity, chair.properties) == ("chaise", 4, {"largeur": 45})
    assert (table.quantity, table.description, table.properties) == (1, "bois", {})


def test_a_known_donor_is_found_by_phone(client):
    donor = Donor.objects.create(name="Amel", phone="22 111 222")
    lines = [{"category": CategoryFactory().pk, "nature": "chaise"}]
    client.post(reverse("offer_new"), new_offer_data(lines))
    assert Offer.objects.get().donor == donor
    assert Donor.objects.count() == 1


def test_a_missing_donor_name_and_phone_are_shown_on_their_fields(client):
    lines = [{"category": CategoryFactory().pk, "nature": "chaise"}]
    response = client.post(reverse("offer_new"), new_offer_data(lines, name="", phone=""))
    page = html(response)
    assert response.status_code == 200
    assert "The name of the donor is required." in page
    assert "The phone number of the donor is required." in page
    assert page.count('class="field has-error"') == 2
    assert Offer.objects.count() == 0


def test_an_offer_without_lines_is_refused(client):
    response = client.post(reverse("offer_new"), new_offer_data())
    assert "An offer needs at least one line." in html(response)
    assert Offer.objects.count() == 0


def test_a_line_without_category_is_refused_and_nothing_is_saved(client):
    response = client.post(reverse("offer_new"), new_offer_data([{"nature": "chaise"}]))
    assert "category" in html(response)
    assert Offer.objects.count() == 0
    assert Donor.objects.count() == 0


def test_properties_must_be_written_name_colon_value(client):
    lines = [{"category": CategoryFactory().pk, "nature": "chaise", "properties": "largeur 45"}]
    response = client.post(reverse("offer_new"), new_offer_data(lines))
    assert "écrire « nom : valeur »" in html(response)
    assert Offer.objects.count() == 0


def test_the_offer_sheet_shows_the_offer_and_the_decision(client):
    offer = complete_offer()
    response = client.get(reverse("offer_detail", args=[offer.reference]))
    page = html(response)
    assert offer.reference in page
    assert offer.donor.name in page
    assert offer.lines.get().nature in page
    assert reverse("offer_decide", args=[offer.reference]) in page
    assert ">Oui<" in page or "Oui</label>" in page


def test_an_unknown_offer_is_a_404(client):
    assert client.get(reverse("offer_detail", args=["O-1999-999"])).status_code == 404


def test_accepting_sends_the_links_and_shows_the_confirmations(client, member, gateway):
    offer = OfferLineFactory(offer=complete_offer(created_by=member)).offer
    place = StorageLocationFactory(name="Garde-meuble Nord")
    carrier = CarrierFactory(name="Transports Ali")
    url = reverse("offer_decide", args=[offer.reference])
    response = client.post(url, accept_data(place, [carrier]), follow=True)
    offer = reload(offer)
    assert offer.status == OfferStatus.AWAITING_CONFIRMATION
    assert offer.planned_location == place
    assert list(offer.transport.carriers.all()) == [carrier]
    assert offer.transport.date == dt.date(2026, 3, 10)
    page = html(response)
    assert "En attente de confirmation" in page
    assert "Transports Ali" in page
    assert "Transporteur" in page
    assert {to for to, _, _ in gateway.sent} == {offer.donor.email, carrier.email}


def test_missing_acceptance_details_are_highlighted_and_nothing_is_kept(client):
    offer = complete_offer()
    offer.planned_location = None
    offer.transport = None
    offer.save()
    transports = Transport.objects.count()
    url = reverse("offer_decide", args=[offer.reference])
    response = client.post(url, accept_data(transport_date=DAY))  # a date but no carrier
    page = html(response)
    assert response.status_code == 200
    errors = response.context["decision"].errors
    assert errors["planned_location"] == ["À compléter pour accepter l'offre."]
    assert errors["carriers"] == ["À compléter : au moins un transporteur."]
    assert page.count('class="field has-error"') == 2
    assert reload(offer).status == OfferStatus.IN_PROGRESS
    assert Transport.objects.count() == transports  # the transport planned for it was undone


def test_a_transport_with_carriers_but_no_date_is_shown_on_the_date(client):
    offer = complete_offer()
    url = reverse("offer_decide", args=[offer.reference])
    response = client.post(url, accept_data(carriers=[CarrierFactory()], transport_date=""))
    assert 'class="field has-error"' in html(response)
    assert reload(offer).status == OfferStatus.IN_PROGRESS


def test_accepting_without_transport_asks_only_the_donor(client):
    offer = complete_offer()
    url = reverse("offer_decide", args=[offer.reference])
    client.post(url, accept_data(StorageLocationFactory(), transport_needed=False))
    offer = reload(offer)
    assert offer.status == OfferStatus.AWAITING_CONFIRMATION
    assert [c.party_type for c in offer.current_confirmations()] == [PartyType.DONOR]


def test_refusing_an_offer(client):
    offer = complete_offer()
    url = reverse("offer_decide", args=[offer.reference])
    response = client.post(url, {"decision": OfferDecision.REFUSE}, follow=True)
    assert reload(offer).status == OfferStatus.REFUSED
    assert "Offre refusée" in messages_of(response)[0]
    assert offer.reference not in html(client.get(reverse("offers")))


def test_postponing_the_decision_changes_nothing(client):
    offer = complete_offer()
    url = reverse("offer_decide", args=[offer.reference])
    response = client.post(url, {"decision": OfferDecision.PENDING}, follow=True)
    assert reload(offer).status == OfferStatus.IN_PROGRESS
    assert "Décision reportée" in messages_of(response)[0]


def test_deciding_twice_shows_the_service_error(client, member):
    offer = complete_offer()
    OfferService().decide(member, offer.pk, OfferDecision.REFUSE)
    url = reverse("offer_decide", args=[offer.reference])
    response = client.post(url, {"decision": OfferDecision.ACCEPT})
    assert "Only an offer in progress can be accepted." in html(response)


def test_adding_a_line_to_an_offer_in_progress(client):
    offer = complete_offer()
    url = reverse("offer_add_line", args=[offer.reference])
    data = {"line-category": CategoryFactory().pk, "line-nature": "armoire", "line-quantity": "2"}
    client.post(url, data)
    assert offer.lines.filter(nature="armoire", quantity=2).exists()


def test_a_line_cannot_be_added_once_the_offer_is_sent(client, member):
    offer = complete_offer()
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    url = reverse("offer_add_line", args=[offer.reference])
    response = client.post(url, {"line-category": CategoryFactory().pk, "line-nature": "x"})
    assert "Lines can only be added while the offer is in progress." in html(response)
    assert offer.lines.count() == 1


def test_receiving_an_offer_without_transport(client, member):
    offer = complete_offer(transport_needed=False)
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    links.confirm(reload(offer).current_confirmations().get().token)
    page = html(client.get(reverse("offer_detail", args=[offer.reference])))
    assert reverse("offer_receive", args=[offer.reference]) in page
    response = client.post(reverse("offer_receive", args=[offer.reference]), follow=True)
    assert reload(offer).status == OfferStatus.RECEIVED
    assert "1 objet(s) entré(s) en stock" in messages_of(response)[0]
    item = Item.objects.get()
    assert reverse("item_detail", args=[item.reference]) in html(response)


def test_receiving_an_offer_with_transport_is_refused_on_the_page(client, member):
    offer = complete_offer()
    response = client.post(reverse("offer_receive", args=[offer.reference]), follow=True)
    assert "The carrier confirms the delivery of this offer." in messages_of(response)[0]


# ======================================= stock ================================================


def test_the_stock_by_place(client):
    place = StorageLocationFactory(name="Garde-meuble Nord")
    present = ItemFactory(current_location=place, description="canapé rouge")
    gone = ItemFactory(current_location=place, status=ItemStatus.LEFT, description="vieux lit")
    page = html(client.get(reverse("stock")))
    assert "Garde-meuble Nord" in page
    assert present.reference in page
    assert "canapé rouge" in page
    assert gone.reference not in page


def test_the_item_sheet_with_its_history(client, member):
    item = ItemFactory(properties={"largeur": 120})
    other = StorageLocationFactory(name="Garde-meuble Sud")
    item.move_to(other, member)
    page = html(client.get(reverse("item_detail", args=[item.reference])))
    assert item.reference in page
    assert "largeur" in page
    assert "Changement de lieu" in page
    assert str(member) in page
    assert reverse("item_move", args=[item.reference]) in page
    assert reverse("redistribution_new", args=[item.reference]) in page


def test_an_unknown_item_is_a_404(client):
    assert client.get(reverse("item_detail", args=["REF-9999"])).status_code == 404


def test_moving_an_item(client, member):
    item = ItemFactory()
    target = StorageLocationFactory()
    url = reverse("item_move", args=[item.reference])
    response = client.post(url, {"location": target.pk}, follow=True)
    item = reload(item)
    assert item.current_location == target
    assert item.history().last().event_type == HistoryEventType.MOVED
    assert item.history().last().member == member
    assert "Lieu changé" in messages_of(response)[0]


def test_moving_to_the_same_place_shows_the_service_error(client):
    item = ItemFactory()
    url = reverse("item_move", args=[item.reference])
    response = client.post(url, {"location": item.current_location_id}, follow=True)
    assert "is already at" in messages_of(response)[0]


def test_moving_without_a_place_is_refused(client):
    item = ItemFactory()
    response = client.post(reverse("item_move", args=[item.reference]), {}, follow=True)
    assert "Choisissez le nouveau lieu." in messages_of(response)[0]


def deposited_item(member):
    item = ItemFactory()
    deposit = RedistributionService().record(
        member,
        item.reference,
        D.DEPOT_VENTE,
        {"shop": ConsignmentShopFactory(), "deposit_date": dt.date(2026, 3, 2)},
    )
    links.confirm(deposit.current_confirmations().get().token)
    return reload(item), ConsignmentDeposit.objects.get(pk=deposit.pk)


def test_taking_an_item_back_from_a_depot_vente(client, member):
    item, _ = deposited_item(member)
    page = html(client.get(reverse("item_detail", args=[item.reference])))
    assert "En dépôt-vente (peut être repris)" in page
    assert reverse("item_take_back", args=[item.reference]) in page
    back_to = StorageLocationFactory()
    url = reverse("item_take_back", args=[item.reference])
    response = client.post(url, {"location": back_to.pk}, follow=True)
    item = reload(item)
    assert item.status == ItemStatus.IN_STOCK
    assert item.current_location == back_to
    assert "Objet repris" in messages_of(response)[0]


def test_a_sold_item_cannot_be_taken_back(client, member):
    item, deposit = deposited_item(member)
    links.confirm_sale(deposit.current_confirmations().get().token, dt.date(2026, 4, 1), 10)
    url = reverse("item_take_back", args=[item.reference])
    response = client.post(url, {"location": StorageLocationFactory().pk}, follow=True)
    assert "This item has been sold" in messages_of(response)[0]


# ====================================== search ================================================


def search_data(**values):
    data = {"p-TOTAL_FORMS": "3", "p-INITIAL_FORMS": "0", "keywords": "", "category": ""}
    data.update(values)
    return data


def test_the_search_page_shows_the_form_and_no_results_at_first(client):
    response = client.get(reverse("search"))
    assert response.context["results"] is None
    assert 'name="p-0-operator"' in html(response)


def test_searching_by_keyword(client):
    chair = ItemFactory(description="chaise de cuisine")
    ItemFactory(description="armoire")
    response = client.get(reverse("search"), search_data(keywords="chaise"))
    assert [i.reference for i in response.context["results"]] == [chair.reference]
    assert chair.reference in html(response)


def test_searching_a_category_includes_its_subcategories(client):
    furniture = CategoryFactory(name="Mobilier")
    seat = ItemFactory(category=CategoryFactory(name="Sièges", parent=furniture))
    ItemFactory(category=CategoryFactory(name="Vêtements"))
    response = client.get(reverse("search"), search_data(category=furniture.pk))
    assert [i.reference for i in response.context["results"]] == [seat.reference]


def test_a_property_typed_in_the_form_is_compared_as_a_number(client):
    wide = ItemFactory(properties={"largeur": 120})
    ItemFactory(properties={"largeur": 80})
    data = search_data(**{"p-0-name": "largeur", "p-0-operator": ">", "p-0-value": "100"})
    response = client.get(reverse("search"), data)
    assert [i.reference for i in response.context["results"]] == [wide.reference]


def test_a_comparison_with_text_shows_the_service_error(client):
    data = search_data(**{"p-0-name": "largeur", "p-0-operator": ">", "p-0-value": "grand"})
    response = client.get(reverse("search"), data)
    assert "needs a number" in html(response)
    assert response.context["results"] is None


def test_nothing_found(client):
    ItemFactory(description="armoire")
    response = client.get(reverse("search"), search_data(keywords="piano"))
    assert "Aucun objet trouvé." in html(response)


def test_an_empty_search_lists_every_item_still_present(client):
    kept = ItemFactory()
    ItemFactory(status=ItemStatus.LEFT)
    response = client.get(reverse("search"), search_data())
    assert [i.reference for i in response.context["results"]] == [kept.reference]


def test_a_shared_address_with_only_keywords_works(client):
    chair = ItemFactory(description="chaise")
    response = client.get(reverse("search"), {"keywords": "chaise"})
    assert [i.reference for i in response.context["results"]] == [chair.reference]


def test_the_page_uses_the_search_service(client, monkeypatch):
    seen = []
    monkeypatch.setattr(SearchService, "search", lambda self, criteria: seen.append(criteria) or [])
    client.get(reverse("search"), search_data(keywords="lit"))
    assert seen == [{"category": None, "keywords": "lit", "properties": []}]


# ================================== redistributions ===========================================


def test_redistributing_starts_with_the_choice_of_destination(client):
    item = ItemFactory()
    page = html(client.get(reverse("redistribution_new", args=[item.reference])))
    for destination in D:
        assert f"?destination={destination}" in page


def destination_data(destination):
    return {
        D.GARDE_MEUBLE: lambda: {"deposit_date": DAY, "collector": BeneficiaryFactory().pk},
        D.BIANNUAL_SALE: lambda: {
            "buyer_name": "Karim",
            "buyer_email": "karim@example.tn",
            "estimated_amount": "40",
            "obtained_amount": "35.500",
        },
        D.DEPOT_VENTE: lambda: {
            "shop": ConsignmentShopFactory().pk,
            "deposit_date": DAY,
            "estimated_amount": "100",
        },
        D.DIRECT_GIFT: lambda: {
            "requester": RequesterFactory().pk,
            "beneficiary": BeneficiaryFactory().pk,
            "request_date": DAY,
        },
    }[destination]()


@pytest.mark.parametrize("destination", list(D))
def test_recording_each_kind_of_redistribution(client, member, destination):
    item = ItemFactory()
    url = reverse("redistribution_new", args=[item.reference])
    assert 'name="destination"' in html(client.get(url, {"destination": destination}))
    data = {"destination": destination, **destination_data(destination)}
    response = client.post(url, data, follow=True)
    redistribution = Redistribution.objects.get().specific()
    assert response.redirect_chain[-1][0] == reverse(
        "redistribution_detail", args=[redistribution.pk]
    )
    assert RedistributionService().destination(redistribution) == destination
    assert redistribution.created_by == member
    assert reload(item).status == ItemStatus.RESERVED
    page = html(response)
    assert "En attente de confirmation" in page
    assert "Redistribution enregistrée" in messages_of(response)[0]


def test_the_amounts_of_a_sale_are_kept(client):
    item = ItemFactory()
    url = reverse("redistribution_new", args=[item.reference])
    client.post(url, {"destination": D.BIANNUAL_SALE, **destination_data(D.BIANNUAL_SALE)})
    sale = Redistribution.objects.get().specific()
    assert sale.obtained_amount == Decimal("35.500")


def test_missing_data_is_shown_on_the_field_and_nothing_is_recorded(client):
    item = ItemFactory()
    url = reverse("redistribution_new", args=[item.reference])
    response = client.post(url, {"destination": D.GARDE_MEUBLE, "deposit_date": DAY})
    page = html(response)
    assert response.status_code == 200
    assert 'class="field has-error"' in page
    assert Redistribution.objects.count() == 0
    assert reload(item).status == ItemStatus.IN_STOCK


def test_a_direct_gift_with_a_transport_asks_the_carriers(client):
    item = ItemFactory()
    carrier = CarrierFactory()
    url = reverse("redistribution_new", args=[item.reference])
    data = {
        "destination": D.DIRECT_GIFT,
        **destination_data(D.DIRECT_GIFT),
        "transport_date": DAY,
        "carriers": [carrier.pk],
    }
    client.post(url, data)
    gift = Redistribution.objects.get().specific()
    assert [c.party_type for c in gift.current_confirmations().order_by("pk")] == [
        PartyType.BENEFICIARY,
        PartyType.CARRIER,
    ]


def test_carriers_without_a_transport_date_are_refused(client):
    item = ItemFactory()
    url = reverse("redistribution_new", args=[item.reference])
    data = {"destination": D.DIRECT_GIFT, **destination_data(D.DIRECT_GIFT)}
    data["carriers"] = [CarrierFactory().pk]
    response = client.post(url, data)
    assert 'class="field has-error"' in html(response)
    assert Redistribution.objects.count() == 0
    assert Transport.objects.count() == 0


def test_a_direct_gift_refused_after_its_transport_was_planned_leaves_no_transport(client):
    item = ItemFactory()
    url = reverse("redistribution_new", args=[item.reference])
    data = {"destination": D.DIRECT_GIFT, "request_date": DAY, "transport_date": DAY}
    response = client.post(url, data)  # no requester, no beneficiary
    assert 'class="field has-error"' in html(response)
    assert Transport.objects.count() == 0


def test_an_item_no_longer_in_stock_goes_back_to_its_sheet(client):
    item = ItemFactory(status=ItemStatus.RESERVED)
    response = client.get(reverse("redistribution_new", args=[item.reference]), follow=True)
    assert response.redirect_chain[-1][0] == reverse("item_detail", args=[item.reference])
    assert "This item is no longer in stock" in messages_of(response)[0]


def test_an_item_taken_meanwhile_is_not_redistributed_twice(client, member):
    item = ItemFactory()
    url = reverse("redistribution_new", args=[item.reference])
    page_data = {"destination": D.GARDE_MEUBLE, **destination_data(D.GARDE_MEUBLE)}
    Item.objects.filter(pk=item.pk).update(status=ItemStatus.RESERVED)
    response = client.post(url, page_data, follow=True)
    assert "This item is no longer in stock" in messages_of(response)[0]


def test_an_unknown_item_cannot_be_redistributed(client):
    assert client.get(reverse("redistribution_new", args=["REF-9999"])).status_code == 404


def test_following_the_redistributions(client, member):
    done = RedistributionService().record(
        member, ItemFactory().reference, D.GARDE_MEUBLE, _typed(destination_data(D.GARDE_MEUBLE))
    )
    for c in done.current_confirmations():
        links.confirm(c.token)
    waiting = RedistributionService().record(
        member, ItemFactory().reference, D.GARDE_MEUBLE, _typed(destination_data(D.GARDE_MEUBLE))
    )
    response = client.get(reverse("redistributions"))
    page = html(response)
    assert [r.pk for r, _ in response.context["rows"]] == [waiting.pk, done.pk]
    assert "Effectuée" in page
    assert "En attente de confirmation" in page
    assert "Garde-meuble (remise à un collecteur)" in page


def test_the_redistribution_sheet_shows_the_answers(client, member):
    garde = RedistributionService().record(
        member, ItemFactory().reference, D.GARDE_MEUBLE, _typed(destination_data(D.GARDE_MEUBLE))
    )
    links.refuse(garde.current_confirmations().get().token, "Pas disponible")
    page = html(client.get(reverse("redistribution_detail", args=[garde.pk])))
    assert "Annulée (refusée)" in page
    assert "Pas disponible" in page
    assert garde.collector.name in page
    assert reload(garde).status == RedistributionStatus.CANCELLED


def test_the_deposit_sheet_shows_the_sale(client, member):
    item, deposit = deposited_item(member)
    page = html(client.get(reverse("redistribution_detail", args=[deposit.pk])))
    assert "en attente de vente" in page
    links.confirm_sale(deposit.current_confirmations().get().token, dt.date(2026, 4, 1), 80)
    page = html(client.get(reverse("redistribution_detail", args=[deposit.pk])))
    assert "vendu le 01/04/2026" in page


@pytest.mark.parametrize("destination", [D.BIANNUAL_SALE, D.DIRECT_GIFT])
def test_each_sheet_shows_its_own_data(client, member, destination):
    redistribution = RedistributionService().record(
        member, ItemFactory().reference, destination, _typed(destination_data(destination))
    )
    page = html(client.get(reverse("redistribution_detail", args=[redistribution.pk])))
    assert ("Karim" if destination == D.BIANNUAL_SALE else redistribution.beneficiary.name) in page


def _typed(data):
    """The page data as RedistributionService takes it (objects and dates, not form strings)."""
    from app.models import Beneficiary, Requester

    typed = dict(data)
    for key, model in (("collector", Beneficiary), ("beneficiary", Beneficiary)):
        if key in typed:
            typed[key] = model.objects.get(pk=typed[key])
    if "requester" in typed:
        typed["requester"] = Requester.objects.get(pk=typed["requester"])
    for key in ("deposit_date", "request_date"):
        if key in typed:
            typed[key] = dt.date.fromisoformat(typed[key])
    for key in ("estimated_amount", "obtained_amount"):
        if key in typed:
            typed[key] = Decimal(typed[key])
    return typed


def test_an_unknown_redistribution_is_a_404(client):
    assert client.get(reverse("redistribution_detail", args=[999])).status_code == 404


def test_the_redistribution_list_is_empty_at_first(client):
    assert "Aucune redistribution." in html(client.get(reverse("redistributions")))


# =================================== administration ===========================================


def test_a_member_cannot_manage_accounts(client):
    assert client.get(reverse("administration")).status_code == 403
    data = {"username": "x", "full_name": "X", "password": "good-password-1"}
    assert client.post(reverse("account_create"), data).status_code == 403
    assert not Member.objects.filter(username="x").exists()


def test_the_administrator_sees_the_accounts(admin_client, member):
    page = html(admin_client.get(reverse("administration")))
    assert "sami" in page
    assert "Administrateur" in page
    assert reverse("account_deactivate", args=[member.pk]) in page


def test_the_administrator_creates_an_account(admin_client):
    data = {
        "username": "leila",
        "full_name": "Leila Ben Ali",
        "password": "good-password-1",
        "email": "leila@example.tn",
    }
    response = admin_client.post(reverse("account_create"), data, follow=True)
    leila = Member.objects.get(username="leila")
    assert leila.full_name == "Leila Ben Ali"
    assert leila.check_password("good-password-1")
    assert not leila.is_staff
    assert "Compte « leila » créé." in messages_of(response)[0]


def test_a_taken_username_is_shown_on_its_field(admin_client, member):
    data = {"username": "sami", "full_name": "Someone", "password": "good-password-1"}
    response = admin_client.post(reverse("account_create"), data)
    assert response.context["form"].errors["username"] == ["This username is already taken."]
    assert Member.objects.filter(username="sami").count() == 1


def test_the_password_rules_are_shown(admin_client):
    data = {"username": "leila", "full_name": "Someone", "password": "123"}
    response = admin_client.post(reverse("account_create"), data)
    assert response.status_code == 200
    assert response.context["form"].non_field_errors()  # Django's messages (in French)
    assert not Member.objects.filter(username="leila").exists()


def test_deactivating_and_reactivating_an_account(admin_client, member):
    member_browser = HttpsClient()
    member_browser.post(reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD})
    admin_client.post(reverse("account_deactivate", args=[member.pk]))
    assert reload(member).is_active is False
    assert member_browser.get(reverse("home")).status_code == 302  # its session is closed
    admin_client.post(reverse("account_reactivate", args=[member.pk]))
    assert reload(member).is_active is True


def test_an_unknown_account_is_a_404(admin_client):
    assert admin_client.post(reverse("account_deactivate", args=[999])).status_code == 404


# ===================================== confirmations ==========================================


def test_the_confirmation_states_follow_the_answers(client, member):
    offer = complete_offer(transport_needed=False, created_by=member)
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    offer = reload(offer)
    links.confirm(offer.current_confirmations().get().token)
    page = html(client.get(reverse("offer_detail", args=[offer.reference])))
    assert "Confirmée (en attente de livraison)" in page
    assert offer.current_confirmations().get().status == ConfirmationStatus.CONFIRMED
    assert "Confirmé" in page


def test_a_garde_meuble_departure_needs_its_collector(client):
    """The collector list comes from the beneficiaries."""
    item = ItemFactory()
    beneficiary = BeneficiaryFactory(name="Leila")
    url = reverse("redistribution_new", args=[item.reference])
    page = html(client.get(url, {"destination": D.GARDE_MEUBLE}))
    assert "Leila" in page
    client.post(
        url, {"destination": D.GARDE_MEUBLE, "deposit_date": DAY, "collector": beneficiary.pk}
    )
    assert GardeMeubleDeparture.objects.get().collector == beneficiary


# ================================ reading what is typed =======================================


@pytest.mark.parametrize(
    ("text", "value"),
    [("120", 120), (" 1.5 ", 1.5), ("bois", "bois"), ("nan", "nan"), ("1,5", "1,5"), ("", "")],
)
def test_a_typed_value_becomes_a_number_only_when_it_is_one(text, value):
    from app.forms import parse_value

    assert parse_value(text) == value
    assert type(parse_value(text)) is type(value)


def test_properties_skip_blank_lines():
    from app.forms import parse_properties

    assert parse_properties("largeur: 120\n\n  \ncouleur : rouge") == {
        "largeur": 120,
        "couleur": "rouge",
    }


# ================================ smaller paths of the pages ==================================


def test_the_decision_keeps_the_acceptance_date_and_the_vehicles(client):
    from tests.factories import VehicleFactory

    offer = complete_offer()
    van = VehicleFactory()
    data = accept_data(StorageLocationFactory(), [CarrierFactory()])
    data.update({"acceptance_date": "2026-03-05", "vehicles": [van.pk]})
    client.post(reverse("offer_decide", args=[offer.reference]), data)
    offer = reload(offer)
    assert offer.acceptance_date == dt.date(2026, 3, 5)
    assert list(offer.transport.vehicles.all()) == [van]


def test_a_deactivated_member_cannot_add_a_line_through_the_service():
    from django.core.exceptions import PermissionDenied

    offer = complete_offer()
    with pytest.raises(PermissionDenied):
        OfferService().add_line(MemberFactory(is_active=False), offer.reference, {"nature": "x"})


def test_a_redistribution_without_destination_has_no_destination_name(member):
    bare = Redistribution(created_by=member, item=ItemFactory())
    with pytest.raises(ValueError):
        RedistributionService().destination(bare)


def test_an_item_reserved_while_the_form_is_sent_goes_back_to_its_sheet(client, monkeypatch):
    from app.exceptions import InvalidItemState

    def taken(self, *args):
        raise InvalidItemState("This item is no longer in stock")

    item = ItemFactory()
    monkeypatch.setattr(RedistributionService, "record", taken)
    url = reverse("redistribution_new", args=[item.reference])
    data = {"destination": D.GARDE_MEUBLE, **destination_data(D.GARDE_MEUBLE)}
    response = client.post(url, data, follow=True)
    assert response.redirect_chain[-1][0] == reverse("item_detail", args=[item.reference])
    assert "This item is no longer in stock" in messages_of(response)[0]
