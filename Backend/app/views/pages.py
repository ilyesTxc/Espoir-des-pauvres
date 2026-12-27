"""Home page with the menu of the modules."""

from django.shortcuts import render

from app.enums import ItemStatus, RedistributionStatus
from app.models import Item
from app.services import OfferService, RedistributionService
from app.views.access import member_required

# The modules of the menu (README): page name -> title and what the page offers.
SECTIONS = {
    "offers": ("Offers", "Record an offer, decide, follow the confirmations."),
    "stock": ("Stock", "See the stock by place, an item sheet, change the place, take back."),
    "search": ("Search", "Find an item by category, keywords and properties."),
    "redistributions": ("Redistributions", "Redistribute an item and follow the confirmations."),
    "statistics": ("Statistics", "Figures of the year, printing and PDF export."),
    "notifications": (
        "Notifications",
        "Links to pass on to the parties, refusals, confirmed orders.",
    ),
}


@member_required
def home(request):
    return render(request, "pages/home.html", {"sections": SECTIONS, "counts": counts()})


def counts() -> dict[str, int]:
    """The figures of the home tiles (Step 18), read from the existing services: the offers to
    process, the items present (stock and dépôt-ventes) and the redistributions awaiting their
    confirmations. The unread notifications are already in every page (context processor)."""
    waiting = RedistributionStatus.AWAITING_CONFIRMATION
    return {
        "offers": OfferService().offers_to_process().count(),
        "stock": Item.objects.exclude(status=ItemStatus.LEFT).count(),
        "redistributions": sum(
            1 for r in RedistributionService().to_follow() if r.status == waiting
        ),
    }
