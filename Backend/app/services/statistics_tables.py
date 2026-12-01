"""The statistics laid out as tables (title, column names, rows): what the statistics page shows
and what the PDF report prints. The figures are StatisticsService's; this module only names and
orders them (sequence diagram 5)."""

from __future__ import annotations

from app import clock
from app.labels import label

# The parts of the statistics, in the order of sequence 5: key -> title (page and PDF).
PARTS = {
    "offers": "Offers received and their outcome",
    "categories": "Offers by category",
    "people": "Donors and beneficiaries",
    "items": "Items that entered the stock",
    "outflows": "Departures by type of redistribution",
    "stock": "Main categories in stock",
    "evolution": "Stock evolution",
}


class StatisticsTables:
    """The tables of one year, built from the figures of a StatisticsService."""

    def __init__(self, figures):
        self.figures = figures

    def sections(self, year: int, parts=None) -> list[tuple[str, list[str], list[list]]]:
        """The chosen parts (all by default) as (title, column names, rows), in the order of
        sequence 5: what the page shows and what PdfService.statistics_report prints."""
        parts = [p for p in PARTS if parts is None or p in parts]
        builders = {
            "offers": self._offers_table,
            "categories": self._categories_table,
            "people": self._people_table,
            "items": self._items_table,
            "outflows": self._outflows_table,
            "stock": self._stock_table,
            "evolution": self._evolution_table,
        }
        return [(PARTS[p], *builders[p](year)) for p in parts]

    def _offers_table(self, year):
        offers = self.figures.offers_received(year)
        rows = [
            ["Received", offers["received"]],
            ["Accepted (confirmed by every party)", offers["accepted"]],
            ["Refused", offers["refused"]],
            [f"Expired ({clock.LINK_VALIDITY.days} days without every answer)", offers["expired"]],
            ["In progress", offers["pending"]],
        ]
        return ["Offers", "Number"], rows

    def _categories_table(self, year):
        rows = [
            [r["category"], r["received"], r["accepted"], r["refused"], r["expired"],
             f"{round(r['ratio'] * 100)} %"]
            for r in self.figures.acceptance_ratio_by_category(year)
        ]  # fmt: skip
        return [
            "Category",
            "Received",
            "Accepted",
            "Refused",
            "Expired",
            "Acceptance rate",
        ], rows

    def _people_table(self, year):
        rows = [
            ["Donors", self.figures.donors_count(year)],
            ["Beneficiaries", self.figures.beneficiaries_count(year)],
        ]
        return ["", "Number"], rows

    def _items_table(self, year):
        entered = self.figures.items_entered(year)
        rows = [[name, count] for name, count in entered["by_category"]]
        rows.append(["Total", entered["total"]])
        return ["Category", "Items entered"], rows

    def _outflows_table(self, year):
        rows = [
            [label(r["destination"], "destination"), r["done"], r["cancelled"], r["expired"],
             r["waiting"], _amount(r["estimated"]), _amount(r["obtained"])]
            for r in self.figures.outflows_by_destination(year)
        ]  # fmt: skip
        headers = [
            "Type", "Left", "Refused", "Expired", "Awaiting",
            "Estimated amount", "Obtained amount",
        ]  # fmt: skip
        return headers, rows

    def _stock_table(self, year):
        return ["Category", "Items in stock"], [
            list(r) for r in self.figures.main_categories_in_stock(year)
        ]

    def _evolution_table(self, year):
        rows = [
            [m["name"], m["entered"], m["left"], m["stock"]]
            for m in self.figures.stock_evolution(year)
        ]
        return ["Month", "Entered", "Left", "Stock at the end of the month"], rows


def _amount(value) -> str:
    return "—" if value is None else f"{value:.3f} DT"
