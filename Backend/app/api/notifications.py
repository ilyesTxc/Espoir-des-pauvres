"""The notification panel of the member: links to pass on, refusals, confirmed orders."""

from app.api import serializers as out
from app.api.http import api, paginate
from app.services import NotificationService


@api("GET")
def notifications(request):
    service = NotificationService()
    pending = service.pending_links(request.member).select_related("confirmation")
    return {
        **paginate(request, service.for_member(request.member), out.notification),
        "pending": [
            {
                **out.notification(notice),
                "party": notice.confirmation.party_name,
                "expires_at": out.when(notice.confirmation.expires_at),
            }
            for notice in pending
        ],
        "unread": service.unread_count(request.member),
    }


@api("POST")
def read(request, pk):
    NotificationService().mark_read(request.member, pk)  # only the member's own: 404 otherwise
    return {"unread": NotificationService().unread_count(request.member)}


@api("POST")
def read_all(request):
    NotificationService().mark_all_read(request.member)
    return {"unread": 0}
