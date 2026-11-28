"""Statistics page (sequence diagram 5): choose a year, see the tables and the stock evolution,
print all or part of them as an A4 PDF (PdfService.statistics_report)."""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from app.forms import StatisticsForm
from app.services import PdfService, StatisticsService
from app.services.statistics_service import PARTS
from app.views.access import member_required
from app.views.pdf import pdf_response


@member_required
def statistics(request):
    service = StatisticsService()
    years = service.years()
    form = _form(request, years)
    year = form.cleaned_data["year"] if form.is_valid() else years[0]
    sections = service.sections(year)
    print_form = StatisticsForm(
        initial={"year": year, "parts": list(PARTS)}, years=years, parts=PARTS.items()
    )
    return render(
        request,
        "statistics/statistics.html",
        {
            "form": form,
            "print_form": print_form,
            "year": year,
            "sections": sections,
            "bars": _bars(sections),
        },
    )


@never_cache
@member_required
def statistics_pdf(request):
    """The chosen parts of the year as an A4 PDF. No part ticked: a report that says so."""
    service = StatisticsService()
    form = _form(request, service.years())
    if not form.is_valid():
        messages.error(request, "Choisissez une année de la liste.")
        return redirect("statistics")
    year = form.cleaned_data["year"]
    parts = form.cleaned_data["parts"] if "sent" in request.GET else None  # None: every part
    report = PdfService().statistics_report(year, service.sections(year, parts))
    return pdf_response(report, f"statistiques-{year}")


def _form(request, years) -> StatisticsForm:
    data = request.GET if "year" in request.GET else {"year": years[0]}
    return StatisticsForm(data, years=years, parts=PARTS.items())


def _bars(sections) -> list[tuple[str, int, int]]:
    """The stock at the end of each month as (month, stock, width in %) for a simple CSS chart."""
    rows = next((rows for title, _, rows in sections if title == PARTS["evolution"]), [])
    highest = max((row[3] for row in rows), default=0)
    return [(row[0], row[3], round(row[3] * 100 / highest) if highest else 0) for row in rows]
