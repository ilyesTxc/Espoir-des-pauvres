"""Stock and search (sequence diagrams 3 and 4): the stock by place, the item sheet, change of
place, take back, search, printing."""

from app.api import serializers as out
from app.api.http import ApiError, api, body, paginate, valid
from app.enums import ItemStatus
from app.forms import MoveForm, SearchForm, TakeBackForm
from app.services import RedistributionService, SearchService, StockService
from app.services.search_service import PRESENT, SearchResults
from app.views import pdf
from app.views.lookups import item_or_404
from app.views.pagination import PAGE_SIZE
from app.views.search import property_rows


@api("GET")
def stock(request):
    """One page of the stock, and every place with its count and the page where it starts."""
    page, places = StockService().stock_page(request.GET.get("page"), PAGE_SIZE)
    return {
        "page": page.number,
        "pages": page.paginator.num_pages,
        "count": page.paginator.count,
        "page_size": page.paginator.per_page,
        "places": [
            {
                "id": row.place.pk,
                "name": row.place.name,
                "kind": out.status(row.place.kind, "location")["label"],
                "count": row.count,
                "first_page": row.page,
                "shown": row.shown,
                "items": [out.item_row(item) for item in row.items],
                "pdf_url": f"/api/stock/places/{row.place.pk}/pdf/",
            }
            for row in places
        ],
    }


@api("GET")
def item(request, reference):
    return _detail(item_or_404(reference))


def _detail(item) -> dict:
    history = item.history().select_related("member", "confirmation")
    return {
        **out.item_row(item),
        "entry_date": out.when(item.entry_date),
        "offer": item.line.offer.reference,
        "properties": item.properties,
        "history": [out.event(entry) for entry in history],
        "can_move": item.status == ItemStatus.IN_STOCK,
        "can_redistribute": item.status == ItemStatus.IN_STOCK,
        "can_take_back": item.status == ItemStatus.AT_CONSIGNMENT,
        "pdf_url": f"/api/items/{item.reference}/pdf/",
    }


@api("POST")
def place(request, reference):
    item_or_404(reference)
    data = valid(MoveForm(body(request)))
    StockService().change_place(request.member, reference, data["location"])
    return {**_detail(item_or_404(reference)), "message": "Place changed (written in the history)."}


@api("POST")
def take_back(request, reference):
    item_or_404(reference)
    data = valid(TakeBackForm(body(request)))
    RedistributionService().take_back(request.member, reference, data["location"])
    message = "Item taken back: in stock again at the garde-meuble."
    return {**_detail(item_or_404(reference)), "message": message}


@api("GET")
def search(request):
    """`category`, `keywords`, and the property rows as the search page sends them
    (p-TOTAL_FORMS, p-INITIAL_FORMS, p-0-name, p-0-operator, p-0-value...)."""
    form = SearchForm(request.GET)
    valid(form)
    properties = property_rows(request.GET)
    if properties.is_bound and not properties.is_valid():
        raise ApiError(400, "The properties of the search are not valid.")
    found = SearchService().search(form.criteria(properties))
    narrow = _narrowing(request)
    if narrow:  # the service has no such criterion and stays unchanged: its query is narrowed
        found = SearchResults(found._items.filter(**narrow), found._conditions)
    return paginate(request, found, out.item_row)


def _narrowing(request) -> dict:
    """`place` (a storage place) and `status` (of a present item), the other filters of the web
    application's search."""
    place, status = request.GET.get("place", ""), request.GET.get("status", "")
    narrow = {}
    if place:
        if not (place.isascii() and place.isdigit() and len(place) < 10):
            raise ApiError(400, "Unknown storage place.")
        narrow["current_location_id"] = int(place)
    if status:
        if status not in PRESENT:
            raise ApiError(400, "Unknown status.")
        narrow["status"] = status
    return narrow


@api("GET")
def item_pdf(request, reference):
    item_or_404(reference)
    return pdf.item_pdf(request, reference)


@api("GET")
def stock_pdf(request):
    return pdf.stock_pdf(request)


@api("GET")
def place_pdf(request, pk):
    return pdf.stock_place_pdf(request, pk)
