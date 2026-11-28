"""Search page (sequence diagram 4): category, keywords, properties, through SearchService."""

from django.shortcuts import render

from app.exceptions import InvalidSearchCriteria
from app.forms import PropertyFormSet, SearchForm
from app.services import SearchService
from app.views.access import member_required
from app.views.errors import show_errors


@member_required
def search(request):
    """A GET form (searching changes nothing). Sent with no criterion, it lists every item still
    present (rule of SearchService)."""
    sent = bool(request.GET)
    form = SearchForm(request.GET if sent else None)
    # A shared address may carry only some criteria (e.g. ?keywords=chaise): no property rows.
    with_rows = "p-TOTAL_FORMS" in request.GET
    properties = PropertyFormSet(request.GET if with_rows else None, prefix="p")
    results = None
    if sent and form.is_valid() and (not with_rows or properties.is_valid()):
        conditions = [p.condition() for p in properties] if with_rows else []
        criteria = {
            "category": form.cleaned_data["category"],
            "keywords": form.cleaned_data["keywords"],
            "properties": [c for c in conditions if c is not None],
        }
        try:
            results = SearchService().search(criteria)
        except InvalidSearchCriteria as error:
            show_errors(form, error)
    return render(
        request, "search/search.html", {"form": form, "properties": properties, "results": results}
    )
