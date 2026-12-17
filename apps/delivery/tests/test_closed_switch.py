"""Session list: closed sessions are hidden by default; a switch (?closed=1) shows them."""

import re

import pytest
from django.conf import settings
from django.urls import reverse

from apps.delivery import services
from apps.delivery.models import Sitting

pytestmark = pytest.mark.django_db

LIST = reverse("delivery:list")


@pytest.fixture
def teacher_client(client, teacher):
    client.force_login(teacher)
    return client


@pytest.fixture
def two(teacher, revision):
    """One open and one closed session of the same teacher."""
    open_ = services.create_sitting(revision=revision, user=teacher, title="Running quiz")
    closed = services.create_sitting(revision=revision, user=teacher, title="Old quiz")
    services.close_sitting(closed)
    return open_, closed


def _switch(html):
    match = re.search(
        r'<form method="get" action="[^"]+" class="closed-switch">(.*?)</form>', html, re.S
    )
    return match.group(1) if match else None


def test_closed_sessions_are_hidden_by_default(teacher_client, two):
    open_, closed = two
    html = teacher_client.get(LIST).content.decode()
    assert open_.code in html and "Running quiz" in html
    assert closed.code not in html and "Old quiz" not in html
    switch = _switch(html)
    assert 'role="switch"' in switch and 'aria-checked="false"' in switch
    assert 'name="closed" value="1"' in switch
    assert "Show closed sessions" in switch and "(1)" in switch


def test_the_switch_shows_them(teacher_client, two):
    open_, closed = two
    html = teacher_client.get(LIST, {"closed": "1"}).content.decode()
    assert open_.code in html and closed.code in html
    switch = _switch(html)
    assert 'aria-checked="true"' in switch and 'name="closed" value="0"' in switch
    # pressing it again hides them
    assert closed.code not in teacher_client.get(LIST, {"closed": "0"}).content.decode()


def test_no_switch_without_closed_sessions(teacher_client, sitting):
    html = teacher_client.get(LIST).content.decode()
    assert sitting.code in html and _switch(html) is None
    # but it stays on screen while switched on, so it can be switched off again
    assert _switch(teacher_client.get(LIST, {"closed": "1"}).content.decode()) is not None


def test_only_closed_sessions_gives_its_own_empty_state(teacher_client, sitting):
    services.close_sitting(sitting)
    html = teacher_client.get(LIST).content.decode()
    assert "No open sessions" in html and "No sessions yet" not in html
    assert sitting.code not in html and _switch(html) is not None
    assert sitting.code in teacher_client.get(LIST, {"closed": "1"}).content.decode()


def test_closed_count_is_per_teacher(client, two, other_teacher, revision, admin_user):
    other = services.create_sitting(revision=revision, user=other_teacher, title="Theirs")
    services.close_sitting(other)
    client.force_login(other_teacher)
    html = client.get(LIST).content.decode()
    assert (
        "(1)" in _switch(html)
        and two[1].code not in client.get(LIST, {"closed": "1"}).content.decode()
    )
    client.force_login(admin_user)  # the admin sees everybody's sessions
    html = client.get(LIST, {"closed": "1"}).content.decode()
    assert "(2)" in _switch(html) and two[1].code in html and other.code in html


def test_deleting_a_closed_session_returns_to_the_closed_list(teacher_client, two):
    open_, closed = two
    response = teacher_client.post(reverse("delivery:delete", args=[closed.pk]))
    assert response["Location"] == LIST + "?closed=1"
    response = teacher_client.post(reverse("delivery:delete", args=[open_.pk]))
    assert response["Location"] == LIST
    assert not Sitting.objects.exists()


def test_share_page_of_a_closed_session_links_to_the_closed_list(teacher_client, two):
    open_, closed = two
    html = teacher_client.get(reverse("delivery:share", args=[closed.pk])).content.decode()
    assert f'href="{LIST}?closed=1"' in html
    html = teacher_client.get(reverse("delivery:share", args=[open_.pk])).content.decode()
    assert f'href="{LIST}"' in html and f"{LIST}?closed=1" not in html


def test_ukrainian_label(teacher_client, two):
    teacher_client.cookies[settings.LANGUAGE_COOKIE_NAME] = "uk"
    assert "Показувати закриті сесії" in teacher_client.get(LIST).content.decode()
