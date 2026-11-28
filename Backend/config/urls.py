"""Addresses of the web pages.

Every page needs a logged-in member, except the login page and the public confirmation page of a
personal link. The confirmation address is CONFIRMATION_LINK_BASE_URL + token (no final slash), as
written in the emails.
"""

from django.urls import path

from app.views import auth, confirmation, pages

urlpatterns = [
    path("connexion/", auth.login_view, name="login"),
    path("deconnexion/", auth.logout_view, name="logout"),
    path("", pages.home, name="home"),
    path("offres/", pages.section, {"section": "offers"}, name="offers"),
    path("stock/", pages.section, {"section": "stock"}, name="stock"),
    path("recherche/", pages.section, {"section": "search"}, name="search"),
    path("statistiques/", pages.section, {"section": "statistics"}, name="statistics"),
    path("administration/", pages.administration, name="administration"),
    path("confirmations/<str:token>", confirmation.confirmation_view, name="confirmation"),
]
