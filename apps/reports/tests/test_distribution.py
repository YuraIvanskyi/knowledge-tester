"""The score distribution in the summary row follows the test's own grading scale."""

from decimal import Decimal as D
from types import SimpleNamespace

from apps.delivery.models import Attempt
from apps.reports import data


def done(score, max_score, grade=""):
    return SimpleNamespace(
        status=Attempt.Status.SUBMITTED,
        score=D(score),
        max_score=D(max_score),
        percent=(D(score) * 100 / D(max_score)).quantize(D("0.1")),
        grade=grade,
        pending_reviews=0,
    )


def bands(summary):
    return [(b["label"], b["count"]) for b in summary.distribution]


def test_twelve_point_scale_has_a_bar_per_mark():
    attempts = [done(9, 12, "10"), done(10, 12, "10"), done(3, 12, "4")]
    summary = data.summarize(attempts, {"enabled": True, "scale": "ua_12"})
    assert [label for label, _ in bands(summary)] == [str(m) for m in range(1, 13)]
    assert dict(bands(summary)) == {**{str(m): 0 for m in range(1, 13)}, "10": 2, "4": 1}
    assert summary.distribution_by_grade is True
    bars = {b["label"]: b["level"] for b in summary.distribution_bars}
    assert bars["10"] == 20 and bars["4"] == 10 and bars["1"] == 0


def test_five_point_and_custom_scales_follow_their_thresholds_lowest_first():
    summary = data.summarize([done(9, 10, "5"), done(5, 10, "2")], {"scale": "five_point"})
    assert bands(summary) == [("2", 1), ("3", 0), ("4", 0), ("5", 1)]
    custom = {
        "scale": "custom",
        "thresholds": [{"min_percent": 80, "label": "A"}, {"min_percent": 0, "label": "F"}],
    }
    assert bands(data.summarize([done(9, 10, "A")], custom)) == [("F", 0), ("A", 1)]


def test_pass_fail():
    summary = data.summarize([done(9, 10, "Pass"), done(1, 10, "Fail")], {"scale": "pass_fail"})
    assert bands(summary) == [("Fail", 1), ("Pass", 1)]


def test_points_scale_counts_whole_points():
    summary = data.summarize([done("4.5", 6), done(6, 6), done(0, 6)], {"scale": "points"})
    assert bands(summary) == [("0", 1), ("1", 0), ("2", 0), ("3", 0), ("4", 1), ("5", 0), ("6", 1)]


def test_many_points_are_grouped_in_ranges():
    summary = data.summarize([done(37, 40), done(3, 40)], {"scale": "points"})
    assert len(summary.distribution) == 10
    assert (
        summary.distribution[0]["title"] == "0–3" and summary.distribution[-1]["title"] == "36–40"
    )
    assert summary.distribution[0]["count"] == 1 and summary.distribution[-1]["count"] == 1


def test_percent_is_the_default():
    summary = data.summarize([done(10, 10)], None)
    assert summary.distribution_by_grade is False
    assert summary.distribution[-1] == {"key": 9, "label": "90", "title": "90–100 %", "count": 1}


def test_a_single_attempt_in_a_crowd_still_gets_a_visible_bar():
    attempts = [done(10, 10)] * 50 + [done(1, 10)]
    low = data.summarize(attempts, None).distribution_bars[1]
    assert low["count"] == 1 and low["level"] == 1
