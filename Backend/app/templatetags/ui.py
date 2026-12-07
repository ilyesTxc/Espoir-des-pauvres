"""Template tags of the user interface (Step 18): presentation only, no business rule.

{% load ui %}
- {% status offer.status "offer" %}: the status badge (label and colour, app/labels.py TONES);
- {% current_section as section %}: the module of the page, to highlight it in the menu;
- {{ rows|chart }}: the bars of a statistics table.

Fields need no tag: Django (6.x) already gives a field with errors `aria-invalid` and an
`aria-describedby` with the ids "<id>_helptext" and "<id>_error", which includes/fields.html uses.
"""

from django import template
from django.utils.html import format_html

from app import labels

register = template.Library()

# Module of the menu -> beginnings of the names of its pages (config/urls.py).
SECTIONS = (
    ("offers", ("offer",)),
    ("stock", ("stock", "item_")),
    ("search", ("search",)),
    ("redistributions", ("redistribution", "shuttle_sheet")),
    ("statistics", ("statistics",)),
    ("notifications", ("notification",)),
    ("administration", ("administration", "account_", "annual_report", "reference_", "backup_")),
)


@register.simple_tag
def status(value, kind: str) -> str:
    """A badge with the display name of the status, coloured by its tone."""
    return format_html(
        '<span class="status status-{}">{}</span>',
        labels.tone(value, kind),
        labels.label(value, kind),
    )


def section_of(url_name: str | None) -> str:
    """The menu module of a page name ("offer_detail" -> "offers"); "" for none."""
    if url_name == "home":
        return "home"
    for section, beginnings in SECTIONS:
        if url_name and url_name.startswith(beginnings):
            return section
    return ""


@register.simple_tag(takes_context=True)
def current_section(context) -> str:
    """The menu module of the page being shown."""
    request = context.get("request")
    match = getattr(request, "resolver_match", None)
    return section_of(match.url_name if match else None)


@register.filter
def chart(rows) -> list[tuple]:
    """The bars of a statistics table: (label, value, highest) for each row whose second column
    is a whole number, the "Total" row left out. Drawn with <meter> (pure HTML and CSS)."""
    bars = [
        (row[0], row[1])
        for row in rows
        if len(row) > 1 and type(row[1]) is int and row[0] != "Total"
    ]
    highest = max((value for _, value in bars), default=0) or 1
    return [(name, value, highest) for name, value in bars]
