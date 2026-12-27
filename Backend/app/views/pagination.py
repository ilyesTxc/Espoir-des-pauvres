"""Long lists are shown page by page (includes/pagination.html)."""

from django.core.paginator import Page, Paginator

PAGE_SIZE = 50


def page_of(request, rows) -> Page:
    """The page of `rows` asked for by ?page=; the first or last one for a wrong number."""
    return Paginator(rows, PAGE_SIZE).get_page(request.GET.get("page"))
