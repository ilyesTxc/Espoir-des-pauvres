"""Public page of a personal confirmation link (sequence diagram 2, "ConfirmationPage").

No login: the token in the address is the key. The party sees its order and confirms, or refuses
with a reason. Every rule (token, 7 days, first answer final, reason required, what happens to the
order) is ConfirmationService's; this view only shows its answers.
"""

from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from app.enums import PartyType
from app.exceptions import (
    AlreadyAnswered,
    ConfirmationError,
    InvalidReason,
    InvalidToken,
    LinkCancelled,
    LinkExpired,
    OrderError,
    StockError,
)
from app.models import (
    BiannualSale,
    ConsignmentDeposit,
    DirectGift,
    GardeMeubleDeparture,
    Offer,
    Redistribution,
)
from app.models.confirmation import MAX_REASON_LENGTH
from app.services import ConfirmationService
from app.views.errors import show_errors

PARTY_LABELS = {
    PartyType.DONOR: "donor",
    PartyType.CARRIER: "carrier",
    PartyType.BENEFICIARY: "beneficiary",
    PartyType.CONSIGNMENT_SHOP: "dépôt-vente",
    PartyType.BUYER: "buyer",
}
# A link that cannot be used any more: HTTP status of the page that says why.
CLOSED_STATUS = {InvalidToken: 404, LinkExpired: 410, LinkCancelled: 410, AlreadyAnswered: 409}


class SaleForm(forms.Form):
    """The sale at the dépôt-vente: its date and the amount paid back (checked by the service)."""

    sale_date = forms.DateField(
        label="Sale date", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    paid_amount = forms.DecimalField(label="Amount paid back (DT)", required=False)


class RefusalForm(forms.Form):
    reason = forms.CharField(
        label="Reason for refusal",
        required=False,  # the service says whether the reason is acceptable
        widget=forms.Textarea(attrs={"rows": 4, "maxlength": MAX_REASON_LENGTH}),
    )


@never_cache
@require_http_methods(["GET", "POST"])
def confirmation_view(request, token: str):
    """GET: the order and the two answers. POST `action=confirm`, or `action=refuse` + `reason`."""
    service = ConfirmationService()
    try:
        confirmation = service.load(token)
    except AlreadyAnswered as error:
        follow_up = service.follow_up(token)  # the delivery or the sale, through the same link
        if follow_up is None:
            return _closed(request, error)
        return _follow_up(request, service, token, *follow_up)
    except ConfirmationError as error:
        return _closed(request, error)
    form = RefusalForm(request.POST or None)
    if request.method == "POST":
        answered = _answer(request, service, confirmation, form)
        if answered is not None:
            return answered
    order = confirmation.order.specific()
    return render(
        request,
        "confirmation/page.html",
        {
            "confirmation": confirmation,
            "party": PARTY_LABELS.get(confirmation.party_type, confirmation.party_type),
            "label": order.label,
            "rows": order_summary(order),
            "lines": list(order.lines.order_by("pk")) if isinstance(order, Offer) else [],
            "form": form,
        },
    )


def _answer(request, service, confirmation, form):
    """The party's answer (confirm, or refuse with a reason): the page to show, or None to show
    the order again with the error of the reason."""
    action, token = request.POST.get("action"), confirmation.token
    if action not in ("confirm", "refuse"):
        return HttpResponseBadRequest("Unknown answer.")
    try:
        if action == "confirm":
            service.confirm(token)
        else:
            form.is_valid()
            service.refuse(token, form.cleaned_data.get("reason", ""))
    except InvalidReason as error:
        form.add_error("reason", str(error))
        return None
    except (ConfirmationError, OrderError) as error:
        return _closed(request, error)
    return _done(request, action, confirmation.order.specific())


def _follow_up(request, service, token, step, confirmation):
    """The second use of an answered link (Step 17): the carrier confirms the delivery of the
    offer (the items enter the stock), the dépôt-vente the sale and the amount paid back."""
    order = confirmation.order.specific()
    form = SaleForm(request.POST or None)
    if request.method == "POST":
        if request.POST.get("action") != step:
            return HttpResponseBadRequest("Unknown answer.")
        try:
            if step == "delivery":
                items = service.confirm_delivery(token)
                return _done(request, "delivered", order, count=len(items))
            if form.is_valid():
                data = form.cleaned_data
                service.confirm_sale(token, data["sale_date"], data["paid_amount"])
                return _done(request, "sold", order)
        except ValidationError as error:  # date or amount of the sale
            show_errors(form, error)
        except (ConfirmationError, OrderError, StockError) as error:
            return _closed(request, error)
    return render(
        request,
        "confirmation/follow_up.html",
        {
            "step": step,
            "confirmation": confirmation,
            "label": order.label,
            "rows": order_summary(order),
            "lines": list(order.lines.order_by("pk")) if isinstance(order, Offer) else [],
            "form": form,
        },
    )


def _done(request, outcome, order, **extra):
    return render(
        request, "confirmation/done.html", {"outcome": outcome, "label": order.label, **extra}
    )


def _closed(request, error):
    status = next((s for kind, s in CLOSED_STATUS.items() if isinstance(error, kind)), 409)
    return render(request, "confirmation/closed.html", {"message": str(error)}, status=status)


def order_summary(order) -> list[tuple[str, object]]:
    """What the party needs to decide (label, value); never another party's contact details.

    TODO(question): what may each party see? Today: the dates, the places, the items, and the name
    of the receiving person for a redistribution; no phone, email or address.
    """
    if isinstance(order, Offer):
        rows = [("Reception date", order.reception_date)]
        if order.planned_location_id:
            rows.append(("Planned storage place", order.planned_location.name))
        if order.transport_id:
            rows.append(("Transport date", order.transport.date))
        return rows
    if not isinstance(order, Redistribution):
        return []
    rows = [("Item", f"{order.item.reference} - {order.item.description}"), ("Date", order.date)]
    if isinstance(order, GardeMeubleDeparture):
        rows += [("Hand-over date", order.deposit_date), ("Collector", order.collector.name)]
    elif isinstance(order, BiannualSale):
        rows += [("Buyer", order.buyer_name)]
    elif isinstance(order, ConsignmentDeposit):
        rows += [("Dépôt-vente", order.shop.name), ("Deposit date", order.deposit_date)]
    elif isinstance(order, DirectGift):
        rows += [("Beneficiary", order.beneficiary.name)]
        if order.transport_id:
            rows.append(("Transport date", order.transport.date))
    return rows
