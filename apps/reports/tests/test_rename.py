"""Correcting the name on a result (a student's typo): admins always, teachers when allowed."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.models import SystemSettings
from apps.reports import data

from .test_views import login, make_attempt, other_teacher, sitting, teacher  # noqa: F401

pytestmark = pytest.mark.django_db


def rename_url(attempt, query=""):
    return reverse("reports:attempt_rename", args=[attempt.pk]) + query


def allow_teachers(on=True):
    row = SystemSettings.load()
    row.teachers_can_rename = on
    row.save()


def test_teachers_cannot_rename_by_default(login, sitting):  # noqa: F811
    attempt = make_attempt(sitting, "Ivna", {"q1": ["a"]})
    page = login.get(reverse("reports:attempt", args=[attempt.pk])).content.decode()
    assert "Correct the name" not in page
    assert login.post(rename_url(attempt), {"name": "Ivan"}).status_code == 404
    attempt.refresh_from_db()
    assert attempt.taker["name"] == "Ivna" and attempt.typed_name == ""


def test_allowed_teacher_corrects_a_typo_and_the_typed_name_is_kept(login, sitting):  # noqa: F811
    allow_teachers()
    attempt = make_attempt(sitting, "Ivna Petrenko", {"q1": ["a"]})
    page = login.get(reverse("reports:attempt", args=[attempt.pk])).content.decode()
    assert "Correct the name" in page and rename_url(attempt) in page

    r = login.post(rename_url(attempt, "?sort=name"), {"name": "  Ivan   Petrenko "})
    assert r.status_code == 302
    assert r["Location"] == reverse("reports:attempt", args=[attempt.pk]) + "?sort=name"
    attempt.refresh_from_db()
    assert attempt.taker == {"name": "Ivan Petrenko", "class": "7-A"}
    assert attempt.typed_name == "Ivna Petrenko"

    page = login.get(r["Location"]).content.decode()
    assert "Name changed." in page and "<h1>Ivan Petrenko</h1>" in page
    assert "Name as the student typed it: Ivna Petrenko" in page
    results = login.get(reverse("reports:session", args=[sitting.pk])).content.decode()
    assert "Ivan Petrenko" in results and "Ivna" not in results

    # a second correction keeps the first typed name; going back to it clears the record
    login.post(rename_url(attempt), {"name": "Ivan Petrenko-Sydorenko"})
    attempt.refresh_from_db()
    assert attempt.typed_name == "Ivna Petrenko"
    login.post(rename_url(attempt), {"name": "Ivna Petrenko"})
    attempt.refresh_from_db()
    assert attempt.taker["name"] == "Ivna Petrenko" and attempt.typed_name == ""


def test_going_back_to_the_typed_name_clears_the_record(sitting):  # noqa: F811
    attempt = make_attempt(sitting, "Ivna", {"q1": ["a"]})
    assert data.rename_taker(attempt, "Ivan") is True
    assert attempt.typed_name == "Ivna"
    assert data.rename_taker(attempt, "Ivan") is False  # no change
    assert data.rename_taker(attempt, "Ivna") is True
    attempt.refresh_from_db()
    assert attempt.taker["name"] == "Ivna" and attempt.typed_name == ""


def test_empty_name_is_refused(login, sitting):  # noqa: F811
    allow_teachers()
    attempt = make_attempt(sitting, "Ivna", {"q1": ["a"]})
    r = login.post(rename_url(attempt), {"name": "   "}, follow=True)
    assert "The name cannot be empty." in r.content.decode()
    attempt.refresh_from_db()
    assert attempt.taker["name"] == "Ivna"


def test_a_test_without_a_name_field_renames_the_shown_field(sitting):  # noqa: F811
    attempt = make_attempt(sitting, "x", {"q1": ["a"]})
    attempt.taker = {"student_id": "", "nick": "Olna"}
    attempt.save()
    assert data.taker_name(attempt) == "Olna"
    data.rename_taker(attempt, "Olena")
    attempt.refresh_from_db()
    assert attempt.taker == {"student_id": "", "nick": "Olena"} and attempt.typed_name == "Olna"


def test_admins_always_can_and_other_teachers_never_reach_the_result(
    client,
    sitting,  # noqa: F811
    other_teacher,  # noqa: F811
):
    attempt = make_attempt(sitting, "Ivna", {"q1": ["a"]})
    admin = get_user_model().objects.create_user("boss", password="pw", role="admin")
    client.force_login(admin)
    assert client.post(rename_url(attempt), {"name": "Ivan"}).status_code == 302
    attempt.refresh_from_db()
    assert attempt.taker["name"] == "Ivan"

    allow_teachers()
    client.force_login(other_teacher)
    assert client.post(rename_url(attempt), {"name": "Hacked"}).status_code == 404
    attempt.refresh_from_db()
    assert attempt.taker["name"] == "Ivan"


def test_rename_is_post_only(login, sitting):  # noqa: F811
    allow_teachers()
    attempt = make_attempt(sitting, "Ivna", {"q1": ["a"]})
    assert login.get(rename_url(attempt)).status_code == 405


def test_admin_switches_it_on_in_settings(client):
    admin = get_user_model().objects.create_user("boss", password="pw", role="admin")
    client.force_login(admin)
    page = client.get(reverse("manage:settings")).content.decode()
    assert 'name="teachers_can_rename"' in page
    client.post(reverse("manage:settings"), {"teachers_can_rename": "on"})
    assert SystemSettings.load().teachers_can_rename is True
