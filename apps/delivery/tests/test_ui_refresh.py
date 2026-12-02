"""Session page layout, icon actions in the session and test lists, clickable result rows."""

import re

import pytest
from django.test import Client
from django.urls import reverse

from .conftest import start

pytestmark = pytest.mark.django_db


@pytest.fixture
def teacher_client(client, teacher):
    client.force_login(teacher)
    return client


def test_counters_sit_in_the_join_grid_and_takers_come_after_the_controls(teacher_client, sitting):
    start(Client(), sitting, "Ann Lee")
    html = teacher_client.get(reverse("delivery:share", args=[sitting.pk])).content.decode()
    grid = html[html.index('class="presentation"') : html.index('id="c-submitted"')]
    assert 'class="qr"' in grid and 'class="big-code"' in grid and 'class="live"' in grid
    assert html.index('class="big-url') < html.index('id="c-joined"')
    actions = html.index('class="row share-actions"')
    assert html.index('class="row extend-time"') < actions < html.index('id="takers-table"')
    assert actions < html.index("Ann Lee")


def test_closed_session_still_shows_the_counters(teacher_client, sitting):
    teacher_client.post(reverse("delivery:close", args=[sitting.pk]), {"confirm": "1"})
    html = teacher_client.get(reverse("delivery:share", args=[sitting.pk])).content.decode()
    assert 'class="presentation"' not in html
    assert 'class="live"' in html and 'id="c-joined"' in html


def test_present_mode_has_no_sticky_header(teacher_client, sitting):
    url = reverse("delivery:share", args=[sitting.pk])
    assert "topbar-sticky" in teacher_client.get(url).content.decode()
    assert "topbar-sticky" not in teacher_client.get(url, {"present": "1"}).content.decode()


def test_taker_pages_have_no_sticky_header(teacher_client, sitting):
    # even for a signed-in teacher trying their own session
    assert "topbar-sticky" not in teacher_client.get(f"/s/{sitting.code}/").content.decode()


def test_session_list_actions_are_icons_with_tooltips(teacher_client, sitting):
    html = teacher_client.get(reverse("delivery:list")).content.decode()
    cell = re.search(r'<td class="cell-actions">(.*?)</td>', html, re.S).group(1)
    links = re.findall(r'<a class="icon-link[^"]*" href="([^"]+)" data-tip="([^"]+)">', cell)
    assert links == [
        (reverse("delivery:share", args=[sitting.pk]), "Share"),
        (reverse("reports:session", args=[sitting.pk]), "Results"),
        (reverse("delivery:link", args=[sitting.pk]), "Link to students"),
        (reverse("delivery:delete", args=[sitting.pk]), "Delete"),
    ]
    assert cell.count("<svg") == 4 and cell.count('aria-hidden="true"') == 4
    assert cell.count('class="icon-label"') == 4  # the name for screen readers and phones
    assert "icon-link icon-link-danger" in cell


def test_test_list_actions_are_icons_with_tooltips(teacher_client, sitting):
    test = sitting.revision.assessment
    html = teacher_client.get(reverse("assessments:list")).content.decode()
    cell = re.search(r'<td class="cell-actions">(.*?)</td>', html, re.S).group(1)
    hrefs = re.findall(r'<a class="icon-link[^"]*" href="([^"]+)" data-tip="[^"]+">', cell)
    assert reverse("delivery:create", args=[sitting.revision.pk]) not in hrefs  # a draft
    test.status = test.Status.PUBLISHED
    test.save()
    html = teacher_client.get(reverse("assessments:list")).content.decode()
    cell = re.search(r'<td class="cell-actions">(.*?)</td>', html, re.S).group(1)
    hrefs = re.findall(r'<a class="icon-link[^"]*" href="([^"]+)" data-tip="[^"]+">', cell)
    assert hrefs == [
        reverse("delivery:create", args=[sitting.revision.pk]),
        reverse("assessments:detail", args=[test.pk]),
        reverse("assessments:preview", args=[test.pk]),
        reverse("assessments:export", args=[test.pk]),
        reverse("assessments:delete", args=[test.pk]),
    ]


def test_result_rows_open_the_attempt(teacher_client, sitting):
    start(Client(), sitting, "Ann Lee")
    attempt = sitting.attempts.get()
    html = teacher_client.get(reverse("reports:session", args=[sitting.pk])).content.decode()
    assert "results-table attempts-table" in html
    assert f'class="row-link" href="{reverse("reports:attempt", args=[attempt.pk])}' in html
    table = html[html.index("attempts-table") : html.index("</table>")]
    assert "cell-actions" not in table  # no separate "Open" link: the row is the link


def test_list_pages_load_the_icon_styles(teacher_client, sitting):
    for name in ("delivery:list", "assessments:list"):
        assert "css/actions.css" in teacher_client.get(reverse(name)).content.decode()
