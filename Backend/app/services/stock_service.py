from __future__ import annotations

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
        """The stock grouped by place: every place with its items, places by name."""
        return [
            (location, list(location.items_in_stock()))
            for location in StorageLocation.objects.order_by("name", "pk")
        ]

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
