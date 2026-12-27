from __future__ import annotations

from app.enums import ItemStatus
from app.models import Item, StorageLocation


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
            .order_by("category__name", "reference")
        )
        for item in items:
            if item.current_location_id in found:  # a place added since the first query
                found[item.current_location_id].append(item)
        return [(place, found[place.pk]) for place in places]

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
