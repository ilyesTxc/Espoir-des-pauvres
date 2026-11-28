"""Public page of a personal confirmation link (sequence diagram 2, "ConfirmationPage").

No login: the token in the address is the key. The party sees its order and confirms, or refuses
with a reason. Every rule (token, 7 days, first answer final, reason required, what happens to the
order) is ConfirmationService's; this view only shows its answers.
"""

from django import forms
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

PARTY_LABELS = {
    PartyType.DONOR: "donateur",
    PartyType.CARRIER: "transporteur",
    PartyType.BENEFICIARY: "bénéficiaire",
    PartyType.CONSIGNMENT_SHOP: "dépôt-vente",
    PartyType.BUYER: "acheteur",
}
# A link that cannot be used any more: HTTP status of the page that says why.
CLOSED_STATUS = {InvalidToken: 404, LinkExpired: 410, LinkCancelled: 410, AlreadyAnswered: 409}


class RefusalForm(forms.Form):
    reason = forms.CharField(
        label="Raison du refus",
        required=False,  # the service says whether the reason is acceptable
        widget=forms.Textarea(attrs={"rows": 4, "maxlength": MAX_REASON_LENGTH}),
    )


@never_cache
@require_http_methods(["GET", "POST"])
def confirmation_view(request, token: str):
    """GET: the order and the two answers. POST `action=confirm`, or `action=refuse` + `reason`."""
    links = ConfirmationService()
    try:
        confirmation = links.load(token)
    except ConfirmationError as error:
        return _closed(request, error)
    form = RefusalForm(request.POST or None)
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "confirm":
                links.confirm(token)
            elif action == "refuse":
                form.is_valid()
                links.refuse(token, form.cleaned_data.get("reason", ""))
            else:
                return HttpResponseBadRequest("Unknown answer.")
        except InvalidReason as error:
            form.add_error("reason", str(error))
        except (ConfirmationError, OrderError) as error:
            return _closed(request, error)
        else:
            return render(
                request,
                "confirmation/done.html",
                {"confirmed": action == "confirm", "label": confirmation.order.specific().label},
            )
    order = confirmation.order.specific()
    return render(
        request,
        "confirmation/page.html",
        {
            "confirmation": confirmation,
            "party": PARTY_LABELS.get(confirmation.party_type, confirmation.party_type),
            "label": order.label,
            "rows": _summary(order),
            "lines": list(order.lines.order_by("pk")) if isinstance(order, Offer) else [],
            "form": form,
        },
    )


def _closed(request, error):
    status = next((s for kind, s in CLOSED_STATUS.items() if isinstance(error, kind)), 409)
    return render(request, "confirmation/closed.html", {"message": str(error)}, status=status)


def _summary(order) -> list[tuple[str, object]]:
    """What the party needs to decide (label, value); never another party's contact details.

    TODO(question): what may each party see? Today: the dates, the places, the items, and the name
    of the receiving person for a redistribution; no phone, email or address.
    """
    if isinstance(order, Offer):
        rows = [("Date de réception", order.reception_date)]
        if order.planned_location_id:
            rows.append(("Lieu de dépôt prévu", order.planned_location.name))
        if order.transport_id:
            rows.append(("Date du transport", order.transport.date))
        return rows
    if not isinstance(order, Redistribution):
        return []
    rows = [("Objet", f"{order.item.reference} - {order.item.description}"), ("Date", order.date)]
    if isinstance(order, GardeMeubleDeparture):
        rows += [("Date de remise", order.deposit_date), ("Collecteur", order.collector.name)]
    elif isinstance(order, BiannualSale):
        rows += [("Acheteur", order.buyer_name)]
    elif isinstance(order, ConsignmentDeposit):
        rows += [("Dépôt-vente", order.shop.name), ("Date de dépôt", order.deposit_date)]
    elif isinstance(order, DirectGift):
        rows += [("Bénéficiaire", order.beneficiary.name)]
        if order.transport_id:
            rows.append(("Date du transport", order.transport.date))
    return rows
