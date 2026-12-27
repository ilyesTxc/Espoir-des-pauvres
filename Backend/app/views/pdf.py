"""The "Print as PDF" buttons: each view gets the data from a service and returns the A4 PDF
made by PdfService, shown in the browser (to print or save)."""

import re

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache

from app.models import Item
from app.models.item import BY_REFERENCE
from app.services import PdfService, StockService
from app.views.access import member_required
from app.views.lookups import (
    item_or_404,
    offer_or_404,
    place_or_404,
    redistribution_or_404,
)


@never_cache
@member_required
def offer_tracking_pdf(request, reference):
    offer = offer_or_404(reference)
    return pdf_response(PdfService().tracking_sheet(offer), f"offer-{offer.reference}")


@never_cache
@member_required
def offer_reception_pdf(request, reference):
    """The reception shuttle sheet of the offer (F1.6, US11, CR-08)."""
    offer = offer_or_404(reference)
    return pdf_response(PdfService().reception_sheet(offer), f"reception-{offer.reference}")


@never_cache
@member_required
def offer_referencing_pdf(request, reference):
    offer = offer_or_404(reference)
    return pdf_response(PdfService().referencing_sheet(offer), f"referencing-{offer.reference}")


@never_cache
@member_required
def offer_items_pdf(request, reference):
    """The A4 sheets of every item of the offer (activity diagram 2), one page each."""
    offer = offer_or_404(reference)
    items = list(Item.objects.filter(line__offer=offer).order_by(*BY_REFERENCE))
    if not items:
        messages.error(request, "No item yet: the items are created at delivery.")
        return redirect("offer_detail", reference)
    return pdf_response(PdfService().item_sheet(*items), f"items-{offer.reference}")


@never_cache
@member_required
def item_pdf(request, reference):
    item = item_or_404(reference)
    return pdf_response(PdfService().item_sheet(item), f"item-{item.reference}")


@never_cache
@member_required
def stock_pdf(request):
    return pdf_response(PdfService().stock_sheet(StockService().stock_by_place()), "stock")


@never_cache
@member_required
def stock_place_pdf(request, pk):
    """The stock of one place (much shorter to make than the whole stock)."""
    place = place_or_404(pk)
    stock = [(place, list(StockService().items_at(place)))]
    return pdf_response(PdfService().stock_sheet(stock), f"stock-place-{pk}")


@never_cache
@member_required
def shuttle_sheet_pdf(request, pk):
    redistribution = redistribution_or_404(pk)
    return pdf_response(PdfService().shuttle_sheet(redistribution), f"shuttle-sheet-{pk}")


def pdf_response(content: bytes, name: str, *, download: bool = False) -> HttpResponse:
    """Shown in the browser (inline), or downloaded (`download`); never cached (the documents
    hold personal data)."""
    response = HttpResponse(content, content_type="application/pdf")
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", name)
    disposition = "attachment" if download else "inline"
    response["Content-Disposition"] = f'{disposition}; filename="{safe}.pdf"'
    return response
