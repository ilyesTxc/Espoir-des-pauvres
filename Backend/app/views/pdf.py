"""The "Imprimer en PDF" buttons: each view gets the data from a service and returns the A4 PDF
made by PdfService, shown in the browser (to print or save)."""

import re

from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache

from app.models import Item, Offer, Redistribution
from app.services import OfferService, PdfService, RedistributionService, StockService
from app.views.access import member_required


@never_cache
@member_required
def offer_tracking_pdf(request, reference):
    offer = _offer(reference)
    return pdf_response(PdfService().tracking_sheet(offer), f"offre-{offer.reference}")


@never_cache
@member_required
def offer_referencing_pdf(request, reference):
    offer = _offer(reference)
    return pdf_response(PdfService().referencing_sheet(offer), f"referencement-{offer.reference}")


@never_cache
@member_required
def offer_items_pdf(request, reference):
    """The A4 sheets of every item of the offer (activity diagram 2), one page each."""
    offer = _offer(reference)
    items = list(Item.objects.filter(line__offer=offer).order_by("reference"))
    if not items:
        messages.error(request, "Aucun objet : les objets sont créés à la livraison.")
        return redirect("offer_detail", reference)
    return pdf_response(PdfService().item_sheet(*items), f"objets-{offer.reference}")


@never_cache
@member_required
def item_pdf(request, reference):
    try:
        item = StockService().get_item(reference)
    except Item.DoesNotExist:
        raise Http404("Unknown item.") from None
    return pdf_response(PdfService().item_sheet(item), f"objet-{item.reference}")


@never_cache
@member_required
def stock_pdf(request):
    return pdf_response(PdfService().stock_sheet(StockService().stock_by_place()), "stock")


@never_cache
@member_required
def shuttle_sheet_pdf(request, pk):
    try:
        redistribution = RedistributionService().get(pk)
    except Redistribution.DoesNotExist:
        raise Http404("Unknown redistribution.") from None
    return pdf_response(PdfService().shuttle_sheet(redistribution), f"navette-{pk}")


def _offer(reference) -> Offer:
    try:
        return OfferService().get_offer(reference)
    except Offer.DoesNotExist:
        raise Http404("Unknown offer.") from None


def pdf_response(content: bytes, name: str) -> HttpResponse:
    """Shown in the browser (inline); never cached (the documents hold personal data)."""
    response = HttpResponse(content, content_type="application/pdf")
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", name)
    response["Content-Disposition"] = f'inline; filename="{safe}.pdf"'
    return response
