"""What the public home page may show without login: two counts of the current year. No name, no
date, nothing about a person."""

from django.core.cache import cache

from app import clock
from app.api.http import PUBLIC, api
from app.services import StatisticsService

CACHE_SECONDS = 10 * 60


def _count(year: int) -> dict:
    service = StatisticsService()
    return {
        "year": year,
        "offers": service.offers_received(year)["received"],
        # The items gone, as on the chart of the dashboard (statistics/monthly/).
        "redistributed": sum(month["left"] for month in service.stock_evolution(year)),
    }


@api("GET", access=PUBLIC)
def figures(request):
    """Counted at most once every 10 minutes, whoever asks and however often."""
    year = clock.today().year
    return cache.get_or_set(f"public-figures-{year}", lambda: _count(year), CACHE_SECONDS)
