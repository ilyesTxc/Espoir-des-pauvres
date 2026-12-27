"""Every address of the API: who may call it, and the one shape of an error."""

import pytest
from django.urls import get_resolver

from app.api.urls import urlpatterns

pytestmark = pytest.mark.django_db

SAMPLES = {"reference": "REF-0001", "pk": "1", "kind": "carriers", "token": "x"}


def endpoints():
    """(route, view) of every API address (the catch-all for unknown addresses left out)."""
    for pattern in urlpatterns:
        if not hasattr(pattern.callback, "api_access"):
            continue
        route = str(pattern.pattern)
        for name, value in SAMPLES.items():
            for converter in ("str", "int", "slug"):
                route = route.replace(f"<{converter}:{name}>", value)
        yield f"/api/{route}", pattern.callback


ALL = list(endpoints())
PROTECTED = [(path, view) for path, view in ALL if view.api_access != "public"]
ADMIN = [(path, view) for path, view in ALL if view.api_access == "admin"]


def call(client, path, view):
    method = view.api_methods[0].lower()
    return getattr(client, method)(path)


def test_every_route_is_an_api_endpoint():
    assert len(ALL) == len(urlpatterns) - 1
    assert get_resolver().resolve("/api/me/")


def test_only_login_csrf_the_figures_and_the_confirmation_links_are_public():
    public = {path for path, view in ALL if view.api_access == "public"}
    assert public == {
        "/api/csrf/",
        "/api/login/",
        "/api/public/figures/",
        "/api/confirmations/x/",
        "/api/confirmations/x/confirm/",
        "/api/confirmations/x/refuse/",
        "/api/confirmations/x/delivery/",
        "/api/confirmations/x/sale/",
    }
    assert all(("administration" in path) == (view.api_access == "admin") for path, view in ALL)


@pytest.mark.parametrize(("path", "view"), PROTECTED)
def test_an_anonymous_visitor_gets_401(anonymous, path, view):
    response = call(anonymous, path, view)
    assert response.status_code == 401
    assert response.json() == {"error": "You are not logged in.", "fields": {}}


@pytest.mark.parametrize(("path", "view"), ADMIN)
def test_a_member_gets_403_on_administration(api, path, view):
    response = call(api, path, view)
    assert response.status_code == 403
    assert set(response.json()) == {"error", "fields"}


def test_an_unknown_address_and_a_wrong_method_have_the_error_shape(api):
    assert api.get("/api/nothing/").json() == {"error": "Unknown address.", "fields": {}}
    response = api.delete("/api/me/")
    assert response.status_code == 405 and response.json()["error"] == "Method not allowed."


def test_a_body_that_is_not_json_is_refused(api):
    response = api.generic("POST", "/api/password/", "{oops", "application/json")
    assert response.status_code == 400
    assert response.json()["error"] == "The request is not valid JSON."
    assert api.generic("POST", "/api/password/", "[1]", "application/json").status_code == 400


def test_answers_are_never_cached(api):
    assert "no-store" in api.get("/api/me/")["Cache-Control"]


def test_an_unexpected_error_answers_500_without_details(api, monkeypatch):
    def boom():
        raise RuntimeError("secret detail")

    monkeypatch.setattr("app.api.session.counts", boom)
    response = api.get("/api/dashboard/")
    assert response.status_code == 500
    assert "secret detail" not in response.content.decode()
