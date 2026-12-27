"""Administration (administrators only): the accounts, the backups and the annual report.

Accounts: the rules are AuthService's (password rules, free username, a new account is a member;
an administrator changes an account, its role and its password, the last administrator keeps the
role: CR-09). Backups: BackupService's (sequence diagram 6): make and download a backup; restore
one after an explicit confirmation; the 30 latest are kept (CR-32). Annual report: the PDF of a
chosen year (CR-10). The reference data pages are in reference_data.py."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from app.enums import BackupKind
from app.exceptions import BackupError
from app.forms import AccountEditForm, AccountForm, AnnualReportForm, RestoreForm, SetPasswordForm
from app.models import Backup, Member
from app.services import AuthService, BackupService, PdfService, StatisticsService
from app.views.access import admin_required
from app.views.errors import show_errors
from app.views.once import AlreadySent, once
from app.views.pdf import pdf_response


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
            messages.success(request, f'Account "{member.username}" created.')
            return redirect("administration")
    return _page(request, form)


@require_POST
@admin_required
def account_deactivate(request, pk):
    member = _account(request, pk)
    try:
        AuthService().deactivate_member(request.member, member)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(
            request, f'Account "{member.username}" deactivated (its sessions are closed).'
        )
    return redirect("administration")


@require_POST
@admin_required
def account_reactivate(request, pk):
    member = _account(request, pk)
    AuthService().reactivate_member(request.member, member)
    messages.success(request, f'Account "{member.username}" reactivated.')
    return redirect("administration")


@require_http_methods(["GET", "POST"])
@admin_required
def account_edit(request, pk):
    """Change the name, email, phone and role of an account (CR-09)."""
    member = _account(request, pk)
    initial = {k: getattr(member, k) for k in ("full_name", "phone", "email")}
    form = AccountEditForm(request.POST or None, initial={**initial, "is_admin": member.is_staff})
    if request.method == "POST" and form.is_valid():
        try:
            with once(request):
                AuthService().update_member(request.member, member, **form.cleaned_data)
        except AlreadySent:
            messages.info(request, "This form was already sent.")
            return redirect("administration")
        except ValidationError as error:  # name, email, last administrator
            show_errors(form, error)
        else:
            messages.success(request, f'Account "{member.username}" saved.')
            return redirect("administration")
    return render(request, "administration/account_edit.html", {"account": member, "form": form})


@sensitive_post_parameters("password", "password_again")
@never_cache
@require_http_methods(["GET", "POST"])
@admin_required
def account_password(request, pk):
    """Set a new password for an account; its sessions end (CR-09)."""
    member = _account(request, pk)
    form = SetPasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with once(request):
                AuthService().set_member_password(
                    request.member, member, form.cleaned_data["password"]
                )
        except AlreadySent:
            messages.info(request, "This form was already sent.")
            return redirect("administration")
        except ValidationError as error:  # the password rules
            form.add_error("password", error.messages)
        else:
            own = member.pk == request.member.pk
            if own:  # this session was closed with the others: end it cleanly here too
                AuthService().logout(request)
            messages.success(
                request,
                f'New password of "{member.username}" saved; their sessions are closed.',
            )
            return redirect("login" if own else "administration")
    return render(
        request, "administration/account_password.html", {"account": member, "form": form}
    )


@never_cache
@admin_required
def annual_report(request):
    """The annual report page: choose the year, download the PDF (CR-10)."""
    years = StatisticsService().years()
    form = AnnualReportForm(request.GET or None, years=years, initial={"year": years[0]})
    if request.GET and form.is_valid():
        year = form.cleaned_data["year"]
        report = PdfService().annual_report(year, StatisticsService().sections(year))
        return pdf_response(report, f"annual-report-{year}", download=True)
    return render(request, "administration/annual_report.html", {"form": form})


@require_POST
@admin_required
def backup_create(request):
    """ "Download a backup": make it now, then offer its file (sequence diagram 6)."""
    try:
        backup = BackupService().create(BackupKind.MANUAL, actor=request.member)
    except BackupError:
        messages.error(request, "Backup failed, please try again")  # text of sequence 6
    else:
        messages.success(request, f"Backup completed on {_when(backup)}. Download it below.")
    return redirect("administration")


@never_cache
@admin_required
def backup_download(request, pk):
    """The backup file, only if it is intact (it holds personal data: never cached)."""
    backup = _backup(request, pk)
    if not BackupService().verify_integrity(backup):
        messages.error(request, "This backup file is missing or damaged.")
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
                f"Data restored from the backup of {_when(backup)}. The previous data are in "
                f"the backup of {_when(safety)}. Please log in again.",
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
    return timezone.localtime(backup.created_at).strftime("%d/%m/%Y at %H:%M")


def _account(request, pk) -> Member:
    try:
        return AuthService().members(request.member).get(pk=pk)
    except Member.DoesNotExist:
        raise Http404("Unknown account.") from None
