"""Who may open a page: a logged-in member, or an administrator."""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from app.services import AuthService


def member_required(view):
    """The page needs a logged-in active member; otherwise the login page, then back here.

    The member is `request.member`. A session older than the timeout, or of a deactivated member,
    counts as not logged in.
    """

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        member = AuthService().current_member(request)
        if member is None or not member.is_active:
            return redirect_to_login(request.get_full_path())
        request.member = member
        return view(request, *args, **kwargs)

    return wrapper


def admin_required(view):
    """The page needs a logged-in administrator (`Member.is_admin`); a member gets 403."""

    @member_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.member.is_admin:
            raise PermissionDenied("Only an administrator can open this page.")
        return view(request, *args, **kwargs)

    return wrapper
