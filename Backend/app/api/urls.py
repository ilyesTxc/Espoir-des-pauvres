"""Addresses of the JSON API, under /api/."""

from django.urls import path, re_path

from app.api import (
    http,
    session,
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
    # Anything else under /api/ is unknown (never the HTML 404 page).
    re_path(r"^.*$", lambda request: http.error_response(404, "Unknown address.")),
]
