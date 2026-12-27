"""Fill a development database with demo data, to click through the web pages.

Development only: refuses to run unless DEBUG=1. Safe to run twice (it does nothing if the demo
members already exist; use --reset to wipe the demo database first, SQLite only).

The password of the demo accounts is DEMO_PASSWORD, or "demo-password-1" when it is not set.
"""

from __future__ import annotations

import datetime as dt
import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from app import clock
from app.enums import LocationKind, RequesterKind
from app.models import (
    Beneficiary,
    Carrier,
    Category,
    Confirmation,
    ConsignmentShop,
    Item,
    Member,
    ReferenceCounter,
    Requester,
    StorageLocation,
    Transport,
    Vehicle,
)
from app.services.confirmation_service import ConfirmationService
from app.services.offer_service import OfferService


class Command(BaseCommand):
    help = "Create demo members, reference data, offers and stock (development only)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Flush the database first.")
        parser.add_argument(
            "--items",
            type=int,
            default=0,
            help="Also add this many items in stock (to measure the response times).",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DEBUG=1 (development machine).")
        if options["reset"]:
            if connection.vendor != "sqlite":
                raise CommandError("--reset only works on the SQLite demo database.")
            from django.core.management import call_command

            call_command("flush", interactive=False, verbosity=0)
        if Member.objects.filter(username="admin").exists():
            self.stdout.write("Demo data already there (use --reset to start over).")
            return

        # A known password for demos only (never in production: DEBUG is checked above).
        password = os.environ.get("DEMO_PASSWORD") or "demo-password-1"
        Member.objects.create_superuser(
            "admin", password=password, full_name="Demo Admin", email="admin@example.tn"
        )
        member = Member.objects.create_user(
            "member", password=password, full_name="Demo Member", email="member@example.tn"
        )

        furniture = Category.objects.create(name="Furniture")
        Category.objects.create(name="Chairs", parent=furniture)
        clothes = Category.objects.create(name="Clothes")
        appliances = Category.objects.create(name="Appliances")
        store = StorageLocation.objects.create(
            name="Garde-meuble Tunis",
            address="12 rue de la Liberté, Tunis",
            kind=LocationKind.GARDE_MEUBLE,
        )
        StorageLocation.objects.create(
            name="Garde-meuble Sfax",
            address="5 rue des Jasmins, Sfax",
            kind=LocationKind.GARDE_MEUBLE,
        )
        ConsignmentShop.objects.create(
            name="Dépôt-vente Carthage",
            address="3 avenue Habib Bourguiba, Tunis",
            phone="71 000 001",
            email="shop@example.tn",
        )
        carrier = Carrier.objects.create(
            name="Ali Carrier", phone="20 000 001", email="carrier@example.tn"
        )
        vehicle = Vehicle.objects.create(plate_number="123 TUN 4567", type="van")
        Beneficiary.objects.create(
            name="Sana Family", phone="55 000 001", email="sana@example.tn", address="Sousse"
        )
        Requester.objects.create(name="Local School", kind=RequesterKind.ORGANISATION)

        offers = OfferService()
        # 1. In progress and incomplete: accepting it shows what is missing.
        offers.create_offer(
            member,
            {"name": "Mounir Ben Salah", "phone": "22 111 111", "email": "mounir@example.tn"},
            [{"category": clothes, "nature": "winter coats", "quantity": 5}],
        )
        # 2. In progress and ready to accept (transport planned).
        ready = offers.create_offer(
            member,
            {"name": "Leila Trabelsi", "phone": "22 222 222", "email": "leila@example.tn"},
            [{"category": appliances, "nature": "washing machine", "quantity": 1}],
        )
        transport = Transport.objects.create(date=clock.today() + dt.timedelta(days=3))
        transport.add_carrier(carrier)
        transport.add_vehicle(vehicle)
        ready.planned_location, ready.transport = store, transport
        ready.save()
        # 3. Accepted, waiting for the confirmation links (emails are printed in the console).
        waiting = offers.create_offer(
            member,
            {"name": "Karim Jlassi", "phone": "22 333 333", "email": "karim@example.tn"},
            [{"category": furniture, "nature": "wardrobe", "quantity": 1}],
            transport_needed=False,
        )
        waiting.planned_location = store
        waiting.save()
        waiting.accept(member)
        # 4. Received: the donor confirmed and brought the items, so they are in stock.
        received = offers.create_offer(
            member,
            {"name": "Nadia Hamdi", "phone": "22 444 444", "email": "nadia@example.tn"},
            [
                {"category": furniture, "nature": "kitchen chair", "quantity": 4},
                {"category": clothes, "nature": "children jackets", "quantity": 3},
            ],
            transport_needed=False,
        )
        received.planned_location = store
        received.save()
        received.accept(member)
        token = Confirmation.objects.get(order=received).token
        ConfirmationService().confirm(token)
        offers.confirm_receipt(member, received.pk)

        if options["items"] > 0:
            _add_bulk_items(options["items"], received.lines.order_by("pk").first())
            self.stdout.write(f"  {options['items']} more items in stock.")

        link = Confirmation.objects.get(order=waiting).token
        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write(f"  Administrator: admin / {password}")
        self.stdout.write(f"  Member:        member / {password}")
        self.stdout.write(
            f"  Donor link of the waiting offer: {settings.CONFIRMATION_LINK_BASE_URL}{link}"
        )


def _add_bulk_items(count, line):
    """Volume data only: items written in bulk, without their history."""
    categories = list(Category.objects.order_by("pk"))
    places = list(StorageLocation.objects.order_by("pk"))
    first = ReferenceCounter.next_value("item")
    Item.objects.bulk_create(
        (
            Item(
                reference=f"REF-{first + n:04d}",
                category=categories[n % len(categories)],
                description=f"bulk item {n}",
                properties={"width": (n % 20) / 10},
                current_location=places[n % len(places)],
                line=line,
            )
            for n in range(count)
        ),
        batch_size=1000,
    )
    ReferenceCounter.objects.filter(name="item").update(last_value=first + count - 1)
