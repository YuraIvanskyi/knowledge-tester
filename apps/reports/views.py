import csv
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import content_disposition_header
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from django.views.decorators.http import require_http_methods

from apps.core.text import csv_safe
from apps.delivery import services
from apps.delivery.models import Answer, Attempt, Sitting
from apps.exchange import variants as test_variants
from apps.grading.scales import fmt_number
from apps.grading.service import grade_attempt

from . import data, pdf

HALF = Decimal("0.5")


def _sitting_or_404(user, pk: int) -> Sitting:
    sitting = get_object_or_404(Sitting.objects.select_related("revision__assessment"), pk=pk)
    if not data.can_view_sitting(user, sitting):
        raise Http404
    return sitting


@login_required
def session_results(request, sitting_pk: int):
    sitting = _sitting_or_404(request.user, sitting_pk)
    test = sitting.revision.test
    attempts = list(sitting.attempts.all())

    status = request.GET.get("status", "all")
    if status not in data.STATUS_FILTERS:
        status = "all"
    sort = request.GET.get("sort", "time")
    if sort not in data.SORTS:
        sort = "time"

    sort_key, descending = sort.lstrip("-"), sort.startswith("-")
    columns = {}
    for key in ("name", "score", "time"):
        active = sort_key == key
        columns[key] = {
            "next": f"-{key}" if sort == key else key,
            "aria": ("descending" if descending else "ascending") if active else "",
            "arrow": ("↓" if descending else "↑") if active else "",
        }

    pending_attempt = next(
        (
            a
            for a in sorted(attempts, key=lambda a: (a.started_at, a.pk))
            if a.pending_reviews and a.status in data.FINISHED
        ),
        None,
    )
    shown = data.filter_and_sort(attempts, status, sort)
    return render(
        request,
        "reports/session.html",
        {
            "sitting": sitting,
            "test": test,
            "grading_enabled": (test.get("grading") or {}).get("enabled", True),
            "summary": data.summarize(attempts, test.get("grading")),
            "rows": [
                {
                    "attempt": a,
                    "name": data.taker_name(a),
                    "away_short": _away_short(a),
                    "away_text": services.away_text(a.away_count, a.away_seconds),
                }
                for a in shown
            ],
            "any_away": any(a.away_count for a in shown),
            "sheet_qs": data.results_query(status, sort),
            "any_provisional": any(a.pending_reviews and a.score is not None for a in shown),
            "item_groups": data.item_analysis_by_variant(test, attempts),
            "has_variants": test_variants.has_variants(test),
            "status": status,
            "sort": sort,
            "columns": columns,
            "status_filters": [
                ("all", _("All")),
                ("finished", _("Finished")),
                ("in_progress", _("In progress")),
                ("needs_review", _("Needs review")),
                ("voided", _("Voided")),
            ],
            "first_pending": pending_attempt,
        },
    )


def _away_short(attempt: Attempt) -> str:
    """ "3 · 1:20": times the taker left the test page and the time away, for badges."""
    if not attempt.away_count:
        return ""
    return f"{attempt.away_count} · {services.away_clock(attempt.away_seconds)}"


def _away_fact(attempt: Attempt) -> str:
    """The attempt sheet's line about leaving the test page."""
    if not attempt.away_count:
        return _("never")
    return ngettext(
        "%(count)d time (%(time)s)", "%(count)d times (%(time)s)", attempt.away_count
    ) % {"count": attempt.away_count, "time": services.away_duration(attempt.away_seconds)}


def _parse_points(raw: str, max_points: Decimal) -> Decimal | None:
    try:
        points = Decimal((raw or "").strip().replace(",", "."))
    except InvalidOperation:
        return None
    if not points.is_finite() or points < 0 or points > max_points or points % HALF != 0:
        return None
    return points.quantize(Decimal("0.01"))


BONUS_NOTE_MAX = 500


def _bonus_editable(attempt: Attempt, test: dict) -> bool:
    """Extra points can be given to a finished, graded work (not a cancelled one)."""
    return (
        attempt.status in data.FINISHED
        and (test.get("grading") or {}).get("enabled", True)
        and bool(attempt.max_score)
    )


def _parse_bonus(raw: str, limit: Decimal) -> Decimal | None:
    """Extra points: empty is 0; a whole or half number from -limit to +limit."""
    raw = (raw or "").strip().replace(",", ".").replace("−", "-")  # a typed minus sign
    if not raw:
        return Decimal("0.00")
    try:
        points = Decimal(raw)
    except InvalidOperation:
        return None
    if not points.is_finite() or abs(points) > limit or points % HALF != 0:
        return None
    return points.quantize(Decimal("0.01"))


def _save_bonus(request, attempt: Attempt) -> tuple[bool, tuple[str, str, str] | None]:
    """Store the extra points and their reason from the posted sheet, then regrade.

    Returns (changed, error). The error is (message, typed points, typed note): the sheet shows
    it and keeps what the teacher typed. A reason is required for any non-zero points."""
    if "bonus_points" not in request.POST:
        return False, None  # an older page without the fields
    raw = request.POST.get("bonus_points", "")
    note = " ".join(request.POST.get("bonus_note", "").split())[:BONUS_NOTE_MAX]
    limit = attempt.max_score or Decimal(0)
    points = _parse_bonus(raw, limit)
    if points is None:
        message = _("Enter extra points from %(min)s to %(max)s in steps of 0.5.") % {
            "min": f"-{fmt_number(limit)}",
            "max": fmt_number(limit),
        }
        return False, (message, raw, note)
    if points and not note:
        return False, (_("Write what the extra points are for."), raw, note)
    if not points:
        note = ""
    if points == attempt.bonus_points and note == attempt.bonus_note:
        return False, None
    with transaction.atomic():
        attempt.bonus_points, attempt.bonus_note = points, note
        attempt.save(update_fields=["bonus_points", "bonus_note"])
        grade_attempt(attempt)
    return True, None


def _attempt_or_404(user, pk: int) -> Attempt:
    attempt = get_object_or_404(
        Attempt.objects.select_related("sitting__revision__assessment"), pk=pk
    )
    if not data.can_view_sitting(user, attempt.sitting):
        raise Http404
    return attempt


def _save_review(request, attempt: Attempt, rows: list[data.SheetRow]) -> tuple[int, dict]:
    """Save every reviewable row of the posted sheet. Returns (saved count, errors by question id).

    An empty points field leaves the answer as it is. A bad row is reported and does not stop
    the others; what the teacher typed is kept for the next render."""
    with transaction.atomic():  # a failing regrade must not leave scores stored but not counted
        return _save_review_rows(request, attempt, rows)


def _save_review_rows(request, attempt: Attempt, rows) -> tuple[int, dict]:
    saved = 0
    errors: dict[str, tuple[str, str, str]] = {}
    for row in rows:
        if not row.can_review or row.answer is None:
            continue
        qid = str(row.question["id"])
        raw = request.POST.get(f"points_{qid}", "").strip()
        comment = request.POST.get(f"comment_{qid}", "").strip()[:2000]
        if not raw:
            if comment and comment != (row.answer.feedback or ""):
                errors[qid] = (_("Enter points to save the comment."), raw, comment)
            continue
        points = _parse_points(raw, row.max_points)
        if points is None:
            message = _("Enter points from 0 to %(max)s in steps of 0.5.") % {
                "max": f"{row.max_points:f}"
            }
            errors[qid] = (message, raw, comment)
            continue
        row.answer.manual_score = points
        row.answer.feedback = comment
        row.answer.save(update_fields=["manual_score", "feedback"])
        saved += 1
    if saved:
        grade_attempt(attempt)
    return saved, errors


@login_required
@require_http_methods(["GET", "POST"])
def attempt_sheet(request, pk: int):
    attempt = _attempt_or_404(request.user, pk)
    sitting = attempt.sitting
    test = attempt.test  # the attempt's variant
    errors: dict[str, tuple[str, str, str]] = {}
    bonus_error: tuple[str, str, str] | None = None
    bonus_editable = _bonus_editable(attempt, test)
    # The results table the teacher came from (filter and sort): back, previous and next follow it.
    status, sort = data.parse_results_query(request.GET)
    results_qs = data.results_query(status, sort)

    if request.method == "POST":
        rows = data.build_sheet(attempt, test, list(attempt.answers.all()))
        saved, errors = _save_review(request, attempt, rows)
        bonus_saved = False
        if bonus_editable:
            bonus_saved, bonus_error = _save_bonus(request, attempt)
        if bonus_error:
            reason = bonus_error[0]
            messages.error(
                request, _("The extra points were not saved. %(reason)s") % {"reason": reason}
            )
        if bonus_saved:
            messages.success(request, _("Extra points saved."))
        for row in rows:
            failed = errors.get(str(row.question["id"]))
            if failed:
                messages.error(
                    request,
                    _("Question %(n)s was not saved. %(reason)s")
                    % {"n": row.number, "reason": failed[0]},
                )
        if saved:
            messages.success(
                request,
                ngettext("%(n)s answer saved.", "%(n)s answers saved.", saved) % {"n": saved},
            )
        if not errors and not bonus_error:
            if request.POST.get("action") == "next":
                following = data.next_unreviewed_attempt(attempt)
                if following is not None:
                    return redirect(reverse("reports:attempt", args=[following.pk]) + results_qs)
                if attempt.pending_reviews:
                    messages.info(request, _("No other attempt waits for review."))
                else:
                    messages.success(request, _("Everything in this session is reviewed."))
                return redirect(reverse("reports:session", args=[sitting.pk]) + results_qs)
            if not saved and not bonus_saved:
                messages.info(request, _("Nothing to save: no points were entered."))
            return redirect(request.path + results_qs)

    rows = data.build_sheet(attempt, test, list(attempt.answers.all()))
    for row in rows:
        failed = errors.get(str(row.question["id"]))
        if failed:
            row.error, row.form_points, row.form_comment = failed
    siblings = list(
        sitting.attempts.only("pk", "taker", "status", "score", "started_at", "pending_reviews")
    )
    return render(
        request,
        "reports/attempt.html",
        {
            "attempt": attempt,
            "sitting": sitting,
            "test": test,
            "name": data.taker_name(attempt),
            "taker_rows": _taker_rows(test, attempt),
            "rows": rows,
            "has_review": any(r.can_review for r in rows),
            "grading_enabled": (test.get("grading") or {}).get("enabled", True),
            "provisional": attempt.pending_reviews > 0,
            "voided": attempt.status == Attempt.Status.VOIDED,
            "next_attempt": data.next_unreviewed_attempt(attempt),
            "pdf_url": reverse("reports:attempt_pdf", args=[attempt.pk]),
            "nav": data.neighbours(attempt, siblings, status, sort),
            "results_qs": results_qs,
            "away_fact": _away_fact(attempt),
            "away_text": services.away_text(attempt.away_count, attempt.away_seconds),
            "bonus_editable": bonus_editable,
            "bonus_form": {
                "points": bonus_error[1] if bonus_error else _bonus_value(attempt.bonus_points),
                "note": bonus_error[2] if bonus_error else attempt.bonus_note,
                "error": bonus_error[0] if bonus_error else "",
                "limit": attempt.max_score,
            },
            "bonus_capped": _bonus_capped(attempt, rows),
            "can_rename": data.can_rename(request.user),
        },
    )


def _bonus_value(points: Decimal) -> str:
    """The stored extra points as the number field's value: "" for none, "2", "-1.5"."""
    return "" if not points else fmt_number(points)


def _bonus_capped(attempt: Attempt, rows) -> bool:
    """True when the extra points would take the total past 0 or the maximum (it stays inside)."""
    if not attempt.bonus_points or attempt.max_score is None:
        return False
    total = sum((row.points or Decimal(0) for row in rows), Decimal(0)) + attempt.bonus_points
    return total < 0 or total > attempt.max_score


@login_required
@require_http_methods(["POST"])
def attempt_rename(request, pk: int):
    """Correct the name on a result (a typo by the student). See `data.can_rename`."""
    attempt = _attempt_or_404(request.user, pk)
    if not data.can_rename(request.user):
        raise Http404
    status, sort = data.parse_results_query(request.GET)
    back = reverse("reports:attempt", args=[attempt.pk]) + data.results_query(status, sort)
    try:
        changed = data.rename_taker(attempt, request.POST.get("name", ""))
    except ValueError:
        messages.error(request, _("The name cannot be empty."))
        return redirect(back)
    if changed:
        messages.success(request, _("Name changed."))
    return redirect(back)


@login_required
@require_http_methods(["GET", "POST"])
def attempt_void(request, pk: int):
    """Cancel an attempt: a confirmation page first, then the POST. Same access as the sheet."""
    attempt = _attempt_or_404(request.user, pk)
    sitting = attempt.sitting
    name = data.taker_name(attempt)
    if attempt.status == Attempt.Status.VOIDED:
        messages.info(request, _("This attempt is already cancelled."))
        return redirect("reports:attempt", pk=attempt.pk)
    if request.method == "POST":
        services.void_attempt(attempt)
        messages.success(
            request, _("Attempt of %(name)s cancelled. It no longer counts.") % {"name": name}
        )
        return redirect("reports:session", sitting_pk=sitting.pk)
    test = sitting.revision.test
    return render(
        request,
        "reports/attempt_void.html",
        {
            "attempt": attempt,
            "sitting": sitting,
            "test": test,
            "name": name,
            "grading_enabled": (test.get("grading") or {}).get("enabled", True),
            "session_open": sitting.status == Sitting.Status.OPEN,
        },
    )


def _taker_rows(test: dict, attempt: Attempt) -> list[tuple[str, str]]:
    taker = attempt.taker or {}
    rows, seen = [], set()
    if attempt.variant_label:
        rows.append((_("Variant"), attempt.variant_label))
    for field in test.get("taker_fields", []):
        key = field.get("key")
        seen.add(key)
        if key == "name":  # the name is the page heading
            continue
        rows.append((field.get("label") or key, str(taker.get(key, ""))))
    rows += [(k, str(v)) for k, v in taker.items() if k not in seen and k != "name"]
    return rows


def _csv_taker_fields(test: dict, attempts: list[Attempt]) -> list[dict]:
    """The taker columns of the CSV: the test's own fields, then a Name column if the test does
    not ask for one but people were identified by name (a class session stores the picked
    student's name), then any other key the attempts carry. Same rule as the PDF sheets."""
    fields = [dict(f) for f in test.get("taker_fields") or []]
    known = {f["key"] for f in fields}
    carried: list[str] = []
    for a in attempts:
        for key in a.taker or {}:
            if key not in known and key not in carried:
                carried.append(key)
    if "name" in carried:
        carried.remove("name")
        fields.insert(0, {"key": "name", "label": _("Name")})
    elif not fields:
        fields.append({"key": "name", "label": _("Name")})
    return fields + [{"key": key, "label": key} for key in carried]


@login_required
def session_csv(request, sitting_pk: int):
    sitting = _sitting_or_404(request.user, sitting_pk)
    test = sitting.revision.test
    attempts = list(sitting.attempts.all())
    fields = _csv_taker_fields(test, attempts)
    # One column per question. With variants the takers answered different questions, so a
    # column is "question N of the taker's variant" and a Variant column says which one.
    with_variants = test_variants.has_variants(test)
    if with_variants:
        per_variant = {
            v: test_variants.view(test, v).get("questions", [])
            for v in test_variants.variant_ids(test)
        }
        width = max((len(q) for q in per_variant.values()), default=0)
        question_headers = [f"{n}." for n in range(1, width + 1)]
    else:
        questions = test.get("questions", [])
        width = len(questions)
        question_headers = [f"{n}. {q['id']}" for n, q in enumerate(questions, start=1)]

    def question_ids(attempt) -> list[str]:
        own = per_variant.get(attempt.variant, []) if with_variants else questions
        ids = [str(q["id"]) for q in own]
        return ids + [""] * (width - len(ids))

    points: dict[tuple[int, str], Decimal | None] = {}
    for a in Answer.objects.filter(attempt__sitting=sitting):
        points[(a.attempt_id, a.question_key)] = a.points

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="results-{sitting.code}.csv"'
    response.write("﻿")  # BOM so Excel opens Cyrillic correctly
    writer = csv.writer(response)
    writer.writerow(
        [f.get("label") or f["key"] for f in fields]
        + ([_("Variant")] if with_variants else [])
        + [
            _("Status"),
            _("Started"),
            _("Submitted"),
            _("Score"),
            _("Max score"),
            _("Percent"),
            _("Grade"),
            _("Pending reviews"),
            _("Extra points"),
            _("What for"),
            _("Left the page (times)"),
            _("Away (seconds)"),
        ]
        + question_headers
    )
    for a in attempts:
        writer.writerow(
            [csv_safe((a.taker or {}).get(f["key"], "")) for f in fields]
            + ([csv_safe(a.variant_label)] if with_variants else [])
            + [
                a.status,
                a.started_at.isoformat(timespec="seconds"),
                a.submitted_at.isoformat(timespec="seconds") if a.submitted_at else "",
                "" if a.score is None else a.score,
                "" if a.max_score is None else a.max_score,
                "" if a.percent is None else a.percent,
                csv_safe(a.grade),
                a.pending_reviews,
                a.bonus_points if a.bonus_points else "",
                csv_safe(a.bonus_note),
                a.away_count,
                a.away_seconds,
            ]
            + [
                "" if points.get((a.pk, qid)) is None else points[(a.pk, qid)]
                for qid in question_ids(a)
            ]
        )
    return response


def _pdf_response(content: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = content_disposition_header(False, filename)
    return response


@login_required
def attempt_pdf(request, pk: int):
    attempt = get_object_or_404(
        Attempt.objects.select_related("sitting__revision__assessment").prefetch_related("answers"),
        pk=pk,
    )
    if not data.can_view_sitting(request.user, attempt.sitting):
        raise Http404
    options = pdf.PdfOptions.from_query(request.GET)
    return _pdf_response(pdf.render_pdf([attempt], options), pdf.attempt_filename(attempt))


@login_required
def session_pdf(request, sitting_pk: int):
    """All sheets of a session in one file. `status` picks the selection (default: finished)."""
    sitting = _sitting_or_404(request.user, sitting_pk)
    attempts = list(
        sitting.attempts.select_related("sitting__revision__assessment").prefetch_related("answers")
    )
    status = request.GET.get("status", "finished")
    if status not in data.STATUS_FILTERS:
        status = "finished"
    selected = data.filter_and_sort(attempts, status, "name")
    options = pdf.PdfOptions.from_query(request.GET)
    return _pdf_response(pdf.render_pdf(selected, options), pdf.session_filename(sitting))
