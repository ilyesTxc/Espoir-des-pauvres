"""Login and logout pages (activity diagram 1). The rules are AuthService's: one message for every
wrong login, lockout of an IP address after 5 failures, 1-hour session."""

from django import forms
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from app.exceptions import InvalidCredentials
from app.services import AuthService


class LoginForm(forms.Form):
    username = forms.CharField(label="Nom d'utilisateur", max_length=150)
    password = forms.CharField(label="Mot de passe", strip=False, widget=forms.PasswordInput)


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
    """Close the session ("Se déconnecter"). POST only, so another site cannot log a member out."""
    AuthService().logout(request)
    messages.info(request, "Vous êtes déconnecté.")
    return redirect("login")


def _next_page(request) -> str:
    target = request.POST.get("next") or request.GET.get("next") or ""
    if url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return "/"
