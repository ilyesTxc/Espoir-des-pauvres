"""Redistribution pages (sequence diagram 3, activity diagram 3): record one of the four kinds for
an item in stock, and follow their state and their confirmations."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render

from app.clock import LINK_VALIDITY
from app.enums import RedistributionDestination, RedistributionStatus
from app.exceptions import InvalidItemState
from app.forms import BiannualSaleForm, ConsignmentForm, DirectGiftForm, GardeMeubleForm
from app.models import ConsignmentDeposit, Item
from app.services import RedistributionService, TransportService
from app.views.access import member_required
from app.views.errors import show_errors
from app.views.lookups import redistribution_or_404
from app.views.pagination import page_of

FORMS = {
    RedistributionDestination.GARDE_MEUBLE: GardeMeubleForm,
    RedistributionDestination.BIANNUAL_SALE: BiannualSaleForm,
    RedistributionDestination.DEPOT_VENTE: ConsignmentForm,
    RedistributionDestination.DIRECT_GIFT: DirectGiftForm,
}


@member_required
def redistribution_list(request):
    service = RedistributionService()
    page = page_of(request, service.follow_query())
    rows = [(r, service.destination(r)) for r in service.as_destinations(page)]
    return render(request, "redistributions/list.html", {"rows": rows, "page": page})


@member_required
def redistribution_new(request, reference):
    """Choose the destination, then enter its data (activity diagram 3)."""
    service = RedistributionService()
    try:
        item = service.start(reference)
    except Item.DoesNotExist:
        raise Http404("Unknown item.") from None
    except InvalidItemState as error:  # "This item is no longer in stock"
        messages.error(request, str(error))
        return redirect("item_detail", reference)
    destination = request.POST.get("destination") or request.GET.get("destination")
    if destination not in FORMS:
        return render(request, "redistributions/choose.html", {"item": item})
    form = FORMS[destination](request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            redistribution = record_redistribution(request, service, reference, destination, form)
        except InvalidItemState as error:
            messages.error(request, str(error))
            return redirect("item_detail", reference)
        if redistribution is not None:
            messages.success(
                request,
                "Redistribution saved: the item is reserved, the link is sent "
                f"({LINK_VALIDITY.days} days). "
                "Print the shuttle sheet.",
            )
            return redirect("redistribution_detail", redistribution.pk)
    return render(
        request,
        "redistributions/new.html",
        {"item": item, "destination": destination, "form": form},
    )


@member_required
def redistribution_detail(request, pk):
    service = RedistributionService()
    redistribution = redistribution_or_404(pk)
    deposit = redistribution if isinstance(redistribution, ConsignmentDeposit) else None
    return render(
        request,
        "redistributions/detail.html",
        {
            "r": redistribution,
            "destination": service.destination(redistribution),
            "confirmations": redistribution.current_confirmations().order_by("pk"),
            "waiting": redistribution.status == RedistributionStatus.AWAITING_CONFIRMATION,
            "deposit": deposit,
            "at_shop": deposit is not None and deposit.is_current(),
        },
    )


def record_redistribution(request, service, reference, destination, form):
    """Plan the transport of a direct gift (if the member entered one) and record the
    redistribution, all or nothing. Returns it, or None with the errors on the form."""
    data = form.data_for_service()
    cleaned = form.cleaned_data
    try:
        with transaction.atomic():
            if cleaned.get("transport_date") or cleaned.get("carriers"):
                try:
                    data["transport"] = TransportService().plan(
                        cleaned.get("transport_date"), cleaned.get("carriers") or ()
                    )
                except ValidationError as error:  # checked before anything is saved
                    show_errors(form, error, fields={"date": "transport_date"})
                    return None
            return service.record(request.member, reference, destination, data)
    except ValidationError as error:
        show_errors(form, error)
        return None
