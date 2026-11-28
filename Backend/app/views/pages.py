"""Home page with the menu of the modules, and the module pages."""

from django.shortcuts import render

from app.views.access import admin_required, member_required

# The modules of the menu (README): title and what each page will offer.
SECTIONS = {
    "offers": ("Offres", "Enregistrer une offre, décider, suivre les confirmations."),
    "stock": ("Stock", "Voir le stock par lieu, changer de lieu, redistribuer, reprendre."),
    "search": ("Recherche", "Chercher un objet par catégorie, mots-clés et propriétés."),
    "statistics": ("Statistiques", "Chiffres de l'année, impression et export PDF."),
}


@member_required
def home(request):
    return render(request, "pages/home.html", {"sections": SECTIONS})


@member_required
def section(request, section: str):
    """The page of a module. Its content comes with the step that builds the module."""
    title, purpose = SECTIONS[section]
    return render(request, "pages/section.html", {"title": title, "purpose": purpose})


@admin_required
def administration(request):
    """Administration (accounts, backups, settings): administrators only."""
    return render(
        request,
        "pages/section.html",
        {
            "title": "Administration",
            "purpose": "Comptes, sauvegarde et restauration, rapport annuel, paramètres.",
        },
    )
