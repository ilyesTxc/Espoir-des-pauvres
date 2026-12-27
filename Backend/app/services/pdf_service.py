"""Business service: the printed documents (A4 PDF), made with reportlab.

Every document has the name of the association in its header (ASSOCIATION_NAME), its own title,
and the print date and page number in its footer. Documents of the design:
- offers (use case "Print offer documents"): `tracking_sheet` (the offer sheet),
  `reception_sheet` (the reception shuttle sheet, CR-08),
  `referencing_sheet` (the references of the items created at delivery), `item_sheet` (the A4
  item sheets, activity diagram 2);
- stock (use case "Print stock documents"): `stock_sheet`, `item_sheet`;
- redistributions: `shuttle_sheet` (sequence diagram 3, activity diagram 3);
- statistics: `statistics_report(year, sections)` (sequence diagram 5) and `annual_report` (use case
  "Archive year + annual report").

Each method returns the PDF as bytes. The page layout (styles, header, footer, tables) is in
pdf_layout.py.
"""

from __future__ import annotations

from django.conf import settings
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, Spacer

from app.labels import label
from app.models import (
    BiannualSale,
    ConsignmentDeposit,
    DirectGift,
    GardeMeubleDeparture,
    Item,
)
from app.models.item import BY_REFERENCE
from app.services import pdf_layout as layout
from app.services.pdf_layout import STYLES

DESTINATION_OF = {
    GardeMeubleDeparture: "GARDE_MEUBLE",
    BiannualSale: "BIANNUAL_SALE",
    ConsignmentDeposit: "DEPOT_VENTE",
    DirectGift: "DIRECT_GIFT",
}


class PdfService:
    """Business service: the A4 PDF documents (see the module docstring)."""

    # --- offers --------------------------------------------------------------------------

    def tracking_sheet(self, offer) -> bytes:
        """The offer sheet: donor, offered items, acceptance details, confirmations and the items
        created at delivery.

        TODO(question): "tracking sheet" (fiche de suivi) is read as the sheet of the offer from
        its record to its delivery. Is that the paper sheet the team means?
        """
        doc = layout.Document(f"Tracking sheet - offer {offer.reference}")
        doc.add(Paragraph(f"Offer {layout.text(offer.reference)}", STYLES["title"]))
        doc.add(
            layout.facts(
                [
                    ("Status", label(offer.status, "offer")),
                    ("Received on", offer.reception_date),
                    ("Accepted on", offer.acceptance_date),
                    (
                        "Planned storage place",
                        offer.planned_location.name if offer.planned_location_id else None,
                    ),
                    ("Transport", _transport(offer.transport, needed=offer.transport_needed)),
                ]
            )
        )
        donor = offer.donor
        doc.section("Donor")
        doc.add(
            layout.facts(
                [
                    ("Name", donor.name),
                    ("Phone", donor.phone),
                    ("Email", donor.email),
                    ("Address", donor.address),
                ]
            )
        )
        doc.section("Offered items")
        doc.add(
            layout.table(
                ["Category", "Nature", "Quantity", "Description", "Properties"],
                [
                    [
                        line.category.name,
                        line.nature,
                        line.quantity,
                        line.description,
                        _properties(line.properties),
                    ]
                    for line in offer.lines.select_related("category").order_by("pk")
                ],
                [0.18, 0.2, 0.1, 0.27, 0.25],
            )
        )
        doc.section("Confirmations")
        doc.add(_confirmations(offer))
        items = list(Item.objects.filter(line__offer=offer).order_by(*BY_REFERENCE))
        if items:
            doc.section("Items that entered the stock")
            doc.add(
                layout.table(
                    ["Reference", "Description", "Place", "Status"],
                    [
                        [
                            i.reference,
                            i.description,
                            i.current_location.name,
                            label(i.status, "item"),
                        ]
                        for i in items
                    ],
                    [0.18, 0.42, 0.22, 0.18],
                )
            )
        return doc.pdf()

    def reception_sheet(self, offer) -> bytes:
        """The reception shuttle sheet of an offer (F1.6, US11; content decided by the team on
        2026-11-29, CR-08): the reference, the donor, the carriers and the date of the transport,
        the lines (nature, quantity, description) and the signature boxes of the donor, the
        carrier and the association member."""
        doc = layout.Document(f"Reception shuttle sheet - offer {offer.reference}")
        doc.add(
            Paragraph(f"Reception shuttle sheet {layout.text(offer.reference)}", STYLES["title"])
        )
        transport = offer.transport if offer.transport_needed else None
        carriers = transport.carriers.order_by("name") if transport is not None else []
        doc.add(
            layout.facts(
                [
                    ("Offer", offer.reference),
                    ("Received on", offer.reception_date),
                    (
                        "Planned storage place",
                        offer.planned_location.name if offer.planned_location_id else None,
                    ),
                ]
            )
        )
        doc.section("Donor")
        donor = offer.donor
        doc.add(
            layout.facts([("Name", donor.name), ("Phone", donor.phone), ("Address", donor.address)])
        )
        doc.section("Transport")
        if not offer.transport_needed:
            doc.add(Paragraph("No transport: the donor brings the items.", STYLES["body"]))
        else:
            doc.add(
                layout.facts(
                    [
                        ("Date", transport.date if transport is not None else "Not planned yet"),
                        ("Carriers", ", ".join(c.name for c in carriers) or None),
                    ]
                )
            )
        doc.section("Items")
        doc.add(
            layout.table(
                ["Nature", "Quantity", "Description"],
                [
                    [line.nature, line.quantity, line.description]
                    for line in offer.lines.order_by("pk")
                ],
                [0.3, 0.12, 0.58],
            )
        )
        doc.section("Signatures")
        doc.add(layout.signatures(["Donor", "Carrier", "Association member"]))
        return doc.pdf()

    def referencing_sheet(self, offer) -> bytes:
        """The references given to the items of the offer at delivery (one item per unit).

        TODO(question): "referencing sheet" (fiche de référencement) is read as the list of the new
        references, to write them on the items. Is that what the paper process needs?
        """
        doc = layout.Document(f"Referencing sheet - offer {offer.reference}")
        doc.add(Paragraph(f"Referencing of offer {layout.text(offer.reference)}", STYLES["title"]))
        doc.add(Paragraph(f"Donor: {layout.text(offer.donor.name)}", STYLES["body"]))
        items = Item.objects.filter(line__offer=offer).select_related(
            "category", "current_location"
        )
        rows = [
            [
                item.reference,
                item.category.name,
                item.description,
                item.current_location.name,
                item.entry_date,
            ]
            for item in items.order_by(*BY_REFERENCE)
        ]
        doc.add(Spacer(1, 4 * mm))
        if rows:
            doc.add(
                layout.table(
                    ["Reference", "Category", "Description", "Place", "Entered on"],
                    rows,
                    [0.17, 0.18, 0.35, 0.18, 0.12],
                )
            )
        else:
            doc.add(
                Paragraph(
                    "No item yet: the items are created when the delivery is confirmed.",
                    STYLES["note"],
                )
            )
        return doc.pdf()

    def item_sheet(self, *items) -> bytes:
        """The A4 sheet of each item (activity diagram 2): reference, description, properties,
        place, state and history. One page per item. Raises ValueError without an item."""
        if not items:
            raise ValueError("No item to print.")
        title = f"Item sheet {items[0].reference}" if len(items) == 1 else "Item sheets"
        doc = layout.Document(title)
        for index, item in enumerate(items):
            if index:
                doc.add(PageBreak())
            doc.add(Paragraph(layout.text(item.reference), STYLES["big"]))
            doc.add(
                layout.facts(
                    [
                        ("Category", item.category.name),
                        ("Description", item.description),
                        ("Status", label(item.status, "item")),
                        ("Place", item.current_location.name),
                        ("Entered on", item.entry_date),
                        ("Offer", item.line.offer.reference),
                    ]
                )
            )
            if item.properties:
                doc.section("Properties")
                doc.add(layout.facts(list(item.properties.items())))
            doc.section("History")
            doc.add(
                layout.table(
                    ["Date", "Event", "Detail", "By"],
                    [
                        [e.date_time, label(e.event_type, "event"), e.description, _done_by(e)]
                        for e in item.history().select_related("member", "confirmation")
                    ],
                    [0.18, 0.2, 0.4, 0.22],
                )
            )
        return doc.pdf()

    # --- stock ---------------------------------------------------------------------------

    def stock_sheet(self, places) -> bytes:
        """The stock by place: `places` is a list of (StorageLocation, items), as
        StockService.stock_by_place gives it."""
        places = list(places)
        doc = layout.Document("Stock report")
        doc.add(Paragraph("Stock report", STYLES["title"]))
        total = sum(len(items) for _, items in places)
        doc.add(Paragraph(f"{total} item(s) present in {len(places)} place(s).", STYLES["body"]))
        for place, items in places:
            doc.section(f"{place.name} ({label(place.kind, 'location')}) - {len(items)} item(s)")
            doc.add(
                layout.table(
                    ["Reference", "Category", "Description", "Status"],
                    [
                        [i.reference, i.category.name, i.description, label(i.status, "item")]
                        for i in items
                    ],
                    [0.17, 0.2, 0.43, 0.2],
                )
            )
        return doc.pdf()

    # --- redistributions -----------------------------------------------------------------

    def shuttle_sheet(self, redistribution) -> bytes:
        """The shuttle sheet of a redistribution (sequence diagram 3): the item, where it goes,
        the receiving party and the state of the confirmations.

        TODO(question): should the paper shuttle sheet have signature boxes (association, person
        who receives the item)? None today.
        """
        redistribution = redistribution.specific()
        destination = next(
            (d for cls, d in DESTINATION_OF.items() if isinstance(redistribution, cls)), None
        )
        doc = layout.Document(f"Shuttle sheet - redistribution {redistribution.label}")
        doc.add(Paragraph(f"Shuttle sheet {layout.text(redistribution.label)}", STYLES["title"]))
        item = redistribution.item
        doc.add(
            layout.facts(
                [
                    ("Destination", label(destination, "destination")),
                    ("Status", label(redistribution.status, "redistribution")),
                    ("Date", redistribution.date),
                    ("Item", f"{item.reference} - {item.description}"),
                    ("Category", item.category.name),
                    ("Current place", item.current_location.name),
                    ("Original offer", item.line.offer.reference),
                ]
            )
        )
        doc.section("Destination")
        doc.add(layout.facts(_destination_rows(redistribution)))
        doc.section("Confirmations")
        doc.add(_confirmations(redistribution))
        return doc.pdf()

    # --- statistics ----------------------------------------------------------------------

    def statistics_report(self, year: int, sections) -> bytes:
        """The statistics of a year, all or the chosen part (sequence diagram 5).

        `sections` is a list of (title, column names, rows); computing them is StatisticsService's
        job (a later step). An empty list prints a report that says no part was chosen.
        """
        doc = layout.Document(f"Statistics {year}")
        doc.add(Paragraph(f"Statistics of the year {year}", STYLES["title"]))
        _add_sections(doc, sections)
        return doc.pdf()

    def annual_report(self, year: int, sections) -> bytes:
        """The annual report of a year (use case "Archive year + annual report"), with its
        statistics `sections` (as for statistics_report).

        TODO(question): what must the annual report contain besides the statistics (activities,
        word of the president, accounts)? Today: a title, the period and the sections.
        """
        doc = layout.Document(f"Annual report {year}")
        doc.add(Paragraph(f"Annual report {year}", STYLES["title"]))
        doc.add(
            Paragraph(
                f"{layout.text(settings.ASSOCIATION_NAME)} - "
                f"activity from 01/01/{year} to 31/12/{year}.",
                STYLES["body"],
            )
        )
        _add_sections(doc, sections)
        return doc.pdf()


def _add_sections(doc: layout.Document, sections) -> None:
    sections = list(sections or [])
    if not sections:
        doc.add(Paragraph("No part of the statistics was chosen.", STYLES["note"]))
    for title, headers, rows in sections:
        doc.section(title)
        doc.add(layout.table(list(headers), [list(row) for row in rows]))


def _properties(properties) -> str:
    if not properties:
        return ""
    return "\n".join(f"{name}: {value}" for name, value in properties.items())


def _transport(transport, *, needed: bool = True) -> str | None:
    if not needed:
        return "No: the donor brings the items"
    if transport is None:
        return "Needed, not planned yet"
    carriers = ", ".join(c.name for c in transport.carriers.order_by("name")) or "no carrier"
    vehicles = ", ".join(v.plate_number for v in transport.vehicles.order_by("plate_number"))
    text = f"on {transport.date.strftime('%d/%m/%Y')} - {carriers}"
    return f"{text} ({vehicles})" if vehicles else text


def _confirmations(order):
    return layout.table(
        ["Party", "Name", "Status", "Answered on", "Expires on"],
        [
            [
                label(c.party_type, "party"),
                c.party_name,
                label(c.status, "confirmation"),
                c.answered_at,
                c.expires_at,
            ]
            for c in order.current_confirmations().order_by("pk")
        ],
        [0.17, 0.27, 0.16, 0.2, 0.2],
    )


def _done_by(event) -> str | None:
    if event.member_id:
        return str(event.member)
    if event.confirmation_id:
        party = label(event.confirmation.party_type, "party")
        return f"{party} {event.confirmation.party_name}"
    return None


def _destination_rows(redistribution) -> list[tuple[str, object]]:
    if isinstance(redistribution, GardeMeubleDeparture):
        return [
            ("Hand-over date", redistribution.deposit_date),
            ("Collector", redistribution.collector.name),
            ("Phone", redistribution.collector.phone),
        ]
    if isinstance(redistribution, BiannualSale):
        return [
            ("Buyer", redistribution.buyer_name),
            ("Phone", redistribution.buyer_phone),
            ("Estimated amount", f"{redistribution.estimated_amount} DT"),
            ("Obtained amount", f"{redistribution.obtained_amount} DT"),
        ]
    if isinstance(redistribution, ConsignmentDeposit):
        sale = (
            f"on {redistribution.sale_date.strftime('%d/%m/%Y')}, {redistribution.paid_amount} DT"
            if redistribution.sale_date
            else None
        )
        return [
            ("Dépôt-vente", redistribution.shop.name),
            ("Phone", redistribution.shop.phone),
            ("Address", redistribution.shop.address),
            ("Deposit date", redistribution.deposit_date),
            ("Estimated amount", f"{redistribution.estimated_amount} DT"),
            ("Sale", sale),
        ]
    if isinstance(redistribution, DirectGift):
        rows = [
            ("Requester", redistribution.requester.name),
            ("Beneficiary", redistribution.beneficiary.name),
            ("Phone", redistribution.beneficiary.phone),
            ("Address", redistribution.beneficiary.address),
            ("Request date", redistribution.request_date),
        ]
        if redistribution.transport_id:
            rows.append(("Transport", _transport(redistribution.transport)))
        return rows
    return []
