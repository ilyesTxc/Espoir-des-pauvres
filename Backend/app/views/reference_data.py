"""Reference data pages (Administration, administrators only, team decision of 2026-11-29, CR-06):
categories with subcategories, storage places, dépôt-ventes, carriers, vehicles, beneficiaries,
requesters. List, create, change; delete only an unused element, after a confirmation. The rules
are ReferenceDataService's."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from app.exceptions import ReferenceInUse
from app.forms import REFERENCE_FORMS
from app.services import ReferenceDataService
from app.services.reference_data_service import KINDS
from app.views.access import admin_required
from app.views.errors import show_errors
from app.views.once import AlreadySent, once


@admin_required
def reference_index(request):
    return render(request, "administration/reference_index.html", {"kinds": KINDS.values()})


@require_http_methods(["GET", "POST"])
@admin_required
def reference_list(request, kind):
    """The list of one kind, and the form to add an element."""
    kind = _kind(kind)
    form = REFERENCE_FORMS[kind.key](request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            saved = _save(request, form)
        except AlreadySent:
            messages.info(request, "This form was already sent.")
            return redirect("reference_list", kind.key)
        if saved is not None:
            messages.success(request, f'{kind.singular.capitalize()} "{saved}" created.')
            return redirect("reference_list", kind.key)
    return _list_page(request, kind, form)


@require_http_methods(["GET", "POST"])
@admin_required
def reference_edit(request, kind, pk):
    kind = _kind(kind)
    element = _element(request, kind, pk)
    form = REFERENCE_FORMS[kind.key](request.POST or None, instance=element)
    if request.method == "POST" and form.is_valid():
        try:
            saved = _save(request, form)
        except AlreadySent:
            messages.info(request, "This form was already sent.")
            return redirect("reference_list", kind.key)
        if saved is not None:
            messages.success(request, f'{kind.singular.capitalize()} "{saved}" saved.')
            return redirect("reference_list", kind.key)
    return render(
        request,
        "administration/reference_edit.html",
        {"kind": kind, "element": element, "form": form},
    )


@require_http_methods(["GET", "POST"])
@admin_required
def reference_delete(request, kind, pk):
    """GET: what deleting means (or why it is impossible). POST: delete an unused element."""
    kind = _kind(kind)
    service = ReferenceDataService()
    element = _element(request, kind, pk)
    if request.method == "POST":
        name = str(element)
        try:
            with once(request):
                service.delete(request.member, kind, pk)
        except AlreadySent:
            messages.info(request, "This form was already sent.")
        except ReferenceInUse as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f'{kind.singular.capitalize()} "{name}" deleted.')
        return redirect("reference_list", kind.key)
    return render(
        request,
        "administration/reference_delete.html",
        {"kind": kind, "element": element, "usage": service.usage(element)},
    )


# --- helpers -------------------------------------------------------------------------------


def _kind(key):
    try:
        return ReferenceDataService().kind(key)
    except KeyError:
        raise Http404("Unknown list.") from None


def _element(request, kind, pk):
    try:
        return ReferenceDataService().get(request.member, kind, pk)
    except kind.model.DoesNotExist:
        raise Http404("Unknown element.") from None


def _save(request, form):
    """Save the form's element through the service, once; None with the errors on the form.
    Raises AlreadySent."""
    try:
        with once(request):
            return ReferenceDataService().save(request.member, form.save(commit=False))
    except ValidationError as error:
        show_errors(form, error)
        return None


def _list_page(request, kind, form):
    service = ReferenceDataService()
    if kind.key == "categories":
        rows = service.category_rows(request.member)
    else:
        rows = [(element, str(element)) for element in service.elements(request.member, kind)]
    return render(
        request, "administration/reference_list.html", {"kind": kind, "rows": rows, "form": form}
    )
