"""Addresses of the JSON API, under /api/."""

from django.urls import path, re_path

from app.api import (
    administration,
    confirmation,
    http,
    notifications,
    offers,
    public,
    redistributions,
    session,
    statistics,
    stock,
)

urlpatterns = [
    # Session
    path("csrf/", session.csrf),
    path("login/", session.login),
    path("logout/", session.logout),
    path("me/", session.me),
    path("password/", session.password),
    path("dashboard/", session.dashboard),
    path("lookups/", session.lookups),
    # Offers
    path("offers/", offers.offers),
    path("offers/<str:reference>/", offers.offer),
    path("offers/<str:reference>/decision/", offers.decision),
    path("offers/<str:reference>/lines/", offers.lines),
    path("offers/<str:reference>/lines/<int:pk>/", offers.line),
    path("offers/<str:reference>/receipt/", offers.receipt),
    path("offers/<str:reference>/pdf/<str:kind>/", offers.document),
    # Stock and search
    path("stock/", stock.stock),
    path("stock/pdf/", stock.stock_pdf),
    path("stock/places/<int:pk>/pdf/", stock.place_pdf),
    path("items/<str:reference>/", stock.item),
    path("items/<str:reference>/place/", stock.place),
    path("items/<str:reference>/take-back/", stock.take_back),
    path("items/<str:reference>/pdf/", stock.item_pdf),
    path("items/<str:reference>/redistributions/", redistributions.record),
    path("search/", stock.search),
    # Redistributions
    path("redistributions/", redistributions.redistributions),
    path("redistributions/<int:pk>/", redistributions.redistribution),
    path("redistributions/<int:pk>/pdf/", redistributions.shuttle_sheet),
    # Statistics
    path("statistics/", statistics.statistics),
    path("statistics/years/", statistics.years),
    path("statistics/monthly/", statistics.monthly),
    path("statistics/details/", statistics.details),
    path("statistics/pdf/", statistics.pdf),
    # Notifications
    path("notifications/", notifications.notifications),
    path("notifications/read/", notifications.read_all),
    path("notifications/<int:pk>/read/", notifications.read),
    # Administration
    path("administration/accounts/", administration.accounts),
    path("administration/accounts/<int:pk>/", administration.account),
    path("administration/accounts/<int:pk>/deactivate/", administration.deactivate),
    path("administration/accounts/<int:pk>/reactivate/", administration.reactivate),
    path("administration/accounts/<int:pk>/password/", administration.account_password),
    path("administration/reference/", administration.reference_kinds),
    path("administration/reference/<slug:kind>/", administration.reference_list),
    path("administration/reference/<slug:kind>/<int:pk>/", administration.reference_item),
    path("administration/annual-report/", administration.annual_report),
    path("administration/backups/", administration.backups),
    path("administration/backups/<int:pk>/download/", administration.backup_download),
    path("administration/backups/<int:pk>/restore/", administration.restore),
    # Public: the figures of the home page
    path("public/figures/", public.figures),
    # Public: a personal confirmation link
    path("confirmations/<str:token>/", confirmation.confirmation),
    path("confirmations/<str:token>/confirm/", confirmation.confirm),
    path("confirmations/<str:token>/refuse/", confirmation.refuse),
    path("confirmations/<str:token>/delivery/", confirmation.delivery),
    path("confirmations/<str:token>/sale/", confirmation.sale),
    # Anything else under /api/ is unknown (never the HTML 404 page).
    re_path(r"^.*$", lambda request: http.error_response(404, "Unknown address.")),
]
