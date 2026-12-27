"""Redistributions (sequence diagram 3): list, record for an item, sheet, shuttle sheet."""

from app.api import serializers as out
from app.api.http import ApiError, api, body, form_errors, paginate, valid
from app.enums import RedistributionDestination, RedistributionStatus
from app.services import RedistributionService
from app.views import pdf
from app.views.lookups import redistribution_or_404
from app.views.redistributions import FORMS, record_redistribution


def _row(redistribution) -> dict:
    service = RedistributionService()
    return {
        "id": redistribution.pk,
        "label": redistribution.label,
        "date": out.when(redistribution.date),
        "destination": out.status(service.destination(redistribution), "destination"),
        "item": {
            "reference": redistribution.item.reference,
            "description": redistribution.item.description,
            "status": out.status(redistribution.item.status, "item"),
        },
        "status": out.status(redistribution.status, "redistribution"),
    }


@api("GET")
def redistributions(request):
    """The ones waiting for answers first, then the newest. `status`: only those."""
    service = RedistributionService()
    rows = service.follow_query()
    wanted = request.GET.get("status", "")
    if wanted:
        if wanted not in RedistributionStatus.values:
            raise ApiError(400, "Unknown status.")
        rows = rows.filter(status=wanted)
    return paginate(
        request,
        rows,
        many=lambda rows: [_row(r) for r in service.as_destinations(rows)],
    )


@api("POST")
def record(request, reference):
    """Record a redistribution of the item: `destination` and the fields of its form."""
    data = body(request)
    destination = data.get("destination")
    if not isinstance(destination, str) or destination not in FORMS:
        raise ApiError(400, "Choose the destination.", {"destination": ["Choose the destination."]})
    form = FORMS[destination](data)
    valid(form)
    service = RedistributionService()
    service.start(reference)  # 404 unknown item, 409 no longer in stock
    saved = record_redistribution(request, service, reference, destination, form)
    if saved is None:
        raise form_errors(form)
    return {"id": saved.pk, "message": "Redistribution saved: the item is reserved."}, 201


def _facts(redistribution) -> list[dict]:
    """The fields of the destination, as (label, value, type), as on the Django sheet."""
    r = redistribution
    match RedistributionService().destination(r):
        case RedistributionDestination.GARDE_MEUBLE:
            return [_date("Hand-over date", r.deposit_date), _text("Collector", r.collector.name)]
        case RedistributionDestination.BIANNUAL_SALE:
            buyer = " · ".join(filter(None, [r.buyer_name, r.buyer_phone]))
            return [
                _text("Buyer", buyer),
                _money("Estimated amount", r.estimated_amount),
                _money("Obtained amount", r.obtained_amount),
            ]
        case RedistributionDestination.DEPOT_VENTE:
            sale = "—"
            if r.sale_date:
                sale = f"sold on {r.sale_date:%d/%m/%Y}, {out.amount(r.paid_amount)} DT paid back"
            elif r.is_current():
                sale = "awaiting the sale"
            return [
                _text("Dépôt-vente", r.shop.name),
                _date("Deposit date", r.deposit_date),
                _money("Estimated amount", r.estimated_amount),
                _text("Sale", sale),
            ]
        case _:  # DirectGift
            facts = [
                _text("Requester", r.requester.name),
                _text("Beneficiary", r.beneficiary.name),
                _date("Request date", r.request_date),
            ]
            if r.transport:
                carriers = ", ".join(str(c) for c in r.transport.carriers.all())
                day = f"on {r.transport.date:%d/%m/%Y} ({carriers})"
                facts.append(_text("Transport", day))
            return facts


def _text(label, value):
    return {"label": label, "value": value, "type": "text"}


def _date(label, value):
    return {"label": label, "value": out.when(value), "type": "date"}


def _money(label, value):
    return {"label": label, "value": f"{out.amount(value)} DT", "type": "text"}


@api("GET")
def redistribution(request, pk):
    found = redistribution_or_404(pk)
    destination = RedistributionService().destination(found)
    at_shop = destination == RedistributionDestination.DEPOT_VENTE and found.is_current()
    return {
        **_row(found),
        "facts": _facts(found),
        "confirmations": [
            out.confirmation(c) for c in found.current_confirmations().order_by("pk")
        ],
        "waiting": found.status == RedistributionStatus.AWAITING_CONFIRMATION,
        "expires_at": out.when(found.expires_at),
        "at_shop": at_shop,
        "pdf_url": f"/api/redistributions/{found.pk}/pdf/",
    }


@api("GET")
def shuttle_sheet(request, pk):
    redistribution_or_404(pk)
    return pdf.shuttle_sheet_pdf(request, pk)
