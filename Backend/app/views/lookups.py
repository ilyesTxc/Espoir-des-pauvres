"""The object named in the address of a page, or the 404 page (shared by the views)."""

from django.http import Http404

from app.models import Item, Offer, Redistribution, StorageLocation
from app.services import OfferService, RedistributionService, StockService


def offer_or_404(reference) -> Offer:
    try:
        return OfferService().get_offer(reference)
    except Offer.DoesNotExist:
        raise Http404("Unknown offer.") from None


def item_or_404(reference) -> Item:
    try:
        return StockService().get_item(reference)
    except Item.DoesNotExist:
        raise Http404("Unknown item.") from None


def place_or_404(pk) -> StorageLocation:
    try:
        return StorageLocation.objects.get(pk=pk)
    except StorageLocation.DoesNotExist:
        raise Http404("Unknown storage place.") from None


def redistribution_or_404(pk) -> Redistribution:
    try:
        return RedistributionService().get(pk)
    except Redistribution.DoesNotExist:
        raise Http404("Unknown redistribution.") from None
