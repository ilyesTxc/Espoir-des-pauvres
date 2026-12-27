"""Search page (sequence diagram 4): category, keywords, properties, through SearchService."""

from django.shortcuts import render

from app.exceptions import InvalidSearchCriteria
from app.forms import PropertyFormSet, SearchForm
from app.services import SearchService
from app.views.access import member_required
from app.views.errors import show_errors
from app.views.pagination import page_of


@member_required
def search(request):
    """A GET form (searching changes nothing). Sent with no criterion, it lists every item still
    present (rule of SearchService)."""
    sent = bool(request.GET)
    form = SearchForm(request.GET if sent else None)
    properties = _property_rows(request.GET)
    results = page = None
    if sent and form.is_valid() and (not properties.is_bound or properties.is_valid()):
        try:
            page = page_of(request, SearchService().search(form.criteria(properties)))
            results = page.object_list
        except InvalidSearchCriteria as error:
            show_errors(form, error)
    context = {"form": form, "properties": properties, "results": results, "page": page}
    return render(request, "search/search.html", context)


def _property_rows(query) -> PropertyFormSet:
    """The property rows of the form. A shared address may carry only some criteria (e.g.
    ?keywords=chaise): the rows are then not bound."""
    return PropertyFormSet(query if "p-TOTAL_FORMS" in query else None, prefix="p")
