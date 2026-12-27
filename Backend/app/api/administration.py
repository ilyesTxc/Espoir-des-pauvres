"""Administration (administrators only): accounts, reference data, annual report, backups."""

from django.core.exceptions import ValidationError
from django.views.decorators.debug import sensitive_variables

from app.api import serializers as out
from app.api.http import ADMIN, ApiError, api, body, form_errors, paginate, valid
from app.enums import BackupKind
from app.exceptions import BackupError
from app.forms import (
    REFERENCE_FORMS,
    AccountEditForm,
    AccountForm,
    AnnualReportForm,
    RestoreForm,
    SetPasswordForm,
)
from app.services import AuthService, BackupService, ReferenceDataService, StatisticsService
from app.services.reference_data_service import KINDS
from app.views import administration as pages
from app.views.once import once

# --- accounts --------------------------------------------------------------------------------


@sensitive_variables()
@api("GET", "POST", access=ADMIN)
def accounts(request):
    service = AuthService()
    if request.method == "GET":
        return paginate(request, service.members(request.member), out.member)
    data = valid(AccountForm(body(request)))
    with once(request):
        member = service.create_member(**data)
    return {**out.member(member), "message": f'Account "{member.username}" created.'}, 201


def _account(request, pk):
    return AuthService().members(request.member).get(pk=pk)  # unknown: 404


@api("GET", "PUT", access=ADMIN)
def account(request, pk):
    member = _account(request, pk)
    if request.method == "GET":
        return out.member(member)
    data = valid(AccountEditForm(body(request)))
    with once(request):
        AuthService().update_member(request.member, member, **data)
    return {**out.member(member), "message": f'Account "{member.username}" saved.'}


@api("POST", access=ADMIN)
def deactivate(request, pk):
    member = _account(request, pk)
    AuthService().deactivate_member(request.member, member)
    message = f'Account "{member.username}" deactivated (its sessions are closed).'
    return {**out.member(member), "message": message}


@api("POST", access=ADMIN)
def reactivate(request, pk):
    member = _account(request, pk)
    AuthService().reactivate_member(request.member, member)
    return {**out.member(member), "message": f'Account "{member.username}" reactivated.'}


@sensitive_variables()
@api("POST", access=ADMIN)
def account_password(request, pk):
    member = _account(request, pk)
    data = valid(SetPasswordForm(body(request)))
    try:
        with once(request):
            AuthService().set_member_password(request.member, member, data["password"])
    except ValidationError as error:  # the password rules
        raise ApiError(400, " ".join(error.messages), {"password": error.messages}) from None
    own = member.pk == request.member.pk
    if own:  # this session was closed with the others: end it cleanly here too
        AuthService().logout(request)
    message = f'New password of "{member.username}" saved; their sessions are closed.'
    return {"message": message, "logged_out": own}


# --- reference data ----------------------------------------------------------------------------


def _kind(key):
    if key not in KINDS:
        raise ApiError(404, "Unknown list.")
    return KINDS[key]


def _fields(form) -> list[dict]:
    """What the page needs to draw the form of a list."""
    fields = []
    for name, field in form.fields.items():
        choices = getattr(field, "choices", None)
        widget = type(field.widget).__name__
        fields.append(
            {
                "name": name,
                "label": field.label,
                "required": field.required,
                "type": "select"
                if choices is not None
                else "textarea"
                if widget == "Textarea"
                else "text",
                "choices": [{"value": str(value), "label": str(label)} for value, label in choices]
                if choices is not None
                else [],
            }
        )
    return fields


def _element(element, kind, label=None) -> dict:
    initial = REFERENCE_FORMS[kind.key](instance=element).initial
    return {
        "id": element.pk,
        "label": label or str(element),
        "values": {name: "" if value is None else str(value) for name, value in initial.items()},
    }


def _save(request, kind, element=None) -> object:
    form = REFERENCE_FORMS[kind.key](body(request), instance=element)
    if not form.is_valid():
        raise form_errors(form)
    with once(request):
        return ReferenceDataService().save(request.member, form.save(commit=False))


@api("GET", access=ADMIN)
def reference_kinds(request):
    return {
        "kinds": [{"key": k.key, "title": k.title, "singular": k.singular} for k in KINDS.values()]
    }


@api("GET", "POST", access=ADMIN)
def reference_list(request, kind):
    kind, service = _kind(kind), ReferenceDataService()
    if request.method == "POST":
        saved = _save(request, kind)
        message = f'{kind.singular.capitalize()} "{saved}" created.'
        return {**_element(saved, kind), "message": message}, 201
    if kind.key == "categories":
        rows = service.category_rows(request.member)
    else:
        rows = service.elements(request.member, kind)
    pair = (lambda row: row) if kind.key == "categories" else (lambda row: (row, str(row)))
    return {
        **paginate(request, rows, lambda row: _element(pair(row)[0], kind, pair(row)[1])),
        "title": kind.title,
        "singular": kind.singular,
        "fields": _fields(REFERENCE_FORMS[kind.key]()),
    }


@api("GET", "PUT", "DELETE", access=ADMIN)
def reference_item(request, kind, pk):
    kind, service = _kind(kind), ReferenceDataService()
    element = service.get(request.member, kind, pk)
    name = str(element)
    title = kind.singular.capitalize()
    if request.method == "DELETE":
        with once(request):
            service.delete(request.member, kind, pk)
        return {"message": f'{title} "{name}" deleted.'}
    if request.method == "PUT":
        saved = _save(request, kind, element)
        return {**_element(saved, kind), "message": f'{title} "{saved}" saved.'}
    return {
        **_element(element, kind),
        "usage": service.usage(element),
        "fields": _fields(REFERENCE_FORMS[kind.key](instance=element)),
    }


# --- annual report and backups ------------------------------------------------------------------


@api("GET", access=ADMIN)
def annual_report(request):
    valid(AnnualReportForm(request.GET, years=StatisticsService().years()))
    return pages.annual_report(request)


@api("GET", "POST", access=ADMIN)
def backups(request):
    service = BackupService()
    if request.method == "GET":
        return paginate(request, service.backups(request.member), out.backup)
    try:
        backup = service.create(BackupKind.MANUAL, actor=request.member)
    except BackupError:
        raise ApiError(409, "Backup failed, please try again") from None
    return {**out.backup(backup), "message": "Backup completed. Download it below."}, 201


def _backup(request, pk):
    return BackupService().backups(request.member).get(pk=pk)


@api("GET", access=ADMIN)
def backup_download(request, pk):
    if not BackupService().verify_integrity(_backup(request, pk)):
        raise ApiError(409, "This backup file is missing or damaged.")
    return pages.backup_download(request, pk)


@api("POST", access=ADMIN)
def restore(request, pk):
    """Replace all the data by the backup's; {"confirm": true} is required. Every session ends."""
    backup = _backup(request, pk)
    valid(RestoreForm(body(request)))
    BackupService().restore(request.member, backup, confirmed=True)
    AuthService().logout(request)
    return {"message": "Data restored. Please log in again.", "logged_out": True}
