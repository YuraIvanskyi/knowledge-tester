"""Light, dark or system colour theme, chosen with the switcher next to the language one.

The choice lives in a cookie, like the language, so the server draws the page in the right
colours from the first paint (no flash) and it works without JavaScript. No cookie means
"system": the browser's own light/dark preference decides.
"""

from django.http import HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

COOKIE = "kt_theme"
COOKIE_AGE = 60 * 60 * 24 * 365
SYSTEM = "system"
CHOICES = ("light", "dark", SYSTEM)


def current(request) -> str:
    value = request.COOKIES.get(COOKIE, "")
    return value if value in CHOICES else SYSTEM


def context(request):
    """Context processor: ``ui_theme`` is "light", "dark" or "system"."""
    return {"ui_theme": current(request)}


@require_POST
def set_theme(request):
    theme = request.POST.get("theme", "")
    target = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = "/"
    response = HttpResponseRedirect(target)
    if theme in ("light", "dark"):
        response.set_cookie(COOKIE, theme, max_age=COOKIE_AGE, samesite="Lax")
    else:
        response.delete_cookie(COOKIE, samesite="Lax")
    return response
