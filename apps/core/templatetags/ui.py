"""Small UI helpers for templates: inline SVG icons and icon links with a tooltip.

The icons are drawn inline (no icon font, no file to fetch), 24x24 stroke paths in the style of
Feather (MIT). They take the colour of the text around them.
"""

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

_PATHS = {
    # session page with the QR code
    "qr": (
        '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" '
        'rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3z'
        'M21 14v.01M14 21h.01M17.5 21H21v-3.5"/>'
    ),
    "results": (
        '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/>'
        '<line x1="6" y1="20" x2="6" y2="14"/>'
    ),
    "link-students": (
        '<path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/>'
        '<polyline points="17 11 19 13 23 9"/>'
    ),
    "delete": (
        '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6'
        'm3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/>'
        '<line x1="14" y1="11" x2="14" y2="17"/>'
    ),
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    "edit": '<path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z"/>',
    "eye": (
        '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>'
    ),
    "download": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/>'
        '<line x1="12" y1="15" x2="12" y2="3"/>'
    ),
    "sun": (
        '<circle cx="12" cy="12" r="4.5"/><path d="M12 1.5v2M12 20.5v2M4.6 4.6l1.4 1.4M18 18l1.4 '
        '1.4M1.5 12h2M20.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>'
    ),
    "moon": '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    "monitor": (
        '<rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/>'
        '<line x1="12" y1="17" x2="12" y2="21"/>'
    ),
}

_SVG = (
    '<svg class="icon" viewBox="0 0 24 24" width="20" height="20" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
    'aria-hidden="true" focusable="false">{}</svg>'
)


@register.simple_tag
def icon(name):
    """An inline icon, hidden from screen readers (the text next to it names the action)."""
    return mark_safe(_SVG.format(_PATHS[name]))  # fixed markup from _PATHS, no user input


@register.simple_tag
def icon_link(href, name, label, danger=False):
    """A square icon link. Its text is read by screen readers, shown as a tooltip on hover and
    focus, and shown next to the icon on phones (where there is no hover)."""
    return format_html(
        '<a class="icon-link{}" href="{}" data-tip="{}">{}<span class="icon-label">{}</span></a>',
        " icon-link-danger" if danger else "",
        href,
        label,
        icon(name),
        label,
    )
