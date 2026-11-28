"""Home page with the menu of the modules, and the pages of the modules not built yet."""

from django.shortcuts import render

from app.views.access import member_required

# The modules of the menu (README): page name -> title and what the page offers.
SECTIONS = {
    "offers": ("Offres", "Enregistrer une offre, décider, suivre les confirmations."),
    "stock": ("Stock", "Voir le stock par lieu, la fiche d'un objet, changer de lieu, reprendre."),
    "search": ("Recherche", "Chercher un objet par catégorie, mots-clés et propriétés."),
    "redistributions": ("Redistributions", "Redistribuer un objet et suivre les confirmations."),
    "statistics": ("Statistiques", "Chiffres de l'année, impression et export PDF."),
}


@member_required
def home(request):
    return render(request, "pages/home.html", {"sections": SECTIONS})


@member_required
def section(request, section: str):
    """The page of a module whose screens come with a later step (statistics)."""
    title, purpose = SECTIONS[section]
    return render(request, "pages/section.html", {"title": title, "purpose": purpose})
