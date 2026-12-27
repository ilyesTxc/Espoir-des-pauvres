from __future__ import annotations

from dataclasses import dataclass, field

from django.core.paginator import Page, Paginator
from django.db.models import Count

from app.enums import ItemStatus
from app.models import Item, StorageLocation
from app.models.item import BY_REFERENCE


@dataclass
class PlaceStock:
    """One place on a page of the stock."""

    place: StorageLocation
    count: int  # every item of the place, not only those of the page
    page: int  # the page where the place starts
    shown: bool  # whether the place has its section on this page
    items: list[Item] = field(default_factory=list)  # its items of this page


class StockService:
    """Business service: stock views, change storage place, take back.

    # TODO(question): the reference gives only a responsibility for this service, no method
    # names; the names below are ours.
    """

    def get_item(self, reference: str) -> Item:
        """The item with this reference. Raises Item.DoesNotExist."""
        return Item.objects.select_related("category", "current_location").get(pk=reference)

    def items_at(self, location: StorageLocation):
        """The items of one place that have not left (see StorageLocation.items_in_stock)."""
        return location.items_in_stock()

    def stock_by_place(self) -> list[tuple[StorageLocation, list[Item]]]:
        """The stock grouped by place: every place with its items, places by name. Two queries,
        whatever the number of places."""
        places = list(StorageLocation.objects.order_by("name", "pk"))
        found = {place.pk: [] for place in places}
        items = (
            Item.objects.exclude(status=ItemStatus.LEFT)
            .select_related("category", "current_location")
            .order_by("category__name", *BY_REFERENCE)
        )
        for item in items:
            if item.current_location_id in found:  # a place added since the first query
                found[item.current_location_id].append(item)
        return [(place, found[place.pk]) for place in places]

    def stock_page(self, number, per_page: int) -> tuple[Page, list[PlaceStock]]:
        """One page of the stock by place (`per_page` items, in the order of stock_by_place) and
        every place. An empty place is shown on the page where it falls in that order."""
        present = Item.objects.exclude(status=ItemStatus.LEFT)
        ordered = present.select_related("category", "current_location").order_by(
            "current_location__name", "current_location_id", "category__name", *BY_REFERENCE
        )
        paginator = Paginator(ordered, per_page)
        page = paginator.get_page(number)
        items = {}
        for item in page:
            items.setdefault(item.current_location_id, []).append(item)
        counts = dict(present.values_list("current_location").annotate(Count("pk")))
        places, start = [], 0
        for place in StorageLocation.objects.order_by("name", "pk"):
            count = counts.get(place.pk, 0)
            first = min(start // per_page + 1, paginator.num_pages)
            found = items.get(place.pk, [])
            shown = bool(found) if count else first == page.number
            places.append(PlaceStock(place, count, first, shown, found))
            start += count
        return page, places

    def change_place(self, member, reference: str, location: StorageLocation) -> Item:
        """Move an item to another place (written in its history). See Item.move_to."""
        item = self.get_item(reference)
        item.move_to(location, member)
        return item

    def take_back(self, member, reference: str, location: StorageLocation | None = None) -> Item:
        """Take an item back from a dépôt-vente to a garde-meuble. See Item.take_back."""
        item = self.get_item(reference)
        item.take_back(member, location)
        return item
