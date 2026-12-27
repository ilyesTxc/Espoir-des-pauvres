"""The shell of the web application (Frontend/, built with `npm run build`).

It is public and holds no data: the application asks /api/ who is logged in.
"""

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

NOT_BUILT = "The web application is not built yet: run `npm install && npm run build` in Frontend/."


@never_cache
@require_GET
def index(request, **kwargs):
    page = settings.FRONTEND_DIST / "index.html"
    if not page.is_file():
        return HttpResponse(NOT_BUILT, status=503, content_type="text/plain; charset=utf-8")
    return HttpResponse(page.read_bytes(), content_type="text/html; charset=utf-8")
