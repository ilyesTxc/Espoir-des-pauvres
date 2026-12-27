"""Addresses of the web pages.

Every page needs a logged-in member, except the login page, the public confirmation page of a
personal link and the empty shell of the web application (its data comes from /api/). The
confirmation address is CONFIRMATION_LINK_BASE_URL + token (no final slash), as written in the
emails. The addresses are in English, as the interface (Step 15b).
"""

from django.urls import include, path

from app.views import (
    administration,
    auth,
    confirmation,
    notifications,
    offers,
    pages,
    pdf,
    redistributions,
    reference_data,
    search,
    spa,
    statistics,
    stock,
)

urlpatterns = [
    # JSON API of the web application (Frontend/)
    path("api/", include("app.api.urls")),
    # The web application: every one of its addresses gets index.html (React Router does the rest)
    path("app/", spa.index, name="spa"),
    path("app/<path:path>", spa.index, name="spa"),
    path("confirm/<str:token>", spa.confirm, name="spa_confirm"),
    path("login/", auth.login_view, name="login"),
    path("logout/", auth.logout_view, name="logout"),
    path("password/", auth.password_view, name="password"),
    path("", pages.home, name="home"),
    # Offers
    path("offers/", offers.offer_list, name="offers"),
    path("offers/new/", offers.offer_new, name="offer_new"),
    path("offers/<str:reference>/", offers.offer_detail, name="offer_detail"),
    path("offers/<str:reference>/decision/", offers.offer_decide, name="offer_decide"),
    path("offers/<str:reference>/line/", offers.offer_add_line, name="offer_add_line"),
    path("offers/<str:reference>/receipt/", offers.offer_receive, name="offer_receive"),
    path("offers/<str:reference>/edit/", offers.offer_edit, name="offer_edit"),
    path("offers/<str:reference>/lines/<int:pk>/", offers.offer_line_edit, name="offer_line_edit"),
    path(
        "offers/<str:reference>/lines/<int:pk>/delete/",
        offers.offer_line_delete,
        name="offer_line_delete",
    ),
    path(
        "offers/<str:reference>/pdf/reception/",
        pdf.offer_reception_pdf,
        name="offer_reception_pdf",
    ),
    path("offers/<str:reference>/pdf/tracking/", pdf.offer_tracking_pdf, name="offer_tracking_pdf"),
    path(
        "offers/<str:reference>/pdf/referencing/",
        pdf.offer_referencing_pdf,
        name="offer_referencing_pdf",
    ),
    path("offers/<str:reference>/pdf/items/", pdf.offer_items_pdf, name="offer_items_pdf"),
    # Stock
    path("stock/", stock.stock_by_place, name="stock"),
    path("stock/pdf/", pdf.stock_pdf, name="stock_pdf"),
    path("stock/places/<int:pk>/pdf/", pdf.stock_place_pdf, name="stock_place_pdf"),
    path("stock/items/<str:reference>/", stock.item_detail, name="item_detail"),
    path("stock/items/<str:reference>/place/", stock.item_move, name="item_move"),
    path("stock/items/<str:reference>/take-back/", stock.item_take_back, name="item_take_back"),
    path("stock/items/<str:reference>/pdf/", pdf.item_pdf, name="item_pdf"),
    # Search
    path("search/", search.search, name="search"),
    # Redistributions
    path("redistributions/", redistributions.redistribution_list, name="redistributions"),
    path(
        "redistributions/new/<str:reference>/",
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
    path("statistics/", statistics.statistics, name="statistics"),
    path("statistics/pdf/", statistics.statistics_pdf, name="statistics_pdf"),
    # Administration (administrators only)
    path("administration/", administration.accounts, name="administration"),
    path("administration/accounts/", administration.account_create, name="account_create"),
    path(
        "administration/accounts/<int:pk>/deactivate/",
        administration.account_deactivate,
        name="account_deactivate",
    ),
    path(
        "administration/accounts/<int:pk>/reactivate/",
        administration.account_reactivate,
        name="account_reactivate",
    ),
    path(
        "administration/accounts/<int:pk>/edit/",
        administration.account_edit,
        name="account_edit",
    ),
    path(
        "administration/accounts/<int:pk>/password/",
        administration.account_password,
        name="account_password",
    ),
    path("administration/annual-report/", administration.annual_report, name="annual_report"),
    # Reference data (administrators only, CR-06)
    path("administration/settings/", reference_data.reference_index, name="reference_index"),
    path(
        "administration/settings/<slug:kind>/",
        reference_data.reference_list,
        name="reference_list",
    ),
    path(
        "administration/settings/<slug:kind>/<int:pk>/",
        reference_data.reference_edit,
        name="reference_edit",
    ),
    path(
        "administration/settings/<slug:kind>/<int:pk>/delete/",
        reference_data.reference_delete,
        name="reference_delete",
    ),
    path("administration/backups/", administration.backup_create, name="backup_create"),
    path(
        "administration/backups/<int:pk>/download/",
        administration.backup_download,
        name="backup_download",
    ),
    path(
        "administration/backups/<int:pk>/restore/",
        administration.backup_restore,
        name="backup_restore",
    ),
    # Notification panel of the member
    path("notifications/", notifications.notification_list, name="notifications"),
    path("notifications/read/", notifications.notification_read_all, name="notifications_read_all"),
    path("notifications/<int:pk>/read/", notifications.notification_read, name="notification_read"),
    # Public page of a personal link
    path("confirmations/<str:token>", confirmation.confirmation_view, name="confirmation"),
]
