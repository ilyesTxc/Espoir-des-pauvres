"""Notification panel of the member (Step 17): the personal links to pass on to the parties without
email (or whose email could not be sent), and the notices (refusals, confirmed orders). A member
only ever sees and changes their own notifications (NotificationService)."""

from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from app.models import Notification
from app.services import NotificationService
from app.views.access import member_required

# The latest notices shown on the page (the links to pass on are always all shown).
SHOWN_NOTICES = 50


@never_cache  # the page shows personal links
@member_required
def notification_list(request):
    service = NotificationService()
    pending = service.pending_links(request.member).select_related(
        "confirmation__order", "confirmation"
    )
    notices = service.for_member(request.member)[:SHOWN_NOTICES]
    return render(request, "notifications/list.html", {"pending": pending, "notices": notices})


@require_POST
@member_required
def notification_read(request, pk):
    try:
        NotificationService().mark_read(request.member, pk)
    except Notification.DoesNotExist:  # another member's notice, or none
        raise Http404("Unknown notification.") from None
    return redirect("notifications")


@require_POST
@member_required
def notification_read_all(request):
    NotificationService().mark_all_read(request.member)
    return redirect("notifications")
