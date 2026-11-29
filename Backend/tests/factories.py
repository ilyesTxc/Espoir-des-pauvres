"""factory_boy factories. One factory per class is added with the step that implements it."""

import datetime as dt

import factory
from django.contrib.auth.hashers import make_password

from app import clock
from app.enums import LocationKind, NotificationKind, PartyType, RequesterKind
from app.models import (
    Beneficiary,
    Carrier,
    Category,
    Confirmation,
    ConsignmentShop,
    Donor,
    Item,
    Member,
    Notification,
    Offer,
    OfferLine,
    Order,
    Requester,
    StorageLocation,
    Transport,
    Vehicle,
)


class CategoryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f"Category {n}")
    parent = None


class StorageLocationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = StorageLocation

    name = factory.Sequence(lambda n: f"Garde-meuble {n}")
    address = factory.Sequence(lambda n: f"{n} rue de la Liberté, Tunis")
    kind = LocationKind.GARDE_MEUBLE


class ConsignmentShopFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ConsignmentShop

    name = factory.Sequence(lambda n: f"Dépôt-vente {n}")
    address = factory.Sequence(lambda n: f"{n} avenue Habib Bourguiba, Tunis")
    phone = factory.Sequence(lambda n: f"71 000 {n:03d}")
    email = factory.Sequence(lambda n: f"shop{n}@example.tn")


class CarrierFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Carrier

    name = factory.Sequence(lambda n: f"Carrier {n}")
    phone = factory.Sequence(lambda n: f"20 000 {n:03d}")
    email = factory.Sequence(lambda n: f"carrier{n}@example.tn")


class VehicleFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Vehicle

    plate_number = factory.Sequence(lambda n: f"{100 + n} TUN {1000 + n}")
    type = "van"


class TransportFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Transport

    date = dt.date(2026, 3, 15)  # after the request dates of the tests (CR-11, Step 17c)


class DonorFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Donor

    name = factory.Sequence(lambda n: f"Donor {n}")
    phone = factory.Sequence(lambda n: f"22 000 {n:03d}")
    email = factory.Sequence(lambda n: f"donor{n}@example.tn")
    address = factory.Sequence(lambda n: f"{n} rue des Jasmins, Sfax")


class RequesterFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Requester

    name = factory.Sequence(lambda n: f"Requester {n}")
    kind = RequesterKind.ORGANISATION


class BeneficiaryFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Beneficiary

    name = factory.Sequence(lambda n: f"Beneficiary {n}")
    phone = factory.Sequence(lambda n: f"55 000 {n:03d}")
    email = factory.Sequence(lambda n: f"beneficiary{n}@example.tn")
    address = factory.Sequence(lambda n: f"{n} rue de Carthage, Sousse")


DEFAULT_PASSWORD = "correct-horse-1"
# The default date of a test offer, before the acceptance dates used by the tests.
OFFERS_FROM = dt.date(2026, 1, 2)


class MemberFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Member

    username = factory.Sequence(lambda n: f"member{n}")
    full_name = factory.Sequence(lambda n: f"Member {n}")
    phone = factory.Sequence(lambda n: f"98 000 {n:03d}")
    email = factory.Sequence(lambda n: f"member{n}@example.tn")
    password = factory.LazyFunction(lambda: make_password(DEFAULT_PASSWORD))


class OrderFactory(factory.django.DjangoModelFactory):
    """A plain order (the base table). Offers and redistributions get their own factories later."""

    class Meta:
        model = Order

    created_by = factory.SubFactory(MemberFactory)


class ConfirmationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Confirmation

    order = factory.SubFactory(OrderFactory)
    party_type = PartyType.DONOR
    party_name = factory.Sequence(lambda n: f"Party {n}")
    contact = factory.Sequence(lambda n: f"party{n}@example.tn")


class NotificationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Notification

    recipient = factory.SubFactory(MemberFactory)
    kind = NotificationKind.REFUSAL
    title = factory.Sequence(lambda n: f"Notice {n}")
    message = "Something happened."


class OfferFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Offer

    created_by = factory.SubFactory(MemberFactory)
    donor = factory.SubFactory(DonorFactory)
    # The tests accept offers at dates of 2026 (freeze_time): an offer is never dated after its
    # acceptance (CR-11, Step 17c). A test frozen before 2026 gets the frozen day.
    reception_date = factory.LazyFunction(lambda: min(clock.today(), OFFERS_FROM))


class OfferLineFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = OfferLine

    offer = factory.SubFactory(OfferFactory)
    category = factory.SubFactory(CategoryFactory)
    nature = "chair"
    quantity = 1


def complete_offer(carriers=1, **offer_fields):
    """An IN_PROGRESS offer that has everything needed to be accepted:
    a line, a planned storage place, and a transport with `carriers` carriers
    (`transport_needed=False` gives an offer without transport instead)."""
    offer = OfferFactory(**offer_fields)
    OfferLineFactory(offer=offer)
    offer.planned_location = StorageLocationFactory()
    if offer.transport_needed:
        transport = TransportFactory()
        for _ in range(carriers):
            transport.add_carrier(CarrierFactory())
        offer.transport = transport
    offer.save()
    return offer


class ItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Item

    reference = factory.LazyFunction(Item.generate_reference)
    category = factory.SubFactory(CategoryFactory)
    description = "kitchen chair"
    current_location = factory.SubFactory(StorageLocationFactory)
    line = factory.SubFactory(OfferLineFactory)
