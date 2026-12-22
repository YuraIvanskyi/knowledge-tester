"""The session URL (the QR target) opens the start page: who you are, what to expect and a Start
button. The attempt, its clock and everything recorded about it begin with Start, never with an
answer; the questions are not shown before that."""

import json
import re
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from apps.delivery import services
from apps.delivery.models import Attempt

from .conftest import start

pytestmark = pytest.mark.django_db

QUESTION = "Which fraction equals 0.5?"


@pytest.fixture
def untimed(make_sitting):
    return make_sitting(time_limit_minutes=None)


def landing(client, sitting):
    response = client.get(f"/s/{sitting.code}/")
    return response, response.content.decode()


def test_the_link_opens_the_start_page_without_questions(client, sitting):
    response, html = landing(client, sitting)
    assert response.status_code == 200
    assert 'name="tf_name"' in html and ">Start<" in html
    assert "5 questions" in html and "Time limit: 10 min" in html
    assert "the clock starts then" in html
    assert QUESTION not in html and 'name="q_q1"' not in html
    assert not Attempt.objects.exists()  # opening the link creates nothing


def test_an_untimed_test_does_not_talk_about_a_clock(client, untimed):
    _response, html = landing(client, untimed)
    assert "The questions open when you press Start." in html
    assert "No time limit" in html and "clock" not in html


def test_start_creates_the_attempt_and_its_clock_before_any_answer(client, sitting):
    response, html = landing(client, sitting)
    token = re.search(r'name="attempt_token" value="([0-9a-f-]{36})"', html).group(1)
    before = timezone.now()
    r = start(client, sitting, attempt_token=token)
    assert r["Location"] == f"/s/{sitting.code}/take/"
    assert r.cookies[f"kt_attempt_{sitting.code}"].value == token
    attempt = sitting.attempts.get()
    assert str(attempt.token) == token and attempt.answers.count() == 0
    assert before <= attempt.started_at <= timezone.now()
    assert attempt.deadline_at == attempt.started_at + timedelta(minutes=10)

    html = client.get(r["Location"]).content.decode()
    assert QUESTION in html and "Ann Lee" in html
    assert 'name="tf_name"' not in html  # the name was asked on the start page
    left = int(re.search(r'data-seconds-left="(\d+)"', html).group(1))
    assert 590 <= left <= 600  # the countdown runs from the first moment
    # leaving the page counts from the first moment too, with nothing answered yet
    r = client.post(
        f"/s/{sitting.code}/away/",
        json.dumps({"count": 1, "seconds": 4}),
        content_type="application/json",
    )
    assert r.json() == {"recorded": True}


def test_a_missing_name_comes_back_with_the_details_kept(client, sitting):
    token = str(landing(client, sitting)[0].context["token"])
    r = start(client, sitting, name=" ", tf_class="7-B", attempt_token=token)
    html = r.content.decode()
    assert r.status_code == 200 and "Please fill in: Full name" in html
    assert 'value="7-B"' in html and token in html and ">Start<" in html
    assert not Attempt.objects.exists()


def test_reopening_the_link_or_pressing_start_again_resumes_the_attempt(client, sitting):
    start(client, sitting)
    started_at = sitting.attempts.get().started_at
    assert client.get(f"/s/{sitting.code}/")["Location"] == f"/s/{sitting.code}/take/"
    assert start(client, sitting)["Location"] == f"/s/{sitting.code}/take/"
    assert sitting.attempts.get().started_at == started_at


def test_a_garbage_token_still_starts(client, sitting):
    assert start(client, sitting, attempt_token="nope").status_code == 302
    assert sitting.attempts.count() == 1


def test_only_start_creates_an_attempt(sitting):
    """Neither an autosave nor a submit without an attempt starts one."""
    client = Client()
    token = str(landing(client, sitting)[0].context["token"])
    details = {"unstarted": True, "attempt_token": token, "tf_name": "Ann Lee"}
    r = client.post(
        f"/s/{sitting.code}/save/",
        json.dumps({"answers": {"q1": ["a"]}, **details}),
        content_type="application/json",
    )
    assert r.status_code == 403
    r = client.post(f"/s/{sitting.code}/submit/", {**details, "form_sent": "1", "q_q1": "a"})
    assert r["Location"] == f"/s/{sitting.code}/"
    assert not Attempt.objects.exists()


def test_a_closed_session_has_no_start_button_and_refuses_start(client, sitting):
    services.close_sitting(sitting)
    _response, html = landing(client, sitting)
    assert "This session is closed" in html and ">Start<" not in html
    assert start(client, sitting).status_code == 200
    assert not Attempt.objects.exists()


def test_the_access_code_is_asked_on_the_start_page(client, untimed):
    untimed.access_code = "open-sesame"
    untimed.save()
    _response, html = landing(client, untimed)
    assert 'name="access_code"' in html and QUESTION not in html
    wrong = start(client, untimed, access_code="nope").content.decode()
    assert "access code is not correct" in wrong and QUESTION not in wrong
    assert not Attempt.objects.exists()
    right = start(client, untimed, access_code="OPEN-sesame")
    assert right["Location"] == f"/s/{untimed.code}/take/"
    assert QUESTION in client.get(right["Location"]).content.decode()


def test_repeated_submit_is_idempotent(client, untimed):
    start(client, untimed)
    data = {"form_sent": "1", "confirm_unanswered": "1", "q_q1": "a"}
    for _press in range(2):
        r = client.post(f"/s/{untimed.code}/submit/", data)
        assert r["Location"] == f"/s/{untimed.code}/done/"
    assert untimed.attempts.get().status == Attempt.Status.SUBMITTED
