"""Offer pages (sequence diagram 1, activity diagram 2): the list of the offers (filtered by state,
CR-07), a new offer with its lines, the offer sheet with its decision and the state of its
confirmations, the correction of an offer in progress (CR-07)."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from app.clock import LINK_VALIDITY
from app.enums import OfferDecision
from app.exceptions import IncompleteOffer, InvalidOrderState, StaleRecord
from app.forms import (
    DecisionForm,
    DonorForm,
    LineEditForm,
    LineForm,
    LineFormSet,
    OfferEditForm,
    OfferFilterForm,
    OfferForm,
    VersionForm,
)
from app.models import Item, OfferLine
from app.models.item import BY_REFERENCE
from app.services import OfferService, TransportService
from app.services.offer_service import TO_PROCESS_FILTER
from app.views.access import member_required
from app.views.errors import show_errors
from app.views.lookups import offer_or_404
from app.views.once import AlreadySent, once
from app.views.pagination import page_of

# What IncompleteOffer names -> the field to highlight ("highlight missing fields", sequence 1).
MISSING = {
    "lines": (None, "Add at least one line to the offer."),
    "planned_location": ("planned_location", "Required to accept the offer."),
    "transport": ("transport_date", "Required: a transport is needed."),
    "carriers": ("carriers", "Required: at least one carrier."),
}
DECIDED = {
    OfferDecision.ACCEPT: (
        f"Offer accepted: the confirmation links are sent ({LINK_VALIDITY.days} days)."
    ),
    OfferDecision.REFUSE: "Offer refused (kept for the statistics).",
    OfferDecision.PENDING: "Decision postponed: the offer stays in progress.",
}


@member_required
def offer_list(request):
    """Every offer, filtered by state; by default the offers to process (CR-07)."""
    form = OfferFilterForm(request.GET or None)
    key = form.filter_key()
    offers = OfferService().offers(key).select_related("donor")
    return render(
        request,
        "offers/list.html",
        {"offers": page_of(request, offers), "form": form, "to_process": key == TO_PROCESS_FILTER},
    )


@member_required
def offer_new(request):
    data = request.POST or None
    form = OfferForm(data, initial={"transport_needed": True})
    donor = DonorForm(data, prefix="donor")
    lines = LineFormSet(data, prefix="lines")
    if request.method == "POST" and all([form.is_valid(), donor.is_valid(), lines.is_valid()]):
        try:
            with once(request):
                offer = OfferService().create_offer(
                    request.member,
                    donor.donor_data(),
                    lines.filled_lines(),
                    transport_needed=form.cleaned_data["transport_needed"],
                )
        except AlreadySent:
            messages.info(request, "This offer was already saved (the form was sent twice).")
            return redirect("offers")
        except ValidationError as error:
            show_errors(donor, error)
        else:
            messages.success(request, f"Offer {offer.reference} saved (in progress).")
            return redirect("offer_detail", offer.reference)
    return render(request, "offers/new.html", {"form": form, "donor": donor, "lines": lines})


@member_required
def offer_detail(request, reference):
    offer = offer_or_404(reference)
    return _sheet(request, offer, _decision_form(offer), LineForm(prefix="line"))


@require_POST
@member_required
def offer_decide(request, reference):
    offer = offer_or_404(reference)
    form = DecisionForm(request.POST)
    if form.is_valid():
        decision = form.cleaned_data["decision"]
        try:
            with transaction.atomic():  # a transport planned for a refused acceptance is undone
                details = (
                    acceptance_details(form.cleaned_data)
                    if decision == OfferDecision.ACCEPT
                    else None
                )
                OfferService().decide(request.member, offer.pk, decision, details)
        except IncompleteOffer as error:
            for name in error.missing:
                field, message = MISSING.get(name, (None, name))
                form.add_error(field, message)
        except ValidationError as error:
            show_errors(form, error, fields={"date": "transport_date"})
        except (InvalidOrderState, ValueError) as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, DECIDED[decision])
            return redirect("offer_detail", reference)
    return _sheet(request, offer_or_404(reference), form, LineForm(prefix="line"))


@require_POST
@member_required
def offer_add_line(request, reference):
    offer = offer_or_404(reference)
    line = LineForm(request.POST, prefix="line")
    if line.is_valid():
        try:
            with once(request):
                OfferService().add_line(request.member, reference, line.line())
        except AlreadySent:
            messages.info(request, "This line was already added (the form was sent twice).")
            return redirect("offer_detail", reference)
        except (ValidationError, InvalidOrderState) as error:
            show_errors(line, error)
        else:
            messages.success(request, "Line added.")
            return redirect("offer_detail", reference)
    return _sheet(request, offer, _decision_form(offer), line)


@require_POST
@member_required
def offer_receive(request, reference):
    """The member confirms that the donor brought the items (offer without transport)."""
    offer = offer_or_404(reference)
    try:
        items = OfferService().confirm_receipt(request.member, offer.pk)
    except InvalidOrderState as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Receipt confirmed: {len(items)} item(s) entered the stock.")
    return redirect("offer_detail", reference)


@require_http_methods(["GET", "POST"])
@member_required
def offer_edit(request, reference):
    """Correct an offer in progress: its donor, its date, the transport (CR-07)."""
    offer = offer_or_404(reference)
    refused = _not_correctable(request, offer)
    if refused is not None:
        return refused
    form = OfferEditForm(request.POST or None, initial=OfferEditForm.initial_of(offer))
    stale = None
    if request.method == "POST" and form.is_valid():
        try:
            with once(request):
                OfferService().correct_offer(
                    request.member,
                    reference,
                    form.donor_data(),
                    reception_date=form.cleaned_data["reception_date"],
                    transport_needed=form.cleaned_data["transport_needed"],
                    version=form.cleaned_data["version"],
                )
        except AlreadySent:
            messages.info(request, "This form was already sent.")
            return redirect("offer_detail", reference)
        except StaleRecord as error:  # the page keeps what was typed
            stale = str(error)
        except InvalidOrderState as error:  # accepted meanwhile
            messages.error(request, str(error))
            return redirect("offer_detail", reference)
        except ValidationError as error:
            show_errors(form, error)
        else:
            messages.success(request, f"Offer {reference} corrected.")
            return redirect("offer_detail", reference)
    return render(
        request,
        "offers/edit.html",
        {"offer": offer, "form": form, "stale": stale},
        status=409 if stale else 200,
    )


@require_http_methods(["GET", "POST"])
@member_required
def offer_line_edit(request, reference, pk):
    """Correct a line of an offer in progress (CR-07)."""
    offer = offer_or_404(reference)
    line = _line_or_404(offer, pk)
    refused = _not_correctable(request, offer)
    if refused is not None:
        return refused
    form = LineEditForm(request.POST or None, prefix="line", initial=LineEditForm.initial_of(line))
    stale = None
    if request.method == "POST" and form.is_valid():
        try:
            with once(request):
                OfferService().correct_line(
                    request.member,
                    reference,
                    pk,
                    form.full_line(),
                    version=form.cleaned_data["version"],
                )
        except AlreadySent:
            messages.info(request, "This form was already sent.")
            return redirect("offer_detail", reference)
        except StaleRecord as error:
            stale = str(error)
        except InvalidOrderState as error:
            messages.error(request, str(error))
            return redirect("offer_detail", reference)
        except ValidationError as error:
            show_errors(form, error)
        else:
            messages.success(request, "Line corrected.")
            return redirect("offer_detail", reference)
    return _line_page(request, offer, line, form, stale)


@require_POST
@member_required
def offer_line_delete(request, reference, pk):
    """Remove a line of an offer in progress; the last line stays (CR-07)."""
    offer = offer_or_404(reference)
    _line_or_404(offer, pk)
    version = VersionForm(request.POST, prefix="line")
    try:
        if not version.is_valid():
            raise StaleRecord()
        with once(request):
            OfferService().remove_line(
                request.member, reference, pk, version=version.cleaned_data["version"]
            )
    except StaleRecord as error:  # the line as it is now, to decide again
        line = _line_or_404(offer, pk)
        form = LineEditForm(prefix="line", initial=LineEditForm.initial_of(line))
        return _line_page(request, offer, line, form, str(error))
    except AlreadySent:
        messages.info(request, "This form was already sent.")
    except (InvalidOrderState, ValidationError) as error:
        messages.error(request, " ".join(getattr(error, "messages", [str(error)])))
    else:
        messages.success(request, "Line removed.")
    return redirect("offer_detail", reference)


# --- helpers -------------------------------------------------------------------------------


def _not_correctable(request, offer):
    """The offer sheet with the reason when the offer can no longer be corrected, else None."""
    try:
        OfferService().check_correctable(offer)
    except InvalidOrderState as error:
        messages.error(request, str(error))
        return redirect("offer_detail", offer.reference)
    return None


def _line_page(request, offer, line, form, stale=None):
    """The correction of a line; 409 with the reason when it was changed meanwhile."""
    return render(
        request,
        "offers/line_edit.html",
        {"offer": offer, "offer_line": line, "form": form, "stale": stale},
        status=409 if stale else 200,
    )


def _line_or_404(offer, pk):
    try:
        return offer.lines.get(pk=pk)
    except OfferLine.DoesNotExist:
        raise Http404("Unknown line.") from None


def _decision_form(offer) -> DecisionForm:
    initial = {"transport_needed": offer.transport_needed}
    if offer.planned_location_id:
        initial["planned_location"] = offer.planned_location
    return DecisionForm(initial=initial)


def acceptance_details(data) -> dict:
    """The acceptance details as Offer.accept takes them; a transport is planned when the member
    entered one (its date or carriers)."""
    details = {"transport_needed": data["transport_needed"]}
    if data["acceptance_date"]:
        details["acceptance_date"] = data["acceptance_date"]
    if data["planned_location"]:
        details["planned_location"] = data["planned_location"]
    if data["transport_needed"] and (data["transport_date"] or data["carriers"]):
        details["transport"] = TransportService().plan(
            data["transport_date"], data["carriers"], data["vehicles"]
        )
    return details


def _sheet(request, offer, decision, line, status=200):
    return render(
        request,
        "offers/detail.html",
        {
            "offer": offer,
            "lines": offer.lines.select_related("category").order_by("pk"),
            "confirmations": offer.current_confirmations().order_by("pk"),
            "items": Item.objects.filter(line__offer=offer).order_by(*BY_REFERENCE),
            "decision": decision,
            "line": line,
            "in_progress": OfferService().can_decide(offer),
            "can_receive": OfferService().can_confirm_receipt(offer),
        },
        status=status,
    )
