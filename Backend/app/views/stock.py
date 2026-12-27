"""Stock pages (activity diagram 3, sequence diagram 3): the stock by place, the item sheet with
its history, change of place, take back from a dépôt-vente."""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from app.enums import ItemStatus
from app.exceptions import StockError
from app.forms import MoveForm, TakeBackForm
from app.services import RedistributionService, StockService
from app.views.access import member_required
from app.views.lookups import item_or_404
from app.views.pagination import PAGE_SIZE


@member_required
def stock_by_place(request):
    page, places = StockService().stock_page(request.GET.get("page"), PAGE_SIZE)
    return render(request, "stock/by_place.html", {"page": page, "places": places})


@member_required
def item_detail(request, reference):
    item = item_or_404(reference)
    return render(
        request,
        "stock/item.html",
        {
            "item": item,
            "history": item.history().select_related("member", "confirmation"),
            "move": MoveForm(),
            "take_back": TakeBackForm(),
            "in_stock": item.status == ItemStatus.IN_STOCK,
            "at_consignment": item.status == ItemStatus.AT_CONSIGNMENT,
        },
    )


@require_POST
@member_required
def item_move(request, reference):
    item_or_404(reference)
    form = MoveForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choose the new place.")
    else:
        try:
            StockService().change_place(request.member, reference, form.cleaned_data["location"])
        except StockError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "Place changed (written in the history).")
    return redirect("item_detail", reference)


@require_POST
@member_required
def item_take_back(request, reference):
    item_or_404(reference)
    form = TakeBackForm(request.POST)
    location = form.cleaned_data["location"] if form.is_valid() else None
    try:
        RedistributionService().take_back(request.member, reference, location)
    except StockError as error:  # sold, not at a dépôt-vente, or which garde-meuble
        messages.error(request, str(error))
    else:
        messages.success(request, "Item taken back: in stock again at the garde-meuble.")
    return redirect("item_detail", reference)
