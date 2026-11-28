"""Addresses of the web pages.

Every page needs a logged-in member, except the login page and the public confirmation page of a
personal link. The confirmation address is CONFIRMATION_LINK_BASE_URL + token (no final slash), as
written in the emails.
"""

from django.urls import path

from app.views import (
    administration,
    auth,
    confirmation,
    offers,
    pages,
    pdf,
    redistributions,
    search,
    statistics,
    stock,
)

urlpatterns = [
    path("connexion/", auth.login_view, name="login"),
    path("deconnexion/", auth.logout_view, name="logout"),
    path("", pages.home, name="home"),
    # Offers
    path("offres/", offers.offer_list, name="offers"),
    path("offres/nouvelle/", offers.offer_new, name="offer_new"),
    path("offres/<str:reference>/", offers.offer_detail, name="offer_detail"),
    path("offres/<str:reference>/decision/", offers.offer_decide, name="offer_decide"),
    path("offres/<str:reference>/ligne/", offers.offer_add_line, name="offer_add_line"),
    path("offres/<str:reference>/reception/", offers.offer_receive, name="offer_receive"),
    path("offres/<str:reference>/pdf/suivi/", pdf.offer_tracking_pdf, name="offer_tracking_pdf"),
    path(
        "offres/<str:reference>/pdf/referencement/",
        pdf.offer_referencing_pdf,
        name="offer_referencing_pdf",
    ),
    path("offres/<str:reference>/pdf/objets/", pdf.offer_items_pdf, name="offer_items_pdf"),
    # Stock
    path("stock/", stock.stock_by_place, name="stock"),
    path("stock/pdf/", pdf.stock_pdf, name="stock_pdf"),
    path("stock/objets/<str:reference>/", stock.item_detail, name="item_detail"),
    path("stock/objets/<str:reference>/lieu/", stock.item_move, name="item_move"),
    path("stock/objets/<str:reference>/reprise/", stock.item_take_back, name="item_take_back"),
    path("stock/objets/<str:reference>/pdf/", pdf.item_pdf, name="item_pdf"),
    # Search
    path("recherche/", search.search, name="search"),
    # Redistributions
    path("redistributions/", redistributions.redistribution_list, name="redistributions"),
    path(
        "redistributions/nouvelle/<str:reference>/",
        redistributions.redistribution_new,
        name="redistribution_new",
    ),
    path(
        "redistributions/<int:pk>/",
        redistributions.redistribution_detail,
        name="redistribution_detail",
    ),
    path("redistributions/<int:pk>/pdf/", pdf.shuttle_sheet_pdf, name="shuttle_sheet_pdf"),
    # Statistics
    path("statistiques/", statistics.statistics, name="statistics"),
    path("statistiques/pdf/", statistics.statistics_pdf, name="statistics_pdf"),
    # Administration (administrators only)
    path("administration/", administration.accounts, name="administration"),
    path("administration/comptes/", administration.account_create, name="account_create"),
    path(
        "administration/comptes/<int:pk>/desactiver/",
        administration.account_deactivate,
        name="account_deactivate",
    ),
    path(
        "administration/comptes/<int:pk>/reactiver/",
        administration.account_reactivate,
        name="account_reactivate",
    ),
    path("administration/sauvegardes/", administration.backup_create, name="backup_create"),
    path(
        "administration/sauvegardes/<int:pk>/telecharger/",
        administration.backup_download,
        name="backup_download",
    ),
    path(
        "administration/sauvegardes/<int:pk>/restaurer/",
        administration.backup_restore,
        name="backup_restore",
    ),
    # Public page of a personal link
    path("confirmations/<str:token>", confirmation.confirmation_view, name="confirmation"),
]
