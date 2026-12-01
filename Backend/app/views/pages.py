"""Home page with the menu of the modules."""

from django.shortcuts import render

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
    return render(request, "pages/home.html", {"sections": SECTIONS})
