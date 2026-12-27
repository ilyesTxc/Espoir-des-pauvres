"""Django's session middleware, except for the background reads of the web application.

The session lives one hour from the last request (SESSION_SAVE_EVERY_REQUEST). A page left open
reads again every 30 seconds: such a read must not count as the member being there, or the
session would never end.
"""

from django.contrib.sessions.middleware import SessionMiddleware

BACKGROUND_HEADER = "X-Background"


class BackgroundAwareSessionMiddleware(SessionMiddleware):
    def process_response(self, request, response):
        background = request.method == "GET" and request.headers.get(BACKGROUND_HEADER) == "1"
        if background and hasattr(request, "session") and not request.session.modified:
            return response  # not saved: the expiry stays where the last real request put it
        return super().process_response(request, response)
