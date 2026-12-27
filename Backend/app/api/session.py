"""Session: the CSRF cookie, log in and out, the member, their password, the dashboard and the
lists the forms choose from."""

from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.debug import sensitive_variables

from app.api.http import PUBLIC, ApiError, api, body, valid
from app.exceptions import InvalidCredentials
from app.forms import (
    ConsignmentForm,
    DecisionForm,
    DirectGiftForm,
    GardeMeubleForm,
    SearchForm,
    garde_meubles,
    storage_places,
)
from app.labels import label
from app.services import AuthService, NotificationService
from app.services.search_service import PRESENT
from app.views.auth import LoginForm, PasswordForm
from app.views.pages import counts


def _me(member) -> dict:
    return {
        "username": member.username,
        "name": str(member),
        "is_admin": member.is_admin,
        "unread": NotificationService().unread_count(member),
    }


@ensure_csrf_cookie
@api("GET", access=PUBLIC)
def csrf(request):
    return {}


@sensitive_variables()
@api("POST", access=PUBLIC)
def login(request):
    data = valid(LoginForm(body(request)))
    try:
        member = AuthService().login(request, data["username"], data["password"])
    except InvalidCredentials as error:  # also TooManyAttempts
        raise ApiError(401, str(error)) from None
    return _me(member)


@api("POST")
def logout(request):
    AuthService().logout(request)
    return {"message": "You are logged out."}


@api("GET")
def me(request):
    return _me(request.member)


@sensitive_variables()
@api("POST")
def password(request):
    data = valid(PasswordForm(body(request)))
    request.user = request.member  # as the page does: the session is rebuilt for this member
    try:
        AuthService().change_password(request.member, data["old_password"], data["new_password"])
    except InvalidCredentials:
        message = "The current password is wrong."
        raise ApiError(400, message, {"old_password": [message]}) from None
    except ValidationError as error:  # the password rules
        raise ApiError(400, " ".join(error.messages), {"new_password": error.messages}) from None
    update_session_auth_hash(request, request.member)
    return {"message": "Your password has been changed."}


@api("GET")
def dashboard(request):
    return {**counts(), "unread": NotificationService().unread_count(request.member)}


def _choices(queryset) -> list[dict]:
    return [{"id": element.pk, "name": str(element)} for element in queryset.all()]


@api("GET")
def lookups(request):
    """The choices of the forms: the same lists as the Django forms."""
    fields = {
        "categories": SearchForm.base_fields["category"],
        "carriers": DecisionForm.base_fields["carriers"],
        "vehicles": DecisionForm.base_fields["vehicles"],
        "shops": ConsignmentForm.base_fields["shop"],
        "beneficiaries": GardeMeubleForm.base_fields["collector"],
        "requesters": DirectGiftForm.base_fields["requester"],
    }
    choices = {name: _choices(field.queryset) for name, field in fields.items()}
    return {
        **choices,
        "places": _choices(garde_meubles()),
        # The filters of the search: every place an item can be at, and its possible states.
        "storage_places": _choices(storage_places()),
        "item_statuses": [{"value": s.value, "label": label(s, "item")} for s in PRESENT],
    }
