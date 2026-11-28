"""Step 1: classes with no rules (data only), alone and together."""

import datetime as dt

import pytest
from django.db import IntegrityError
from django.db.models import ProtectedError

from app.enums import LocationKind, RequesterKind
from app.models import (
    Beneficiary,
    Carrier,
    Category,
    ConsignmentShop,
    Donor,
    Offer,
    Requester,
    StorageLocation,
    Transport,
    Vehicle,
)
from tests.factories import (
    BeneficiaryFactory,
    CarrierFactory,
    CategoryFactory,
    ConsignmentShopFactory,
    DonorFactory,
    MemberFactory,
    RequesterFactory,
    StorageLocationFactory,
    TransportFactory,
    VehicleFactory,
)

pytestmark = pytest.mark.django_db


# --- save and read back -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("factory", "model"),
    [
        (CategoryFactory, Category),
        (StorageLocationFactory, StorageLocation),
        (ConsignmentShopFactory, ConsignmentShop),
        (CarrierFactory, Carrier),
        (VehicleFactory, Vehicle),
        (TransportFactory, Transport),
        (DonorFactory, Donor),
        (RequesterFactory, Requester),
        (BeneficiaryFactory, Beneficiary),
    ],
)
def test_factory_object_is_saved_and_read_back(factory, model):
    obj = factory()
    reloaded = model.objects.get(pk=obj.pk)
    assert reloaded == obj
    assert str(reloaded)


# --- Category -----------------------------------------------------------------------------


def test_subcategories_returns_only_direct_children():
    furniture = CategoryFactory(name="Furniture")
    chairs = CategoryFactory(name="Chairs", parent=furniture)
    tables = CategoryFactory(name="Tables", parent=furniture)
    CategoryFactory(name="Armchairs", parent=chairs)  # grandchild: not direct
    assert set(furniture.subcategories()) == {chairs, tables}


def test_category_without_children_has_no_subcategories():
    assert list(CategoryFactory().subcategories()) == []


def test_root_category_has_no_parent():
    assert CategoryFactory().parent is None


def test_category_with_subcategories_cannot_be_deleted():
    parent = CategoryFactory()
    CategoryFactory(parent=parent)
    with pytest.raises(ProtectedError):
        parent.delete()


# --- StorageLocation and ConsignmentShop --------------------------------------------------


def test_storage_location_kind():
    place = StorageLocationFactory(kind=LocationKind.GARDE_MEUBLE)
    assert StorageLocation.objects.get(pk=place.pk).kind == "GARDE_MEUBLE"


def test_items_in_stock_is_left_for_step_6():
    with pytest.raises(NotImplementedError):
        StorageLocationFactory().items_in_stock()


def test_consignment_shop_is_also_a_storage_location():
    shop = ConsignmentShopFactory()
    place = StorageLocation.objects.get(pk=shop.pk)
    assert place.name == shop.name
    assert place.consignmentshop == shop
    assert isinstance(shop, StorageLocation)


def test_consignment_shop_defaults_to_depot_vente_kind():
    assert ConsignmentShopFactory().kind == LocationKind.DEPOT_VENTE


def test_pending_sales_is_left_for_step_7():
    with pytest.raises(NotImplementedError):
        ConsignmentShopFactory().pending_sales()


# --- Carrier, Vehicle, Transport ----------------------------------------------------------


def test_transport_with_two_carriers_and_one_vehicle():
    transport = TransportFactory()
    c1, c2, van = CarrierFactory(), CarrierFactory(), VehicleFactory()
    transport.add_carrier(c1)
    transport.add_carrier(c2)
    transport.add_vehicle(van)
    reloaded = Transport.objects.get(pk=transport.pk)
    assert set(reloaded.carriers.all()) == {c1, c2}
    assert list(reloaded.vehicles.all()) == [van]


def test_adding_the_same_carrier_twice_keeps_one_entry():
    transport, carrier = TransportFactory(), CarrierFactory()
    transport.add_carrier(carrier)
    transport.add_carrier(carrier)
    assert transport.carriers.count() == 1


def test_adding_the_same_vehicle_twice_keeps_one_entry():
    transport, van = TransportFactory(), VehicleFactory()
    transport.add_vehicle(van)
    transport.add_vehicle(van)
    assert transport.vehicles.count() == 1


def test_a_carrier_can_serve_several_transports():
    carrier = CarrierFactory()
    t1, t2 = TransportFactory(), TransportFactory(date=dt.date(2026, 2, 1))
    t1.add_carrier(carrier)
    t2.add_carrier(carrier)
    assert carrier.transport_set.count() == 2


def test_add_carrier_rejects_a_wrong_object():
    with pytest.raises(TypeError):
        TransportFactory().add_carrier(VehicleFactory())


def test_vehicle_plate_number_is_unique():
    VehicleFactory(plate_number="123 TUN 4567")
    with pytest.raises(IntegrityError):
        VehicleFactory(plate_number="123 TUN 4567")


# --- Donor, Requester, Beneficiary --------------------------------------------------------


def test_donor_without_offer_has_no_offers():
    assert list(DonorFactory().offers()) == []


def test_donor_offers_lists_only_its_own_offers():
    member = MemberFactory()
    donor, other = DonorFactory(), DonorFactory()
    mine = Offer.objects.create(created_by=member, donor=donor)
    Offer.objects.create(created_by=member, donor=other)
    assert list(donor.offers()) == [mine]


def test_requester_kinds():
    org = RequesterFactory(kind=RequesterKind.ORGANISATION)
    person = RequesterFactory(kind=RequesterKind.INDIVIDUAL)
    assert Requester.objects.get(pk=org.pk).kind == "ORGANISATION"
    assert Requester.objects.get(pk=person.pk).kind == "INDIVIDUAL"


def test_beneficiary_keeps_its_contact_details():
    b = BeneficiaryFactory(name="Sami", phone="55 123 456", address="Sousse")
    reloaded = Beneficiary.objects.get(pk=b.pk)
    assert (reloaded.name, reloaded.phone, reloaded.address) == ("Sami", "55 123 456", "Sousse")


@pytest.mark.parametrize(
    "factory", [DonorFactory, BeneficiaryFactory, CarrierFactory, ConsignmentShopFactory]
)
def test_the_parties_that_confirm_have_an_email_address(factory):
    obj = factory(email="someone@example.tn")
    assert type(obj).objects.get(pk=obj.pk).email == "someone@example.tn"
