"""Statistics (sequence diagram 5): the years, the tables of a year, the PDF."""

from django.db.models import Count

from app.api.http import ApiError, api
from app.forms import StatisticsForm
from app.services import OfferService, StatisticsService
from app.services.statistics_service import PARTS
from app.templatetags.ui import chart
from app.views import statistics as pages


def _year(request, years) -> int:
    """The year asked for (the latest by default); one of the years that have data."""
    data = request.GET.copy()
    data.setdefault("year", str(years[0]))
    form = StatisticsForm(data, years=years, parts=PARTS.items())
    if not form.is_valid():
        raise ApiError(400, "Choose a year from the list.", {"year": ["Unknown year."]})
    return form.cleaned_data["year"]


@api("GET")
def years(request):
    return {
        "years": StatisticsService().years(),
        "parts": [{"key": key, "title": title} for key, title in PARTS.items()],
    }


@api("GET")
def statistics(request):
    service = StatisticsService()
    year = _year(request, service.years())
    sections = [
        {
            "key": key,
            "title": title,
            "headers": headers,
            "rows": rows,
            "bars": [{"label": name, "value": value} for name, value, _ in chart(rows)],
        }
        for key, (title, headers, rows) in zip(PARTS, service.sections(year), strict=True)
    ]
    return {"year": year, "sections": sections}


@api("GET")
def monthly(request):
    """The chart of the dashboard: offers received and items gone, month by month. The departures
    are those of the statistics' stock evolution; months not started yet are left out."""
    service = StatisticsService()
    year = _year(request, service.years())
    received = (
        OfferService()
        .offers("all")
        .filter(reception_date__year=year)
        .order_by()
        .values("reception_date__month")
        .annotate(count=Count("pk"))
    )
    offers = {row["reception_date__month"]: row["count"] for row in received}
    months = [
        {
            "month": m["month"],
            "name": m["name"],
            "offers": offers.get(m["month"], 0),
            "redistributed": m["left"],
        }
        for m in service.stock_evolution(year)
    ]
    return {"year": year, "months": months}


@api("GET")
def pdf(request):
    _year(request, StatisticsService().years())
    if "year" not in request.GET:
        raise ApiError(400, "Choose a year from the list.", {"year": ["Unknown year."]})
    return pages.statistics_pdf(request)
