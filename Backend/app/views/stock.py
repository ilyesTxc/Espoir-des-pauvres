"""Stock pages (activity diagram 3, sequence diagram 3): the stock by place, the item sheet with
its history, change of place, take back from a dépôt-vente."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from app.enums import ItemStatus
from app.exceptions import StockError
from app.forms import MoveForm, TakeBackForm
from app.models import Item
from app.services import RedistributionService, StockService
from app.views.access import member_required


@member_required
def stock_by_place(request):
    return render(request, "stock/by_place.html", {"places": StockService().stock_by_place()})


@member_required
def item_detail(request, reference):
    item = _item(reference)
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
    _item(reference)
    form = MoveForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choisissez le nouveau lieu.")
    else:
        try:
            StockService().change_place(request.member, reference, form.cleaned_data["location"])
        except StockError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "Lieu changé (inscrit dans l'historique).")
    return redirect("item_detail", reference)


@require_POST
@member_required
def item_take_back(request, reference):
    _item(reference)
    form = TakeBackForm(request.POST)
    location = form.cleaned_data["location"] if form.is_valid() else None
    try:
        RedistributionService().take_back(request.member, reference, location)
    except StockError as error:  # sold, not at a dépôt-vente, or which garde-meuble
        messages.error(request, str(error))
    else:
        messages.success(request, "Objet repris : de nouveau en stock au garde-meuble.")
    return redirect("item_detail", reference)


def _item(reference) -> Item:
    try:
        return StockService().get_item(reference)
    except Item.DoesNotExist:
        raise Http404("Unknown item.") from None
