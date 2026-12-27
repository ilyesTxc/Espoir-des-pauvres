"""The list behind a bar of the statistics (web application, Step 20). Read only: each query
follows the definition of the figure in StatisticsService, so that it has as many entries as the
bar says (tests/api/test_statistics_lists.py)."""

from __future__ import annotations

from app.enums import OfferStatus, RedistributionStatus
from app.models import Item, Offer
from app.models.item import BY_REFERENCE
from app.services.statistics_service import (
    ACCEPTED,
    DESTINATIONS,
    MONTHS,
    PENDING,
    StatisticsService,
)

# The rows of the "offers" table, in its order.
OUTCOMES = (None, ACCEPTED, (OfferStatus.REFUSED,), (OfferStatus.EXPIRED,), PENDING)
CLICKABLE = frozenset({"offers", "categories", "items", "outflows", "stock", "evolution"})


def behind(section: str, year: int, row: int, label: str):
    """(kind, query) for bar `row` (named `label`) of a section: kind is "offer", "item" or
    "redistribution"."""
    offers = Offer.objects.filter(reception_date__year=year).select_related("donor")
    offers = offers.order_by("reception_date", "pk")
    items = Item.objects.select_related("category", "current_location").order_by(*BY_REFERENCE)
    match section:
        case "offers":
            statuses = OUTCOMES[row]
            return "offer", offers if statuses is None else offers.filter(status__in=statuses)
        case "categories":
            return "offer", offers.filter(lines__category__name=label).distinct()
        case "items":
            return "item", items.filter(entry_date__year=year, category__name=label)
        case "evolution":
            month = MONTHS.index(label) + 1
            return "item", items.filter(entry_date__year=year, entry_date__month=month)
        case "stock":
            end = StatisticsService._last_day(year)
            present = StatisticsService._stock_at(end).filter(category__name=label)
            return "item", present.select_related("category", "current_location").order_by(
                *BY_REFERENCE
            )
        case "outflows":
            model = DESTINATIONS[row][1]
            done = model.objects.filter(date__year=year, status=RedistributionStatus.DONE)
            return "redistribution", done.select_related("item").order_by("date", "pk")
    raise ValueError(f"No list behind the section {section!r}.")
