"""What every endpoint shares: who may call it, the JSON body, the one shape of an error, the
pages of a list.

An error is always {"error": "...", "fields": {"name": ["..."]}}.
"""

from __future__ import annotations

import json
import logging
from functools import wraps

from django import forms
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import Http404, HttpResponseBase, JsonResponse, QueryDict
from django.views.csrf import csrf_failure as html_csrf_failure
from django.views.decorators.cache import never_cache

from app.exceptions import (
    BackupError,
    InvalidSearchCriteria,
    OrderError,
    ReferenceInUse,
    StockError,
)
from app.services import AuthService
from app.views.once import AlreadySent
from app.views.pagination import PAGE_SIZE

PUBLIC, MEMBER, ADMIN = "public", "member", "admin"
MAX_PAGE_SIZE = 100
CORRECT_THE_ERRORS = "Please correct the errors below."
logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, message: str, fields: dict | None = None):
        super().__init__(message)
        self.status, self.message, self.fields = status, message, fields or {}


def error_response(status: int, message: str, fields: dict | None = None) -> JsonResponse:
    return JsonResponse({"error": message, "fields": fields or {}}, status=status)


def api(*methods: str, access: str = MEMBER):
    """An endpoint answering `methods`, for `access`. The view returns a dictionary (200), a
    (dictionary, status) pair or a ready response; its exceptions become the error shape.
    Nothing is cached (the answers hold personal data)."""

    def decorator(view):
        @never_cache
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            try:
                if access != PUBLIC:
                    _authenticate(request, access)
                if request.method not in methods:
                    raise ApiError(405, "Method not allowed.")
                result = view(request, *args, **kwargs)
            except Exception as error:
                return _to_response(error)
            if isinstance(result, HttpResponseBase):
                return result
            payload, status = result if isinstance(result, tuple) else (result, 200)
            return JsonResponse(payload, status=status)

        wrapper.api_access, wrapper.api_methods = access, methods
        return wrapper

    return decorator


def _authenticate(request, access) -> None:
    member = AuthService().current_member(request)
    if member is None or not member.is_active:
        raise ApiError(401, "You are not logged in.")
    if access == ADMIN and not member.is_admin:
        raise ApiError(403, "Only an administrator can open this page.")
    request.member = member


def _to_response(error: Exception) -> JsonResponse:
    """The answer for an exception, with the statuses the Django pages use."""
    match error:
        case ApiError():
            return error_response(error.status, error.message, error.fields)
        case Http404():
            return error_response(404, str(error))
        case ObjectDoesNotExist():
            return error_response(404, "Unknown element.")
        case PermissionDenied():
            return error_response(403, str(error) or "Forbidden.")
        case ValidationError():
            return error_response(400, *_validation(error))
        case InvalidSearchCriteria():
            return error_response(400, str(error))
        case OrderError() | StockError() | ReferenceInUse() | BackupError():
            return error_response(409, str(error))
        case AlreadySent():
            return error_response(409, "This form was already sent.")
        case _:
            logger.exception("Unexpected error in the API.")
            return error_response(500, "Something went wrong on the server.")


def _validation(error: ValidationError) -> tuple[str, dict]:
    if not hasattr(error, "error_dict"):
        return " ".join(error.messages), {}
    fields = error.message_dict
    general = fields.pop("__all__", [])
    return " ".join(general) or CORRECT_THE_ERRORS, fields


def body(request) -> dict:
    """The JSON object of the request ({} for an empty body)."""
    if not request.body:
        return {}
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        raise ApiError(400, "The request is not valid JSON.") from None
    if not isinstance(data, dict):
        raise ApiError(400, "The request must be a JSON object.")
    return data


def form_errors(form, prefix: str = "") -> ApiError:
    """The errors of an invalid Django form as an ApiError (`prefix`: "donor.", "lines.0.")."""
    fields = {name: [str(m) for m in messages] for name, messages in form.errors.items()}
    general = fields.pop("__all__", [])
    fields = {f"{prefix}{name}": messages for name, messages in fields.items()}
    return ApiError(400, " ".join(general) or CORRECT_THE_ERRORS, fields)


def valid(form, prefix: str = "") -> dict:
    """The cleaned data of the form; its errors as a 400 otherwise."""
    _as_typed(form, prefix)
    if not form.is_valid():
        raise form_errors(form, prefix)
    return form.cleaned_data


def _as_typed(form, prefix: str) -> None:
    """JSON values as an HTML form sends them: Django's fields expect text (a list for a multiple
    choice) and crash on anything else. A query string is text already."""
    if isinstance(form.data, QueryDict):
        return
    data, wrong = {}, {}
    for name, value in form.data.items():
        field = form.fields.get(name)
        if field is None:
            data[name] = value
            continue
        many = getattr(field.widget, "allow_multiple_selected", False)
        values = value if many and isinstance(value, list) else [value]
        if (many and not isinstance(value, list | None)) or any(
            isinstance(v, list | dict) for v in values
        ):
            wrong[f"{prefix}{name}"] = ["Enter a valid value."]
            continue
        checkbox = isinstance(field, forms.BooleanField)
        texts = [v if v is None or checkbox else str(v) for v in values]
        data[name] = texts if many else texts[0]
    if wrong:
        raise ApiError(400, CORRECT_THE_ERRORS, wrong)
    form.data = data


def paginate(request, rows, serialize=None, *, many=None) -> dict:
    """One page of `rows` (?page=, ?page_size= up to 100, 50 by default). `serialize` turns a row
    into a dictionary; `many` turns the whole page at once (to load related rows together)."""
    try:
        size = int(request.GET.get("page_size", PAGE_SIZE))
    except ValueError:
        size = PAGE_SIZE
    page = Paginator(rows, max(1, min(size, MAX_PAGE_SIZE))).get_page(request.GET.get("page"))
    results = many(page.object_list) if many else [serialize(row) for row in page.object_list]
    return {
        "results": results,
        "page": page.number,
        "pages": page.paginator.num_pages,
        "count": page.paginator.count,
        "page_size": page.paginator.per_page,
    }


def csrf_failure(request, reason=""):
    """A refused CSRF token: the error shape for the API, Django's page elsewhere."""
    if request.path.startswith("/api/"):
        return error_response(403, "The security token is missing or has expired. Reload the page.")
    return html_csrf_failure(request, reason=reason)
