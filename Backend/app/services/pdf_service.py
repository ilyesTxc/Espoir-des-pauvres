"""Business service: the printed documents (A4 PDF), made with reportlab.

Every document has the name of the association in its header (ASSOCIATION_NAME), its own title,
and the print date and page number in its footer. Documents of the design:
- offers (use case "Print offer documents"): `tracking_sheet` (the offer sheet),
  `referencing_sheet` (the references of the items created at delivery), `item_sheet` (the A4
  item sheets, activity diagram 2);
- stock (use case "Print stock documents"): `stock_sheet`, `item_sheet`;
- redistributions: `shuttle_sheet` (sequence diagram 3, activity diagram 3);
- statistics: `statistics_report(year, sections)` (sequence diagram 5) and `annual_report` (use case
  "Archive year + annual report").

Each method returns the PDF as bytes.
"""

from __future__ import annotations

import datetime as dt
from html import escape
from io import BytesIO

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app import clock
from app.labels import label
from app.models import (
    BiannualSale,
    ConsignmentDeposit,
    DirectGift,
    GardeMeubleDeparture,
    Item,
)

MARGIN = 18 * mm
WIDTH = A4[0] - 2 * MARGIN  # width of the text
GRID = colors.HexColor("#b8c0cc")
HEAD = colors.HexColor("#e8edf3")

_SAMPLE = getSampleStyleSheet()
STYLES = {
    "title": ParagraphStyle("title", parent=_SAMPLE["Title"], fontSize=17, alignment=0),
    "big": ParagraphStyle("big", parent=_SAMPLE["Title"], fontSize=26, leading=30, alignment=0),
    "h2": ParagraphStyle("h2", parent=_SAMPLE["Heading2"], fontSize=12, spaceBefore=12),
    "body": ParagraphStyle("body", parent=_SAMPLE["BodyText"], fontSize=9.5, leading=12),
    "note": ParagraphStyle(
        "note", parent=_SAMPLE["BodyText"], fontSize=8.5, textColor=colors.HexColor("#5b6575")
    ),
    "cell": ParagraphStyle("cell", parent=_SAMPLE["BodyText"], fontSize=8.5, leading=10.5),
    "head": ParagraphStyle(
        "head", parent=_SAMPLE["BodyText"], fontSize=8.5, leading=10.5, fontName="Helvetica-Bold"
    ),
}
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
        doc = _Document(f"Fiche de suivi - offre {offer.reference}")
        doc.add(Paragraph(f"Offre {_text(offer.reference)}", STYLES["title"]))
        doc.add(
            _facts(
                [
                    ("Statut", label(offer.status, "offer")),
                    ("Reçue le", offer.reception_date),
                    ("Acceptée le", offer.acceptance_date),
                    (
                        "Lieu de stockage prévu",
                        offer.planned_location.name if offer.planned_location_id else None,
                    ),
                    ("Transport", _transport(offer.transport, needed=offer.transport_needed)),
                ]
            )
        )
        donor = offer.donor
        doc.section("Donateur")
        doc.add(
            _facts(
                [
                    ("Nom", donor.name),
                    ("Téléphone", donor.phone),
                    ("Email", donor.email),
                    ("Adresse", donor.address),
                ]
            )
        )
        doc.section("Objets proposés")
        doc.add(
            _table(
                ["Catégorie", "Nature", "Quantité", "Description", "Propriétés"],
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
        items = list(Item.objects.filter(line__offer=offer).order_by("reference"))
        if items:
            doc.section("Objets entrés en stock")
            doc.add(
                _table(
                    ["Référence", "Description", "Lieu", "État"],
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

    def referencing_sheet(self, offer) -> bytes:
        """The references given to the items of the offer at delivery (one item per unit).

        TODO(question): "referencing sheet" (fiche de référencement) is read as the list of the new
        references, to write them on the items. Is that what the paper process needs?
        """
        doc = _Document(f"Fiche de référencement - offre {offer.reference}")
        doc.add(Paragraph(f"Référencement de l'offre {_text(offer.reference)}", STYLES["title"]))
        doc.add(Paragraph(f"Donateur : {_text(offer.donor.name)}", STYLES["body"]))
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
            for item in items.order_by("reference")
        ]
        doc.add(Spacer(1, 4 * mm))
        if rows:
            doc.add(
                _table(
                    ["Référence", "Catégorie", "Description", "Lieu", "Entré le"],
                    rows,
                    [0.17, 0.18, 0.35, 0.18, 0.12],
                )
            )
        else:
            doc.add(
                Paragraph(
                    "Aucun objet : les objets sont créés quand la livraison est confirmée.",
                    STYLES["note"],
                )
            )
        return doc.pdf()

    def item_sheet(self, *items) -> bytes:
        """The A4 sheet of each item (activity diagram 2): reference, description, properties,
        place, state and history. One page per item. Raises ValueError without an item."""
        if not items:
            raise ValueError("No item to print.")
        title = f"Fiche objet {items[0].reference}" if len(items) == 1 else "Fiches objets"
        doc = _Document(title)
        for index, item in enumerate(items):
            if index:
                doc.add(PageBreak())
            doc.add(Paragraph(_text(item.reference), STYLES["big"]))
            doc.add(
                _facts(
                    [
                        ("Catégorie", item.category.name),
                        ("Description", item.description),
                        ("État", label(item.status, "item")),
                        ("Lieu", item.current_location.name),
                        ("Entré le", item.entry_date),
                        ("Offre", item.line.offer.reference),
                    ]
                )
            )
            if item.properties:
                doc.section("Propriétés")
                doc.add(_facts(list(item.properties.items())))
            doc.section("Historique")
            doc.add(
                _table(
                    ["Date", "Événement", "Détail", "Par"],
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
        doc = _Document("État du stock")
        doc.add(Paragraph("État du stock", STYLES["title"]))
        total = sum(len(items) for _, items in places)
        doc.add(
            Paragraph(f"{total} objet(s) présent(s) dans {len(places)} lieu(x).", STYLES["body"])
        )
        for place, items in places:
            doc.section(f"{place.name} ({label(place.kind, 'location')}) - {len(items)} objet(s)")
            doc.add(
                _table(
                    ["Référence", "Catégorie", "Description", "État"],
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
        r = redistribution.specific()
        destination = next((d for cls, d in DESTINATION_OF.items() if isinstance(r, cls)), None)
        doc = _Document(f"Fiche navette - redistribution {r.label}")
        doc.add(Paragraph(f"Fiche navette {_text(r.label)}", STYLES["title"]))
        item = r.item
        doc.add(
            _facts(
                [
                    ("Destination", label(destination, "destination")),
                    ("État", label(r.status, "redistribution")),
                    ("Date", r.date),
                    ("Objet", f"{item.reference} - {item.description}"),
                    ("Catégorie", item.category.name),
                    ("Lieu actuel", item.current_location.name),
                    ("Offre d'origine", item.line.offer.reference),
                ]
            )
        )
        doc.section("Destination")
        doc.add(_facts(_destination_rows(r)))
        doc.section("Confirmations")
        doc.add(_confirmations(r))
        return doc.pdf()

    # --- statistics ----------------------------------------------------------------------

    def statistics_report(self, year: int, sections) -> bytes:
        """The statistics of a year, all or the chosen part (sequence diagram 5).

        `sections` is a list of (title, column names, rows); computing them is StatisticsService's
        job (a later step). An empty list prints a report that says no part was chosen.
        """
        doc = _Document(f"Statistiques {year}")
        doc.add(Paragraph(f"Statistiques de l'année {year}", STYLES["title"]))
        _add_sections(doc, sections)
        return doc.pdf()

    def annual_report(self, year: int, sections) -> bytes:
        """The annual report of a year (use case "Archive year + annual report"), with its
        statistics `sections` (as for statistics_report).

        TODO(question): what must the annual report contain besides the statistics (activities,
        word of the president, accounts)? Today: a title, the period and the sections.
        """
        doc = _Document(f"Rapport annuel {year}")
        doc.add(Paragraph(f"Rapport annuel {year}", STYLES["title"]))
        doc.add(
            Paragraph(
                f"{_text(settings.ASSOCIATION_NAME)} - activité du 01/01/{year} au 31/12/{year}.",
                STYLES["body"],
            )
        )
        _add_sections(doc, sections)
        return doc.pdf()


# --- building a document -----------------------------------------------------------------------


class _Document:
    """An A4 document: the association's name and the title in the header of every page, the
    print date and the page number in the footer."""

    def __init__(self, title: str):
        self.title = title
        self.story: list = []
        self.printed = _text(clock.now())

    def add(self, *flowables) -> None:
        self.story.extend(flowables)

    def section(self, title: str) -> None:
        self.story.append(Paragraph(_text(title), STYLES["h2"]))

    def pdf(self) -> bytes:
        buffer = BytesIO()
        template = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=28 * mm,
            bottomMargin=20 * mm,
            title=self.title,
            author=settings.ASSOCIATION_NAME,
            creator=settings.ASSOCIATION_NAME,
        )
        template.build(self.story, onFirstPage=self._frame, onLaterPages=self._frame)
        return buffer.getvalue()

    def _frame(self, canvas, template) -> None:
        width, height = A4
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 13)
        canvas.drawString(MARGIN, height - 15 * mm, settings.ASSOCIATION_NAME)
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(width - MARGIN, height - 15 * mm, self.title)
        canvas.setStrokeColor(GRID)
        canvas.line(MARGIN, height - 18 * mm, width - MARGIN, height - 18 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(MARGIN, 11 * mm, f"Imprimé le {self.printed}")
        canvas.drawRightString(width - MARGIN, 11 * mm, f"Page {template.page}")
        canvas.restoreState()


def _text(value) -> str:
    """A value as safe paragraph text: dates in French order, empty as a dash, and the text
    escaped (reportlab reads a little HTML: a description must never be taken for markup)."""
    if value is None or value == "":
        return "—"
    if isinstance(value, dt.datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        value = value.strftime("%d/%m/%Y %H:%M")
    elif isinstance(value, dt.date):
        value = value.strftime("%d/%m/%Y")
    return escape(str(value), quote=False).replace("\n", "<br/>")


def _cell(value, style="cell") -> Paragraph:
    return Paragraph(_text(value), STYLES[style])


def _facts(rows) -> Table:
    """Name / value lines."""
    table = Table(
        [[_cell(name, "head"), _cell(value)] for name, value in rows] or [[_cell("—"), ""]],
        colWidths=[WIDTH * 0.3, WIDTH * 0.7],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, GRID),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _table(headers, rows, fractions=None):
    """A table with a header row repeated on each page; "Aucun." when there is no row."""
    if not rows:
        return Paragraph("Aucun.", STYLES["note"])
    fractions = fractions or [1 / len(headers)] * len(headers)
    table = Table(
        [[_cell(h, "head") for h in headers]] + [[_cell(v) for v in row] for row in rows],
        colWidths=[WIDTH * f for f in fractions],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEAD),
                ("GRID", (0, 0), (-1, -1), 0.25, GRID),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def _add_sections(doc: _Document, sections) -> None:
    sections = list(sections or [])
    if not sections:
        doc.add(Paragraph("Aucune partie des statistiques n'a été choisie.", STYLES["note"]))
    for title, headers, rows in sections:
        doc.section(title)
        doc.add(_table(list(headers), [list(row) for row in rows]))


def _properties(properties) -> str:
    if not properties:
        return ""
    return "\n".join(f"{name} : {value}" for name, value in properties.items())


def _transport(transport, *, needed: bool = True) -> str | None:
    if not needed:
        return "Non : le donateur apporte les objets"
    if transport is None:
        return "Nécessaire, pas encore prévu"
    carriers = (
        ", ".join(c.name for c in transport.carriers.order_by("name")) or "aucun transporteur"
    )
    vehicles = ", ".join(v.plate_number for v in transport.vehicles.order_by("plate_number"))
    text = f"le {transport.date.strftime('%d/%m/%Y')} - {carriers}"
    return f"{text} ({vehicles})" if vehicles else text


def _confirmations(order):
    return _table(
        ["Partie", "Nom", "État", "Réponse le", "Expire le"],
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


def _destination_rows(r) -> list[tuple[str, object]]:
    if isinstance(r, GardeMeubleDeparture):
        return [
            ("Date de remise", r.deposit_date),
            ("Collecteur", r.collector.name),
            ("Téléphone", r.collector.phone),
        ]
    if isinstance(r, BiannualSale):
        return [
            ("Acheteur", r.buyer_name),
            ("Téléphone", r.buyer_phone),
            ("Montant estimé", f"{r.estimated_amount} DT"),
            ("Montant obtenu", f"{r.obtained_amount} DT"),
        ]
    if isinstance(r, ConsignmentDeposit):
        sale = f"le {r.sale_date.strftime('%d/%m/%Y')}, {r.paid_amount} DT" if r.sale_date else None
        return [
            ("Dépôt-vente", r.shop.name),
            ("Téléphone", r.shop.phone),
            ("Adresse", r.shop.address),
            ("Date de dépôt", r.deposit_date),
            ("Montant estimé", f"{r.estimated_amount} DT"),
            ("Vente", sale),
        ]
    if isinstance(r, DirectGift):
        rows = [
            ("Demandeur", r.requester.name),
            ("Bénéficiaire", r.beneficiary.name),
            ("Téléphone", r.beneficiary.phone),
            ("Adresse", r.beneficiary.address),
            ("Date de la demande", r.request_date),
        ]
        if r.transport_id:
            rows.append(("Transport", _transport(r.transport)))
        return rows
    return []
