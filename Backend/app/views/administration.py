"""Administration (administrators only): the accounts and the backups.

Accounts: the rules are AuthService's (password rules, free username, a new account is never an
administrator, only an administrator (de)activates). Backups: BackupService's (sequence diagram 6):
make and download a backup; restore one after an explicit confirmation."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from app.enums import BackupKind
from app.exceptions import BackupError
from app.forms import AccountForm, RestoreForm
from app.models import Backup, Member
from app.services import AuthService, BackupService
from app.views.access import admin_required
from app.views.errors import show_errors


@admin_required
def accounts(request):
    return _page(request, AccountForm())


@require_POST
@admin_required
def account_create(request):
    form = AccountForm(request.POST)
    if form.is_valid():
        try:
            member = AuthService().create_member(**form.cleaned_data)
        except ValidationError as error:  # username taken, email or password rules
            show_errors(form, error)
        else:
            messages.success(request, f"Compte « {member.username} » créé.")
            return redirect("administration")
    return _page(request, form)


@require_POST
@admin_required
def account_deactivate(request, pk):
    member = _account(request, pk)
    AuthService().deactivate_member(request.member, member)
    messages.success(
        request, f"Compte « {member.username} » désactivé (ses sessions sont fermées)."
    )
    return redirect("administration")


@require_POST
@admin_required
def account_reactivate(request, pk):
    member = _account(request, pk)
    AuthService().reactivate_member(request.member, member)
    messages.success(request, f"Compte « {member.username} » réactivé.")
    return redirect("administration")


@require_POST
@admin_required
def backup_create(request):
    """ "Download a backup": make it now, then offer its file (sequence diagram 6)."""
    try:
        backup = BackupService().create(BackupKind.MANUAL, actor=request.member)
    except BackupError:
        messages.error(request, "Backup failed, please try again")  # text of sequence 6
    else:
        messages.success(
            request, f"Sauvegarde terminée le {_when(backup)}. Téléchargez-la ci-dessous."
        )
    return redirect("administration")


@never_cache
@admin_required
def backup_download(request, pk):
    """The backup file, only if it is intact (it holds personal data: never cached)."""
    backup = _backup(request, pk)
    if not BackupService().verify_integrity(backup):
        messages.error(request, "Ce fichier de sauvegarde est absent ou abîmé.")
        return redirect("administration")
    return FileResponse(
        backup.path.open("rb"),
        as_attachment=True,
        filename=backup.file_path,
        content_type="application/json",
    )


@never_cache
@require_http_methods(["GET", "POST"])
@admin_required
def backup_restore(request, pk):
    """GET: what will happen and the confirmation box. POST with the box ticked: restore.

    All the sessions end with the restore, so the administrator logs in again.
    """
    backup = _backup(request, pk)
    # Bound on every POST: an unticked box sends nothing, and `request.POST or None` would then
    # skip the check and its error message.
    form = RestoreForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            safety = BackupService().restore(request.member, backup, confirmed=True)
        except BackupError as error:
            form.add_error(None, str(error))
        else:
            AuthService().logout(request)
            messages.success(
                request,
                f"Données restaurées depuis la sauvegarde du {_when(backup)}. Les données "
                f"d'avant sont dans la sauvegarde du {_when(safety)}. Reconnectez-vous.",
            )
            return redirect("login")
    return render(request, "administration/restore.html", {"backup": backup, "form": form})


def _page(request, form):
    return render(
        request,
        "administration/accounts.html",
        {
            "members": AuthService().members(request.member),
            "backups": BackupService().backups(request.member),
            "form": form,
        },
    )


def _backup(request, pk) -> Backup:
    try:
        return BackupService().backups(request.member).get(pk=pk)
    except Backup.DoesNotExist:
        raise Http404("Unknown backup.") from None


def _when(backup) -> str:
    return timezone.localtime(backup.created_at).strftime("%d/%m/%Y à %H:%M")


def _account(request, pk) -> Member:
    try:
        return AuthService().members(request.member).get(pk=pk)
    except Member.DoesNotExist:
        raise Http404("Unknown account.") from None
