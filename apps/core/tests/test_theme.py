"""Light, dark or system colour theme: a cookie set by the switcher next to the language one."""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from apps.core import theme

pytestmark = pytest.mark.django_db

CSS = Path(__file__).resolve().parents[3] / "static" / "css" / "base.css"


def html_theme(response) -> str:
    return re.search(r'<html lang="[^"]+" data-theme="([^"]+)"', response.content.decode()).group(1)


def switchers(html: str) -> list[str]:
    return re.findall(r'<form class="theme-switch[^"]*".*?</form>', html, re.S)


def test_no_cookie_follows_the_device(client):
    response = client.get("/")
    assert html_theme(response) == "system"
    assert '<meta name="color-scheme" content="light dark">' in response.content.decode()


@pytest.mark.parametrize("choice", ["light", "dark"])
def test_choosing_a_theme_sets_the_cookie_and_the_page_follows(client, choice):
    response = client.post(reverse("core:set_theme"), {"theme": choice, "next": "/"})
    assert response.status_code == 302 and response["Location"] == "/"
    assert client.cookies[theme.COOKIE].value == choice
    page = client.get("/")
    assert html_theme(page) == choice
    assert f'<meta name="color-scheme" content="{choice}">' in page.content.decode()


def test_system_removes_the_cookie(client):
    client.post(reverse("core:set_theme"), {"theme": "dark", "next": "/"})
    client.post(reverse("core:set_theme"), {"theme": "system", "next": "/"})
    assert html_theme(client.get("/")) == "system"


def test_unknown_cookie_value_is_system(client):
    client.cookies[theme.COOKIE] = "purple"
    assert html_theme(client.get("/")) == "system"


def test_set_theme_ignores_external_next_and_needs_post(client):
    response = client.post(
        reverse("core:set_theme"), {"theme": "dark", "next": "https://evil.example/"}
    )
    assert response.status_code == 302 and "evil.example" not in response["Location"]
    assert client.get(reverse("core:set_theme")).status_code == 405


def test_switcher_is_in_header_and_footer_and_marks_the_current_choice(client):
    header, footer = switchers(client.get("/").content.decode())
    assert "theme-switch-header" in header and "theme-switch-footer" in footer
    for form in (header, footer):
        assert "csrfmiddlewaretoken" in form and 'name="next" value="/"' in form
        assert re.search(r'value="system"[^>]*aria-current="true"', form)
        assert 'aria-label="Light theme"' in form and 'aria-label="Dark theme"' in form
    client.cookies[theme.COOKIE] = "dark"
    for form in switchers(client.get("/").content.decode()):
        assert re.search(r'value="dark"[^>]*aria-current="true"', form)
        assert not re.search(r'value="system"[^>]*aria-current', form)


def test_css_has_both_explicit_themes_and_the_device_default():
    css = CSS.read_text(encoding="utf-8")
    assert '@media (prefers-color-scheme: dark) {\n  :root:where(:not([data-theme="light"]))' in css
    assert ':root:where([data-theme="dark"])' in css
    assert ':root:where([data-theme="light"])' in css


def test_staff_pages_have_a_sticky_header_and_the_landing_page_does_not(client, django_user_model):
    assert "topbar-sticky" not in client.get("/").content.decode()  # signed out
    client.force_login(django_user_model.objects.create_user("t", password="pw"))
    assert 'class="topbar topbar-sticky"' in client.get(reverse("core:dashboard")).content.decode()
