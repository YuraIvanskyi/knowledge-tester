"""Two requests for the same attempt arriving together (a busy LAN, a double tap, a slow phone)."""

import uuid

import pytest
from django.test import Client

from apps.delivery import services, taker_views
from apps.delivery.models import Attempt

pytestmark = pytest.mark.django_db


def press_start(client, sitting, token, name="Ann Lee"):
    return client.post(f"/s/{sitting.code}/", {"attempt_token": token, "tf_name": name})


@pytest.mark.parametrize("max_attempts", [1, 3])
def test_a_second_tap_on_start_before_the_cookie_arrived_joins_the_same_attempt(
    make_sitting, max_attempts
):
    sitting = make_sitting(max_attempts=max_attempts)
    token = str(uuid.uuid4())
    # two browsers without cookies = one page whose first response never arrived
    for _tap in range(2):
        response = press_start(Client(), sitting, token)
        assert response["Location"] == f"/s/{sitting.code}/take/"
        assert response.cookies[f"kt_attempt_{sitting.code}"].value == token
    assert Attempt.objects.filter(sitting=sitting).count() == 1


def test_the_tap_that_loses_the_race_joins_instead_of_already_taken(sitting, monkeypatch):
    token = uuid.uuid4()
    real = taker_views._start_errors

    def other_tap_wins(*args):
        services.start_attempt(sitting, {"name": "Ann Lee"}, token=token)
        return real(*args)

    monkeypatch.setattr(taker_views, "_start_errors", other_tap_wins)
    response = press_start(Client(), sitting, str(token))
    assert response["Location"] == f"/s/{sitting.code}/take/"
    assert sitting.attempts.count() == 1


@pytest.mark.parametrize("over", ["finalize", "void_attempt"])
def test_an_old_copy_of_the_start_page_does_not_join_an_attempt_that_is_over(sitting, over):
    token = str(uuid.uuid4())
    press_start(Client(), sitting, token)
    getattr(services, over)(sitting.attempts.get())
    response = press_start(Client(), sitting, token, name="Bob Ray")
    assert response["Location"] == f"/s/{sitting.code}/take/"
    newest = sitting.attempts.get(status=Attempt.Status.IN_PROGRESS)
    assert newest.taker["name"] == "Bob Ray" and str(newest.token) != token


def test_start_attempt_is_idempotent_for_a_token(make_sitting):
    sitting = make_sitting()
    token = uuid.uuid4()
    one = services.start_attempt(sitting, {"name": "Ann"}, token=token)
    two = services.start_attempt(sitting, {"name": "Ann"}, token=token)
    assert one.pk == two.pk and Attempt.objects.count() == 1


def test_a_token_of_another_session_is_not_reused(make_sitting):
    first, second = make_sitting(), make_sitting()
    token = uuid.uuid4()
    one = services.start_attempt(first, {"name": "Ann"}, token=token)
    two = services.start_attempt(second, {"name": "Ann"}, token=token)
    assert one.pk != two.pk and two.token != token and two.sitting_id == second.pk


def test_the_loser_of_a_finalize_race_sees_a_graded_attempt(make_sitting):
    sitting = make_sitting()
    attempt = services.start_attempt(sitting, {"name": "Ann"})
    services.save_answers(attempt, sitting.revision.test, {"q1": ["a"]})
    stale = Attempt.objects.get(pk=attempt.pk)  # what the second request loaded before the flip
    assert services.finalize(attempt) is True
    assert services.finalize(stale) is False
    assert stale.status == Attempt.Status.SUBMITTED
    assert stale.score is not None  # refreshed from a committed, graded row
