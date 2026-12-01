"""Login and logout pages (activity diagram 1). The rules are AuthService's: one message for every
wrong login, lockout of an IP address after 5 failures, 1-hour session."""

from django import forms
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from app.exceptions import InvalidCredentials
from app.services import AuthService
from app.views.access import member_required


class LoginForm(forms.Form):
    username = forms.CharField(label="Username", max_length=150)
    password = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput)


class PasswordForm(forms.Form):
    old_password = forms.CharField(
        label="Current password", strip=False, widget=forms.PasswordInput
    )
    new_password = forms.CharField(label="New password", strip=False, widget=forms.PasswordInput)
    new_password_again = forms.CharField(
        label="New password again", strip=False, widget=forms.PasswordInput
    )

    def clean(self):
        data = super().clean()
        if data.get("new_password") != data.get("new_password_again"):
            self.add_error("new_password_again", "The two new passwords are not the same.")
        return data


@sensitive_post_parameters("password")
@never_cache
@require_http_methods(["GET", "POST"])
def login_view(request):
    """Show the login form; on success go to the asked page (same site only) or the home page."""
    auth = AuthService()
    if auth.current_member(request) is not None:
        return redirect("home")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            auth.login(request, form.cleaned_data["username"], form.cleaned_data["password"])
        except InvalidCredentials as error:  # also TooManyAttempts
            form.add_error(None, str(error))
        else:
            return redirect(_next_page(request))
    return render(request, "auth/login.html", {"form": form, "next": _next_page(request)})


@require_POST
def logout_view(request):
    """Close the session ("Log out"). POST only, so another site cannot log a member out."""
    AuthService().logout(request)
    messages.info(request, "You are logged out.")
    return redirect("login")


def _next_page(request) -> str:
    target = request.POST.get("next") or request.GET.get("next") or ""
    if url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return "/"


@sensitive_post_parameters("old_password", "new_password", "new_password_again")
@never_cache
@require_http_methods(["GET", "POST"])
@member_required
def password_view(request):
    """The member changes their own password (AuthService.change_password: the current one is
    checked, the new one must pass the password rules). Step 17: the service had no page."""
    form = PasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        # The member of this session (checked by member_required). Set before the change: the lazy
        # request.user read afterwards would see another password and end this session.
        request.user = request.member
        try:
            AuthService().change_password(
                request.member, data["old_password"], data["new_password"]
            )
        except InvalidCredentials:
            form.add_error("old_password", "The current password is wrong.")
        except ValidationError as error:  # the password rules
            form.add_error("new_password", error.messages)
        else:
            update_session_auth_hash(request, request.member)  # this session stays open
            messages.success(request, "Your password has been changed.")
            return redirect("home")
    return render(request, "auth/password.html", {"form": form})
