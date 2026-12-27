from __future__ import annotations

from django.db.models import Case, Q, When

from app.enums import ItemStatus, RedistributionDestination, RedistributionStatus
from app.exceptions import InvalidItemState
from app.models import (
    BiannualSale,
    ConsignmentDeposit,
    DirectGift,
    GardeMeubleDeparture,
    Item,
    Redistribution,
    StorageLocation,
)
from app.models.consignment_deposit import SOLD
from app.models.redistribution import NOT_IN_STOCK
from app.permissions import require_active_member

# For each destination: its class and the data the member enters (activity diagram 3). `date`
# (the date of the redistribution, today by default) can be given for every destination.
DESTINATIONS = {
    RedistributionDestination.GARDE_MEUBLE: (GardeMeubleDeparture, {"deposit_date", "collector"}),
    RedistributionDestination.BIANNUAL_SALE: (
        BiannualSale,
        {"estimated_amount", "obtained_amount", "buyer_name", "buyer_phone", "buyer_email"},
    ),
    RedistributionDestination.DEPOT_VENTE: (
        ConsignmentDeposit,
        {"shop", "deposit_date", "estimated_amount"},
    ),
    RedistributionDestination.DIRECT_GIFT: (
        DirectGift,
        {"requester", "beneficiary", "request_date", "transport"},
    ),
}
COMMON_KEYS = {"date"}


class RedistributionService:
    """Business service: redistribute an item, take it back from a dépôt-vente (sequence
    diagram 3).

    # TODO(question): the reference gives only a responsibility for this service; the names below
    # are ours, taken from sequence diagram 3 (start, record, take_back).
    """

    def start(self, reference: str) -> Item:
        """The item the member wants to redistribute, if it is still IN_STOCK.

        Raises Item.DoesNotExist and InvalidItemState("This item is no longer in stock").
        """
        item = Item.objects.select_related("category", "current_location").get(pk=reference)
        if item.status != ItemStatus.IN_STOCK:
            raise InvalidItemState(NOT_IN_STOCK)
        return item

    def record(self, member, reference: str, destination: str, data: dict) -> Redistribution:
        """Record a redistribution of the item to `destination` (RedistributionDestination) with
        its `data`: the item is reserved and the party gets its link (valid 7 days).

        `data` per destination: GARDE_MEUBLE `deposit_date`, `collector` (a Beneficiary);
        BIANNUAL_SALE `buyer_name` (required), `buyer_phone`, `buyer_email`, `estimated_amount`,
        `obtained_amount`; DEPOT_VENTE `shop`, `deposit_date`, `estimated_amount`; DIRECT_GIFT
        `requester`, `beneficiary`, `request_date`, `transport` (optional). `date` for all.
        Returns the redistribution (its destination class). All or nothing.

        Raises PermissionDenied (no active member), ValueError (unknown destination or data key),
        Item.DoesNotExist, InvalidItemState ("This item is no longer in stock") and Django's
        ValidationError (missing or wrong data).

        The shuttle sheet (A4 PDF, sequence diagram 3) is PdfService.shuttle_sheet; the
        redistribution page prints it.
        """
        require_active_member(member)
        if destination not in DESTINATIONS:
            raise ValueError(f"Unknown destination: {destination!r}")
        cls, keys = DESTINATIONS[destination]
        unknown = set(data) - keys - COMMON_KEYS
        if unknown:
            raise ValueError(f"Unknown {destination} fields: {sorted(unknown)}")
        item = self.start(reference)
        redistribution = cls(created_by=member, item=item, **data)
        redistribution.record()
        return redistribution

    def get(self, pk: int) -> Redistribution:
        """The redistribution as its destination class. Raises Redistribution.DoesNotExist."""
        return Redistribution.objects.select_related("item").get(pk=pk).specific()

    def to_follow(self) -> list[Redistribution]:
        """Every redistribution (as its destination class): the ones waiting for answers first,
        then the newest. Refused and expired ones stay visible: their state is followed too."""
        found = [
            redistribution
            for cls, _ in DESTINATIONS.values()
            for redistribution in cls.objects.select_related("item")
        ]
        waiting = RedistributionStatus.AWAITING_CONFIRMATION
        return sorted(found, key=lambda r: (r.status != waiting, -r.pk))

    def follow_query(self):
        """What to_follow lists, in the same order, as a query (to read one page of it). Its rows
        are plain Redistributions: see as_destinations."""
        with_destination = Q()
        for cls, _ in DESTINATIONS.values():
            with_destination |= Q(**{f"{cls._meta.model_name}__isnull": False})
        waiting_first = Case(
            When(status=RedistributionStatus.AWAITING_CONFIRMATION, then=0), default=1
        )
        return Redistribution.objects.filter(with_destination).order_by(waiting_first, "-pk")

    def as_destinations(self, redistributions) -> list[Redistribution]:
        """These redistributions as their destination classes, in the same order."""
        ids = [r.pk for r in redistributions]
        found = {
            r.pk: r
            for cls, _ in DESTINATIONS.values()
            for r in cls.objects.select_related("item").filter(pk__in=ids)
        }
        return [found[pk] for pk in ids]

    def destination(self, redistribution: Redistribution) -> str:
        """The RedistributionDestination of a redistribution."""
        for destination, (cls, _) in DESTINATIONS.items():
            if isinstance(redistribution, cls):
                return destination
        raise ValueError("This redistribution has no destination.")

    def take_back(self, member, reference: str, location: StorageLocation | None = None) -> Item:
        """Take an item back from its dépôt-vente before it is sold: IN_STOCK at a garde-meuble
        (`location`, by default the only one). See ConsignmentDeposit.take_back.

        Raises Item.DoesNotExist, InvalidItemState ("This item has been sold", or the item is not at
        a dépôt-vente), PermissionDenied and LocationRequired.
        """
        item = Item.objects.get(pk=reference)
        deposit = (
            ConsignmentDeposit.objects.filter(item=item, status=RedistributionStatus.DONE)
            .order_by("-pk")
            .first()
        )
        if deposit is None:
            raise InvalidItemState("This item is not at a dépôt-vente.")
        if deposit.sale_date is not None:
            raise InvalidItemState(SOLD)
        deposit.take_back(member, location)
        item.refresh_from_db()
        return item
