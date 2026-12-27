from __future__ import annotations

from django.db import models, transaction
from django.db.models.functions import Length

from app import clock
from app.enums import HistoryEventType, ItemStatus, LocationKind
from app.exceptions import InvalidItemState, LocationRequired
from app.models.history_event import HistoryEvent
from app.models.reference_counter import ReferenceCounter
from app.permissions import require_active_member

# The order of the references by their number: they are padded to 4 digits only, and as text
# "REF-10000" would come before "REF-9999".
BY_REFERENCE = (Length("reference"), "reference")


class Item(models.Model):
    """Donated item in stock.

    Life of an item: IN_STOCK -> RESERVED (a redistribution waits for its confirmation) -> LEFT
    (final departure), or -> AT_CONSIGNMENT (at a dépôt-vente, still searchable) -> LEFT (sold) or
    back IN_STOCK (taken back). A reservation that is cancelled goes back IN_STOCK.
    Every change of state, or of place, writes a HistoryEvent in the same transaction. The
    methods take optional `member` / `confirmation` arguments (not in the reference) to say who
    did it: a member, or a party who answered a link.
    """

    reference = models.CharField(max_length=50, primary_key=True)
    category = models.ForeignKey("app.Category", on_delete=models.PROTECT)
    description = models.TextField(blank=True)
    properties = models.JSONField(default=dict, blank=True)
    entry_date = models.DateField(default=clock.today)
    status = models.CharField(
        max_length=20, choices=ItemStatus.choices, default=ItemStatus.IN_STOCK
    )
    current_location = models.ForeignKey("app.StorageLocation", on_delete=models.PROTECT)
    line = models.ForeignKey("app.OfferLine", on_delete=models.PROTECT, related_name="items")

    class Meta:
        indexes = [
            models.Index(fields=["status"], name="item_status_idx"),
            models.Index(fields=["current_location", "status"], name="item_location_status_idx"),
        ]

    def __str__(self) -> str:
        return self.reference

    @classmethod
    def generate_reference(cls) -> str:
        """Generate a unique item reference: "REF-0001", "REF-0002"...

        The number comes from a locked counter inside a transaction: two requests at the same
        time never get the same reference.
        """
        return f"REF-{ReferenceCounter.next_value('item'):04d}"

    def move_to(self, location, member=None, *, confirmation=None) -> None:
        """Move the item to another storage place.

        - to a garde-meuble: only an IN_STOCK item (it stays IN_STOCK);
        - to a dépôt-vente: only a RESERVED item, it becomes AT_CONSIGNMENT.
        Done by an active `member`, or by a party who confirmed through a link (`confirmation`, the
        dépôt-vente of a confirmed deposit). Raises PermissionDenied (neither) and InvalidItemState
        (wrong state, or already there).
        """
        if confirmation is None:
            require_active_member(member)
        to_shop = location.kind == LocationKind.DEPOT_VENTE
        self._change(
            allowed=(ItemStatus.RESERVED,) if to_shop else (ItemStatus.IN_STOCK,),
            new_status=ItemStatus.AT_CONSIGNMENT if to_shop else ItemStatus.IN_STOCK,
            event_type=(
                HistoryEventType.SENT_TO_CONSIGNMENT if to_shop else HistoryEventType.MOVED
            ),
            describe=lambda before, after: f"From {before.name} to {after.name}",
            location=location,
            member=member,
            confirmation=confirmation,
        )

    def reserve(self, *, member=None, confirmation=None) -> None:
        """Mark the item as reserved (a redistribution waits for its confirmation).

        Only an IN_STOCK item can be reserved; raises InvalidItemState otherwise.
        """
        self._change(
            allowed=(ItemStatus.IN_STOCK,),
            new_status=ItemStatus.RESERVED,
            event_type=HistoryEventType.RESERVED,
            describe=lambda before, after: "Reserved for a redistribution",
            member=member,
            confirmation=confirmation,
        )

    def release(self, *, member=None, confirmation=None) -> None:
        """Release a reservation: the item is IN_STOCK again. Only a RESERVED item."""
        self._change(
            allowed=(ItemStatus.RESERVED,),
            new_status=ItemStatus.IN_STOCK,
            event_type=HistoryEventType.RELEASED,
            describe=lambda before, after: "Reservation cancelled, back in stock",
            member=member,
            confirmation=confirmation,
        )

    def leave(self, *, member=None, confirmation=None) -> None:
        """Mark the item as left the association for good.

        A RESERVED item whose redistribution was confirmed, or an AT_CONSIGNMENT item that was
        sold. Raises InvalidItemState otherwise (an IN_STOCK item cannot just leave).
        """
        self._change(
            allowed=(ItemStatus.RESERVED, ItemStatus.AT_CONSIGNMENT),
            new_status=ItemStatus.LEFT,
            event_type=HistoryEventType.LEFT,
            describe=lambda before, after: "Left the association",
            member=member,
            confirmation=confirmation,
        )

    def take_back(self, member, location=None) -> None:
        """Take the item back from a dépôt-vente: IN_STOCK again at a garde-meuble.

        `location` is that garde-meuble; by default the only garde-meuble that exists (raises
        LocationRequired if there are none or several). Only an AT_CONSIGNMENT item: a sold
        item (LEFT) cannot be taken back. Raises PermissionDenied and InvalidItemState.
        """
        require_active_member(member)

        def destination():
            place = location or self._only_garde_meuble()
            if place.kind != LocationKind.GARDE_MEUBLE:
                raise InvalidItemState("An item is taken back to a garde-meuble.")
            return place

        self._change(
            allowed=(ItemStatus.AT_CONSIGNMENT,),
            new_status=ItemStatus.IN_STOCK,
            event_type=HistoryEventType.TAKEN_BACK,
            describe=lambda before, after: f"Taken back from {before.name} to {after.name}",
            location=destination,
            member=member,
        )

    def history(self):
        """Return the history events of the item, oldest first."""
        return HistoryEvent.objects.filter(item=self).order_by("date_time", "pk")

    # --- helpers -------------------------------------------------------------------------

    @staticmethod
    def _only_garde_meuble():
        from app.models.storage_location import StorageLocation

        places = list(StorageLocation.objects.filter(kind=LocationKind.GARDE_MEUBLE)[:2])
        if len(places) != 1:
            raise LocationRequired("Say which garde-meuble the item goes back to.")
        return places[0]

    def _change(
        self,
        *,
        allowed,
        new_status,
        event_type,
        describe,
        location=None,
        member=None,
        confirmation=None,
    ) -> None:
        """Change the status (and place) and write the history entry, or do neither.

        The item row is locked and its state re-read first, so two people acting on the same
        item at once cannot both succeed.
        """
        with transaction.atomic():
            current = (
                Item.objects.select_for_update().select_related("current_location").get(pk=self.pk)
            )
            if current.status not in allowed:
                raise InvalidItemState(
                    f"Item {self.pk} is {current.status}: this is not possible now."
                )
            if callable(location):  # a destination that is worked out once the state is known
                location = location()
            if location is not None and location.pk == current.current_location_id:
                raise InvalidItemState(f"Item {self.pk} is already at {location.name}.")
            before = current.current_location
            after = location or before
            self.status = new_status
            self.current_location = after
            self.save(update_fields=["status", "current_location"])
            HistoryEvent.objects.create(
                item=self,
                event_type=event_type,
                description=describe(before, after),
                member=member,
                confirmation=confirmation,
            )
