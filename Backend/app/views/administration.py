"""Administration: the accounts (administrators only). Rules are AuthService's: password rules,
free username, a new account is never an administrator, only an administrator (de)activates."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from app.forms import AccountForm
from app.models import Member
from app.services import AuthService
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


def _page(request, form):
    members = AuthService().members(request.member)
    return render(request, "administration/accounts.html", {"members": members, "form": form})


def _account(request, pk) -> Member:
    try:
        return AuthService().members(request.member).get(pk=pk)
    except Member.DoesNotExist:
        raise Http404("Unknown account.") from None
