"""Offline guard (plan §5.2, §20.1): no external hosts, and nothing the CSP would block.

To cover more pages, add them to `page_responses`.
"""

import re
from pathlib import Path

import pytest
from django.urls import reverse

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
TEXT_SUFFIXES = {".css", ".js", ".mjs", ".svg", ".html", ".json", ".map", ".txt"}

URL_RE = re.compile(r"""(?:https?:)?//[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+[^\s"'<>)]*""")
# XML namespaces are identifiers, not network requests.
ALLOWED_PREFIXES = ("http://www.w3.org/",)
ALLOWED_HOSTS = ("localhost", "127.0.0.1")
TAG_RE = re.compile(r"<[^>]+>", re.S)


def external_urls(text: str) -> list[str]:
    bad = []
    for match in URL_RE.findall(text):
        if match.startswith(ALLOWED_PREFIXES):
            continue
        host = re.sub(r"^(?:https?:)?//", "", match).split("/")[0].split(":")[0]
        if host in ALLOWED_HOSTS:
            continue
        bad.append(match)
    return bad


def csp_violations(html: str) -> list[str]:
    problems = []
    if re.search(r"<style\b", html, re.I):
        problems.append("inline <style>")
    for tag in TAG_RE.findall(html):
        if re.search(r"\sstyle\s*=", tag, re.I):
            problems.append(f"style attribute in {tag[:60]}")
        if re.search(r"\son[a-z]+\s*=", tag, re.I):
            problems.append(f"inline event handler in {tag[:60]}")
    for tag in re.findall(r"<script\b[^>]*>", html, re.I):
        if not re.search(r"\ssrc\s*=", tag, re.I):
            problems.append("inline <script>")
    return problems


def page_responses(client, client_for, teacher):
    anon = [client.get(reverse("core:landing")), client.get(reverse("accounts:login"))]
    teacher_client = client_for(teacher)
    logged_in = teacher_client.get(reverse("core:dashboard"))
    return [*anon, logged_in, *editor_responses(teacher_client, teacher)]


def editor_responses(teacher_client, teacher):
    from apps.assessments import editing, services

    project = services.ensure_default_project(teacher)
    document = editing.blank_document("Offline check", "en")
    editing.add_question(
        document,
        {"id": "q1", "type": "open", "text": "Explain", "points": 1, "required": False},
    )
    test = services.create_assessment(project, document)
    pages = [
        reverse("assessments:create"),
        reverse("assessments:settings", args=[test.pk]),
        reverse("assessments:question_edit", args=[test.pk, "q1"]),
        reverse("assessments:question_delete", args=[test.pk, "q1"]),
        *(
            reverse("assessments:question_new", args=[test.pk, qtype])
            for qtype in editing.QUESTION_TYPES
        ),
        reverse("assessments:detail", args=[test.pk]),
        reverse("assessments:preview", args=[test.pk]),
    ]
    return [teacher_client.get(url) for url in pages]


def test_pages_have_no_external_urls_or_inline_code(client, client_for, teacher):
    for response in page_responses(client, client_for, teacher):
        assert response.status_code == 200
        html = response.content.decode()
        assert external_urls(html) == [], response.request["PATH_INFO"]
        assert csp_violations(html) == [], response.request["PATH_INFO"]


def test_csp_header_present(client):
    response = client.get(reverse("core:landing"))
    assert "default-src 'self'" in response["Content-Security-Policy"]


def test_static_files_have_no_external_urls():
    files = [p for p in STATIC_DIR.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES]
    assert files, "expected static files to scan"
    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert external_urls(text) == [], str(path)


def test_css_has_no_remote_imports_or_fonts():
    for path in STATIC_DIR.rglob("*.css"):
        text = path.read_text(encoding="utf-8")
        assert "@import" not in text, str(path)
        assert "@font-face" not in text, str(path)


def test_base_css_stays_small():
    # Counted with LF line ends, so a Windows (CRLF) checkout measures the same as git does.
    data = (STATIC_DIR / "css" / "base.css").read_bytes().replace(b"\r\n", b"\n")
    assert len(data) < 15 * 1024


def test_every_page_loads_the_wide_screen_rules_which_never_touch_phones(client):
    html = client.get("/").content.decode()
    assert html.index("css/base.css") < html.index("css/wide.css")
    css = (STATIC_DIR / "css" / "wide.css").read_text(encoding="utf-8")
    assert len(css.encode()) < 3 * 1024
    assert css.count("@media") == css.count("@media (min-width: 75rem)") + 1  # and one for 115rem
    assert "@media (min-width: 115rem)" in css


@pytest.mark.parametrize(
    "snippet",
    [
        '<script src="https://cdn.example.com/x.js"></script>',
        '<link rel="stylesheet" href="//fonts.googleapis.com/css">',
    ],
)
def test_guard_detects_external_urls(snippet):
    assert external_urls(snippet)


@pytest.mark.parametrize(
    "snippet",
    ["<style>a{}</style>", '<p style="color:red">', "<script>1</script>", '<a onclick="x()">'],
)
def test_guard_detects_csp_violations(snippet):
    assert csp_violations(snippet)


def test_guard_allows_svg_namespace_and_external_scripts():
    assert external_urls('<svg xmlns="http://www.w3.org/2000/svg">') == []
    assert csp_violations('<script src="/static/js/a.js"></script>') == []
