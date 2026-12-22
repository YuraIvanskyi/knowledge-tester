# Development log

Newest entry first. Keep each entry short: what changed, what was learned, what comes next.

---

## 2026-12-22: Start page, no marks by default, wide screens, Wi-Fi name

- **No marks by default:** `show_result` is `none` for tests created in the browser, for imported files that do not say, and in the AI prompts. Published revisions store the setting, so existing sessions are unchanged.
- **Start page:** the session link shows the title, facts, name fields and Start, never the questions. Start creates the attempt, so the clock, the live table and leaving-the-page begin there. Autosave and submit no longer start attempts (the `unstarted` payloads are gone); a second tap on Start joins the running attempt by the page's token, a finished one is never joined. The teacher's preview shows the start-page fields above the questions.
- **Wide screens:** `static/css/wide.css` (`--page` 88rem from 1200 px, 104rem from 1840 px) and two-column layouts for the dashboard, session, results, attempt sheet, chooser, settings, question editor and the student's test page.
- **Wi-Fi name** next to the session link and in presentation mode: detected on Windows by adapter GUID, or typed by an admin (`SystemSettings.network_name`, accounts 0004).
- Checked live (headless Edge) at 390, 1024, 1280, 1440 and 1920 px.

## 2026-12-17: Closed sessions hidden on the session list

- The session list shows only open sessions by default. A "Show closed sessions (N)" switch in the header (`role="switch"`, a GET form, so no JavaScript) adds `?closed=1`; it appears only when there are closed sessions (or while it is on). With only closed sessions left the empty state says "No open sessions" instead of "No sessions yet".
- Deleting a closed session returns to `?closed=1`, and "All sessions" on a closed session's page links there too, so the session stays in view.
- Checked live at 1280 and 390 px, light and dark. 8 new tests (`apps/delivery/tests/test_closed_switch.py`); 1798 pass.

## 2026-12-02 (later): Correcting names on results, distribution chart in the summary row

- **Correct the name** on an attempt sheet (a student's typo): admins always; teachers when an admin ticks "Let teachers correct names on results" in /manage/settings/ (`SystemSettings.teachers_can_rename`, accounts 0003). `reports:attempt_rename` (POST) changes the field the name is shown from (`data.name_key`: "name", else the first filled field), so the results table, CSV, PDF, gradebook and live page all follow. The name as typed is kept in `Attempt.typed_name` (delivery 0006) and shown under the heading; the first typed name is kept over several corrections, and going back to it clears the record.
- **Distribution** moved into the summary row as a small column chart on the test's own scale (`data._bands`): one bar per mark on the 12-point, five-point and custom scales (counted by the stored grade, titled "Grade distribution"), Fail / Pass, one per whole point up to 20 points (ten ranges above), ten percent bands on the percent scale. Each column shows its count above the bar and its mark under it; HTML columns with height classes `lvl-0..20` (no inline styles), one accent hue, a tooltip per column and a hidden table for screen readers; over 12 columns every other mark is hidden. The separate section with `<progress>` bars is gone.
- 1790 tests pass.

## 2026-12-02: Theme switch, session page layout, icon actions

- **Theme:** sun / moon / screen buttons next to the language ones (header on wide screens, footer on phones). The choice is a `kt_theme` cookie (`apps/core/theme.py`, `core:set_theme`, POST + redirect like the language), drawn by the server as `<html data-theme>`, so no flash and no JavaScript; "system" removes the cookie. The theme rules use `:root:where(...)` so the print sheets, which reset the colours on `:root` later, still win.
- **Session page:** the live counters moved into the join grid, under the code and the link (one per line on wide screens, three in a row on phones); the QR is a little bigger (36rem / 56vmin); the takers table now comes after the time and session buttons.
- **Sticky header** on staff pages (`topbar-sticky`, signed-in users); not on student pages or in presentation mode (`{% block topbar_class %}`).
- **Icon actions:** the session and test lists use `{% icon_link %}` (`apps/core/templatetags/ui.py`, inline SVG, styles in `static/css/actions.css`): tooltip on hover and focus, the label written next to the icon on phones. Tests got edit, preview, export and delete next to "open session".
- **Results:** a click anywhere on an attempt row opens the sheet (the name link covers the row); the "Open" column is gone.
- `base.css` size budget is now measured with LF line ends (a CRLF checkout added ~0.7 KB). `ui_shots.mjs` login skips the theme form. 1770 tests pass.

## 2026-11-24 (later): Extra points, and the old timer details fixed

- **Extra points** (asked for after the wave): `Attempt.bonus_points` and `bonus_note` (migration 0005). The teacher fills "Extra points" and "What for" at the bottom of a finished attempt's sheet (one Save with the review; a reason is required for any non-zero value; steps of 0.5; negative = a deduction; not for cancelled, unfinished or ungraded work). `grade_test(..., bonus=)` adds them and keeps the total within 0 and the maximum, so percent and grade stay on the scale and the gradebook and profile need no change. Shown on the sheet (with "included in the score" or the cap explained), as "(+2)" in the results table, in two CSV columns, on the PDF sheet and on the student's result page when the test shows the score.
- **Timer at 0:** the page counts on the phone's clock, so its submit could reach the server up to a couple of seconds before the deadline: it was stored as "submitted", and with an empty required question the page came back with the "required" panel until the next tick. The timer now posts `timer_expired=1`; within 10 s of the deadline that is the automatic submit (`services.timer_ran_out`). Further from the deadline the flag is ignored.
- **No-JS clock:** the server writes "9:05" (`services.clock`) instead of raw seconds.
- **Departures before the first save:** `away.js` mirrors what is not recorded yet into two hidden fields; a submit that starts the attempt counts them (a submit of an existing attempt ignores them, so nothing is counted twice). The PDF sheet now names the time away too.
- Checked live in Ukrainian at 390 and 1280 px, light and dark: missing reason refused with the input kept, saved, score and grade recomputed (0 -> 2 of 16, grade 2), results marker. 30 new tests.

## 2026-11-24: Feedback wave from classroom testing (F-01 to F-10)

- **Input:** ten items found while testing; plan and contracts in [specs/feedback-wave-contracts.md](specs/feedback-wave-contracts.md). Method as before: skeleton (98b04fc: `Attempt.away_count` / `away_seconds`, migration 0004, `services.record_away`, `taker:away`, reserved `taker:another` and `assessments:paper_pdf`, 30-minute default), then three workstreams with disjoint files, each checked on its own live server and headless Edge; commits 0aa6b45 (paper PDF), da467c8 (teacher screens), c0d58de (student page).
- **Student page:** Submit left the sticky bar for the end of the form (Enter in a field no longer submits); the "questions left empty" step now sits above Submit, inline with JavaScript and server-rendered without it. The reported "Submit anyway covers the name" was reproduced: after Submit the name fields vanished and the panel took their place at the top; now a "who is answering" line stays there. A row of small numbered buttons replaces the "Question N" links and drives "one question per page", which was ignored until now (client-side paging, all questions without JavaScript, preview pages too). Done page: "Another student on this device".
- **Leaving the page:** `away.js` treats a hidden page, or a window without focus for over 1 s, as away; the departure is sent at once, the time on return; reports made before the attempt exists are queued. Measured end to end: a leave before typing the name plus one while working arrived as 2 times, 5 s. The teacher sees a badge on the session page, a fact on the sheet, a results column and two CSV columns.
- **Teacher screens:** hand-in notes on the session page and in presentation mode (5 s, at most three at once, poll 3 s in presentation mode; old submissions never pop up); previous / next on the attempt sheet in the results table's order with filter and sort, plus the arrow keys.
- **Paper test PDF:** "Print for a written test" on the test page: copies per variant with their own page numbers, blanks, circles / squares, answer lines, optional answer key; labels in the test's language.
- **New tests** start with 30 minutes; the prompts default to 30. Imports keep their own value.
- 1723 tests pass (one flaky check fixed: the preview test looked for "a1" in a page that carries a random UUID); 43 new Ukrainian strings, catalog 887 entries.
- **Learned:** headless Edge does not hide a page when another browser context comes to the front, so leaving was checked by faking `visibilitychange`; a real phone is still the real test.
- **Open:** real phones (app switch, lock screen, iOS Safari) for the away count and the paging; departures before the first save are lost if the student submits without ever answering; on a computer, clicking the address bar for over 1 s counts as leaving; the attempt PDF does not show the away count; a long open question on the paper PDF moves whole to the next page and can leave white space; seen along the way, older: a timer submit at 0 that arrives a moment early is stored as "submitted", not "auto-submitted", and without JavaScript the timer shows raw seconds (both fixed later that day, see above).

## 2026-11-16: Variants of a test, and a Help page with the prompt

- **Format:** a test has `questions` or `variants: [{id?, title?, questions}]` (2 to 10), never both; settings and grading are shared. Question ids are unique in the whole test (an answer is stored under the question id alone), generated ids keep counting across variants, variant ids are `v1`, `v2`, ... One variant is folded into a plain test with a warning; unequal point totals warn. Schema regenerated; example `docs/examples/variants.json`.
- **One rule in the code:** `apps/exchange/variants.py` has `view(test, variant_id)`, the same test with the plain questions of one variant. `Attempt.variant` (migration 0003) stores which one, and `attempt.test` returns the view; taking, autosave, submit, grading, the attempt sheet and the PDF read that, so they needed almost no change. Session-level code (counts, live table, statistics, CSV) uses the helpers.
- **Who gets which:** the questions are on the page before the attempt exists, and the attempt takes the page's token, so the variant is a pure function of the token (`for_token`). To split a class evenly, `services.new_token` keeps a per-session counter in the cache (random start) and draws tokens until one maps to the variant whose turn it is. Measured in the browser: four students in a row got 1, 2, 1, 2. A reload gives the next variant (the attempt does not exist yet); once the first answer is saved the variant is fixed. Answers posted for another variant's questions are not stored.
- **Teacher side:** the test page lists each variant with its own "add a question" links, "Add a variant" (a copy of the last one, to be edited) and "Delete variant" (one left = plain test again); preview has a variant switcher; the session results get a Variant column, statistics per variant over its own takers, the CSV a Variant column with question columns by position; sheets and PDFs name the variant.
- **Help page** (`/teach/help/`, in the menu, linked from Import): the textbook prompt in a read-only box with a Copy button, and the follow-up requests. `apps/core/prompts.py` cuts them out of `docs/llm/test-from-textbook.uk.prompt.md`, so the file stays the single source. The copy button uses `execCommand` first because the Clipboard API does not exist on plain HTTP; with a real click over the LAN address it reports "Copied". The prompt now has a "number of variants" parameter, rules for equivalent variants and a second JSON example (both examples are imported by a test).
- **Also:** the first-run page accepts the host's own LAN address, not only localhost.
- **Verified:** 1635 tests, ruff and `i18n check` clean (844 entries); headless Edge over the LAN address, 25 of 25 (help page and copy, import with variants, add/delete a variant, preview switcher, four students split 2/2 with different questions, live table, results).
- **Not done:** renaming a variant in the browser (titles come from the file; otherwise "Variant N" in the reader's language); the gradebook does not show the variant; the prompt has still not been run on a real PDF.

## 2026-11-16: Classroom readiness: backups, launcher, first-run page, extra time

- **Why:** a readiness review found the system working (1490 tests, lint clean) but with four gaps that matter in a real lesson: no backups at all, no way to give students more time, a start that needs a terminal and `createsuperuser`, and nothing that helps when phones cannot connect.
- **Backups (KT-901):** `apps/core/backup.py` copies the database with SQLite's online backup API into `<data folder>/backups/` (reason in the file name, newest 20 kept): at server start, when a session is closed, from `/manage/backups/` (make, list, download) and with `manage.py backup`. `manage.py restore` checks the file (integrity, is it ours), saves the current database first and writes through the backup API so the live WAL stays valid. Restore is not offered in the browser on purpose.
- **Extra time (KT-307):** `services.extend_time` and +5/+10/+15 min buttons on the session page for everyone still in progress; an attempt that ran out a moment ago counts from now. `timer.js` used to ignore every later answer from the server and submit at its own zero, so it now polls the autosave endpoint (no answers) every 30 s and once more right before the automatic submit, and moves the countdown when the server disagrees by more than 3 s. Side effect: closing a session moves a student who is still on the test page to the result page within half a minute.
- **First run and launcher (KT-902):** with no accounts the login leads to `/accounts/setup/` (first admin, host computer only by `REMOTE_ADDR`, gone afterwards). `Start.cmd` -> `scripts/start.ps1`: finds or installs uv, keeps the venv out of OneDrive, falls back to the installed packages offline, backs up before `migrate`, detects a running instance, warns about a missing firewall rule or a public network profile and offers `scripts/allow-phones.ps1` (elevated). `serve --open` opens the browser.
- **Found on the way:** `serve` collected static files only when the folder was empty, so after an update the old JS/CSS kept being served; it now runs `collectstatic` on every start. This machine's own Wi-Fi is marked Public, which alone would have kept phones out.
- **Docs:** [docs/quick-start.uk.md](../docs/quick-start.uk.md) (teacher guide, Ukrainian) and [docs/llm/test-from-textbook.uk.prompt.md](../docs/llm/test-from-textbook.uk.prompt.md) (PDF textbook -> importable test; its JSON example is imported by a test).
- **Verified live** (launcher on scratch data, real Waitress): HTTP script 20 checks (first run -> import -> session -> add time -> close -> backups -> download), headless Edge 16 of 16 (a visible tab picks up the added time from the poll; a background tab at 0:00 asks the server and stays in; without extra time the page submits itself; closing moves a working student to the result page). 1560 tests, ruff and `i18n check` clean, 805 catalog entries.
- **Not verified:** real phones over Wi-Fi; the elevated path of `allow-phones.ps1` (it changes the firewall, so it was only parsed, not run); a first install on a machine without uv.
- **Left for later, by decision:** `ALLOWED_HOSTS` and the diagnostics page (KT-005, KT-903), "one question per page" (stored, still ignored), the school name on sheets.
- **Next:** a trial lesson with real phones.

## 2026-11-13: Tech-debt pass: two code reviews, 19 findings fixed

- **Method:** `/code-review high` over all apps (two passes, 19 findings, every one reproduced or read in the code before fixing; none dismissed). Each fix has a regression test; the suite grew from 1423 to about 1500 tests and still runs in 30 s.
- **Security and data safety:** the access code now hides the questions until it is entered (it used to guard only the start of an attempt); wrong passwords at the login page are throttled per client address (not per account, so a student cannot lock the teacher out); `isdigit()` guards in the roster views and a non-numeric `project` in the test forms no longer cause a 500 (`isdecimal()` plus a length cap).
- **Races:** a second autosave that overtakes the first response (no cookie yet) now joins the same attempt instead of creating a second one or failing with "already taken"; `start_attempt` is idempotent per token and survives the unique-constraint race; `finalize` flips and grades in one transaction, so the loser of a submit race sees a graded attempt; saving a review sheet and regrading are one transaction.
- **Grading:** grade bands are decided from the exact percentage (1/12 gave mark 1 instead of 2; 49.96 % displayed as 50.0 passed a 50 % mark); `м´ята` with the acute accent now matches `м'ята` (apostrophes are mapped before NFKC); an attempt is graded once, not twice, per regrade.
- **Importer:** `Infinity`, `NaN`, `1e308` points/weights/tolerances and a non-string `type` are errors in the report, not exceptions (the importer is documented as never raising on bad input).
- **Duplication removed:** one `csv_safe` and one Ukrainian sort key (`apps/core/text.py`) instead of three each (the three alphabets differed, so lists sorted differently on different pages); one `mean`.
- **Smaller:** the results CSV names the taker even when the test has no `name` field; a dead branch in the PDF export; `import_test` with two projects of the same title; a `kt.toml` without a trailing newline; a hung load test when one student fails before the start barrier; the test-run warning noise (919 warnings -> 0).
- **Behaviour changes worth knowing:** with an access code the landing page shows a Start form first, questions appear after it; the gradebook sorts Latin names after Cyrillic ones (as the other pages already did).
- **KT-004 criteria now tested:** WAL mode and busy timeout on a real file, and 20 threads of short writes with no "database is locked".
- **Not changed, by decision:** `ALLOWED_HOSTS = ["*"]` (KT-005, needs the LAN address logic); the group class list visible to anyone with a session link (documented limit).

## 2026-11-13: UX wave integration gate closed

- **The "hanging" full `pytest` was not a hang.** Nearly every test creates a user, and Django 6's default PBKDF2 hasher costs about a second per user here; the suite needed 25+ minutes (earlier runs took about 80 s on a faster setup). `config/settings/test.py` now uses the MD5 hasher: **1206 tests in 27 s**, ruff and `manage.py check` clean. No test depended on the hasher.
- **One real failure, environmental:** `test_bad_uploads_give_plain_messages` failed because the rebuilt venv had no openpyxl. A bare `uv sync` (used by `scripts/start.ps1`) removes the `xlsx` extra; `start.ps1` now syncs with `--extra xlsx`, and the README says so.
- **End-to-end pass done** (headless Edge against a scratch instance, 11 of 11 checks): dashboard -> create form -> class session -> a student submits half-empty and sees the unanswered step -> confirms -> teacher cancels the attempt -> the student sees the cancelled note and retakes -> another student keeps working -> closing asks first ("1 student still works") -> auto-submitted -> review with "Save and go to the next" returns to the results. The attempt that "stayed in progress" in workstream C's script was the new confirmation step (a first submit lands on `/submit/`; the attempt finishes after "Submit anyway"), not a bug.
- **Visual re-check** of Manage (teachers, new teacher, settings) at 390 and 1280 px: no overflow, nothing broken. Phone results page 1,859 px for 2 attempts, no sideways scroll.
- README: navigation, cancel attempt, close confirmation, review, test notes.
- **Ownership audit (KT-607) as a test:** `tests/test_ownership_audit.py` reads every `/teach/` route from the URL resolver (a new route without an entry fails), then checks anonymous -> login, another teacher -> the same answer as for an id that does not exist (404, or 405 where the route does not take the method; never a leak of the owner's names), lists scoped to the viewer, and admin not stopped by ownership. 217 checks, no hole found. `/manage/` has its own permission tests; `/s/` is public by design.
- **Load run (KT-310, first measurement)** with the new `scripts/load_test.py` (standard library only; N students start at the same instant: test page, 4 autosaves with think time, submit, done page; an optional teacher polls the stats endpoint) against the real Waitress server (`serve`, 8 threads, SQLite WAL, scratch data):

  | Students | Wall time | Errors | Autosave p50 / p95 / max | Submit p50 / max | Test page p95 |
  |---|---|---|---|---|---|
  | 32 | 4.1 s | 0 | 0.03 / 0.19 / 0.26 s | 0.07 / 0.18 s | 0.18 s |
  | 100 | 6.3 s | 0 | 0.30 / 0.59 / 3.0 s | 1.6 / 2.2 s | 0.32 s |

  All 32 attempts ended submitted and graded. A class of 32 is comfortable; 100 simultaneous starters still lose nothing, only the tail grows (SQLite has one writer, so writes queue). The 1.2 s teacher login is the real PBKDF2 hash. Q5 (maximum concurrent takers) can be answered with "tested to 100".
- **Still open:** tap targets of 21-24 px on inline table links and "Refresh" (UX-18, partly) (Delete test and Export JSON moved to the bottom of the test page, not re-checked visually); the Phase 6 wave 2 items (code review of the seams between the workstreams).
- **Next:** the code review of wave 2, then Phase 7 or the Phase 3/4 gaps.

## 2026-11-13: UX review wave (UX-01 to UX-18), built; integration gate open

- **Method:** a UI/UX review driven through headless Edge over CDP at 390 and 1280 px (`scripts/ui_shots.mjs`), then a contracts doc ([specs/ux-review-contracts.md](specs/ux-review-contracts.md)), a frozen Wave 0 skeleton (commit c39a7bc) and five parallel workstreams with disjoint file ownership, committed one by one (D aff1c83, C 0abb19d, E 94d1783, B fc8d6a7, A 506bf7c).
- **Built:** confirm before submitting unanswered questions (server-side, the timer's auto-submit never asks); cancel an attempt, after which the student can retake; confirm before closing a session while students work; save status, offline strip and a one-minute timer warning; one-row bottom bar; one Save per review sheet with "save and go to the next"; session chooser (`delivery:pick`, `?group=`) and "Open session" on the test page, tests list, dashboard and group page; presentation mode for the share screen; phone card pattern (`cell-title`, `cell-actions`, `table-compact`) on the long tables; lean header (admin: two rows on a phone, one from 700 px).
- **Measured at 390 px (Ukrainian, demo data):** test page 4,088 -> 2,380 px; session results 4,906 -> 2,893 px; import preview (13 rows) 2,985 -> 1,741 px; share screen (8 takers) 2,100 -> 1,245 px; sessions list no longer scrolls sideways (425 -> 390 px); taker bottom bar about 105 -> 61 px; admin header 133 -> 90 px.
- **Learned:** `runserver --noreload` caches templates, so restart after template edits; Git Bash heredocs collapse the backslashes of JS regexes (write such scripts with the Write tool); headless Edge follows the system theme, which is dark here; a full-page capture draws sticky bars mid-page.
- **Open (stopped here on request):**
  1. The full `pytest` run did not finish (28 minutes against about 80 s; killed). Each workstream passed its own tests (`apps/delivery`, `apps/reports`, `apps/assessments apps/core`, `apps/people apps/accounts`, plus `tests/`). Find the hanging test with `pytest -v --timeout` or by running the apps one by one; suspects are the new submit-confirmation and close-confirmation paths and the `tests/test_offline_*` files. Wave 0 alone passed the full suite in the normal time.
  2. The end-to-end pass of section 10 of the contracts is not run. A script exists in the scratchpad (`e2e.mjs`), not in the repo; it covers dashboard -> chooser -> class session -> half-empty submit -> panel -> cancel -> retake -> close with one student working -> review with "save and next". One thing to confirm there: workstream C saw an attempt stay "in progress" after a scripted final submit; it is probably the new unanswered-questions step, unconfirmed.
  3. Visual re-check of the Manage settings and create/edit pages after the final CSS changes (E did not).
  4. README (navigation, cancel attempt, close confirmation) and the contracts doc status line.
- **Next:** unblock the full suite, run the end-to-end pass, fix what it finds, then update README.

## 2026-11-12: Phase 6, People (KT-601 to KT-606)

- **Method:** first a frozen skeleton (the `apps.people` models `Group` and `Student`, `Attempt.student`, `Sitting.group` and `use_pin`, `accounts.SystemSettings`, ownership helpers in `apps/people/access.py`, name normalisation in `names.py`, reserved URL names pointing at a 501 stub) and a contract ([specs/people-contracts.md](specs/people-contracts.md)); then five agents in parallel with disjoint file ownership, each verifying its part on a live server with its own data folder. Translations were written as fragments in `locale/uk/parts/` and merged once (735 catalog entries, `i18n.py check` clean).
- **Built:** admin area at `/manage/` (teacher list, create, edit, deactivate, password reset with a password shown once, system settings, invite-code self-registration that is off by default and throttled); roster (groups, students, printable PIN sheet, one preview-and-confirm import for pasted lists, CSV with encoding/delimiter detection and XLSX through the `xlsx` extra); group-bound sessions (name picker, optional PIN with 5 tries per student per 5 minutes, `max_attempts` per student on all three start paths); linking of free-name attempts with ranked suggestions; student profile (history, averages per project, notes, CSV, PDF, delete with a keep-or-delete choice); group gradebook with CSV.
- **Decisions:** a student belongs to at most one group; PINs are plain text on purpose (classroom convenience, not a credential); gradebook cell = best counted attempt; "counted" = submitted or auto-submitted, has a score, not voided, and "provisional" while `pending_reviews > 0` everywhere; KT-607 sharing between teachers and KT-608 student logins are skipped (Could; plan Q3).
- **Learned:** `button.btn` in `base.css` outranked `.btn-primary`, so primary buttons were unstyled and three workstreams each added a workaround (fixed once in `base.css`, workarounds removed); Python text IO defaults to cp1252 on this Windows machine, so a one-line edit corrupted UTF-8 files until `encoding="utf-8"` was added; headless Edge cannot render below about 500 px, so phone views are rendered in a 390 px iframe; SQLite orders "І" after "Я", so Ukrainian sorting is done in Python.
- **Known limits:** the class list of a group session is visible to anyone who has the session link (names only); a classmate can lock another student out of a PIN session for 5 minutes by guessing; PDF layout was checked as extracted text only; the school name from settings is stored but not printed yet.
- 1113 tests (was 454), ruff clean.
- **Wave 2 (running):** ownership audit matrix over every URL, a read-only code review of the seams between the workstreams, an end-to-end scenario plus a 32-taker load run on the real Waitress server, and a UX pass in Ukrainian, light and dark. Results go in the next entry.
- **Next:** finish wave 2, then Phase 7 (local LLM assistant) or the Phase 3/4 gaps the prototype skipped (resilience and timer details, item analysis).

## 2026-11-11: Fixes after first review

- **Language switcher:** now abbreviations (ENG, UA; the full name is the tooltip and the accessible name). The same markup (`templates/core/_lang_switch.html`) is rendered in the header and in the footer; CSS shows the header one from 640 px up and the footer one below that (no JS). The footer is hidden on desktop.
- **Delete:** a test (confirmation page says how many sessions and attempts go with it; `Sitting.revision` is PROTECT, so `services.delete_assessment` removes sessions first, in one transaction) and a session (all its attempts and answers; the test is untouched). Both are POST-after-confirmation and ownership-checked. Buttons on the test page, the session page and the session list.
- **Reopen:** a closed session can be reopened (`delivery:reopen`), same link and code, `closed_at` cleared. Attempts auto-submitted at close stay finished, and `max_attempts` still applies.
- 16 new Ukrainian strings, 454 tests.

## 2026-11-11: PDF sheets (KT-501 to KT-503)

- `apps/reports/pdf.py` (fpdf2 + bundled DejaVu Sans, extracted from the matplotlib wheel; licence kept in `assets/fonts/`). One sheet per attempt: header with taker fields, score, grade and a "provisional" note, then each question with points, a result word (colour plus text, so it survives black-and-white printing), the answer, the correct answer and the teacher comment. Questions are kept together on a page; page footer shows the attempt code, taker and page n/N.
- Options: compact or full, A4 or Letter, correct answers / comments / unanswered on or off, shorten long questions, and for batches "continuous". Batch = the whole session sorted by name, default finished attempts only (`status` filter: needs_review, all without voided).
- UI: a "Download PDF" box on the attempt sheet and "Download all as PDF" on the session results page. The PDF opens inline in the browser with a Unicode file name.
- Checked: Ukrainian glyph coverage of both fonts, text read back with pypdf, hostile input (control characters, emoji, very long words), sizes (about 24 KB for a sheet; 40 sheets under 1 MB), permissions. Looked at the rendered pages once.
- Learned: with a wider points column the question layout no longer leaves gaps; page numbers in a batch are for the whole file, not per sheet.
- Not done: selection of individual attempts by checkboxes (only the status filter), per-sheet page numbers in a batch, the language of a test driving the PDF labels (KT-803), a school name/logo in the header.
- Next: Phase 6 (people).

## 2026-11-11: Browser editor for tests

- Teachers can now build a test without writing JSON: "New test" (title + project), test settings (time limit, attempts, shuffling, what the student sees, grading scale and pass mark, taker fields), and a question editor for all five types, with up/down, duplicate and delete (with a confirmation page). Plain server-rendered forms, no JavaScript, so it works on a phone and under the CSP. Code: `apps/assessments/editing.py` (pure functions), `editor_views.py`, `templates/assessments/editor/`.
- Rule: every single question and the settings are validated by the importer before being stored, so an edit that would make the test invalid is refused with a plain message and the input is kept. Only the test as a whole may be incomplete (a new test has no questions and cannot be published until it has one).
- Editing a published test keeps its revisions untouched and marks "unpublished changes"; republishing creates the next revision.
- Option rows: clear the text to remove one, "Add an option" re-renders with one more row. Option and question ids are kept on edit.
- 92 new Ukrainian strings (`locale/uk/parts/editor.po` merged into the catalog). 413 tests.
- Preview as taker (KT-206): "Preview" on the test page renders the draft with the real taker template (`delivery.taker_views.render_preview`), so shuffling, hints, the choose-N cap and time-limit notice match what students see. Nothing is stored (no sitting/attempt); posting only re-renders with the answers kept, and `autosave.js` sends nothing in preview mode (`data-preview`). Correct answers and rubrics are never in the page.
- Not done yet: test duplicate/delete/move between projects and project management (KT-201/204), question images (KT-207), "ready to publish" checklist on the editor (KT-205; the detail page already lists importer errors), custom grade thresholds in the UI.
- Next: PDF sheets, then Phase 6 (people).

## 2026-11-11: Simplistic prototype (end-to-end)

- Built in parallel by four workstreams (see [specs/prototype-contracts.md](specs/prototype-contracts.md)): exchange + assessments, grading + reports, delivery (sessions, QR, taker flow), core + accounts + UI kit + `serve` + test harness.
- Verified on a live server with a script: login -> import/publish (`seed_demo`) -> open session -> QR/code -> student answers on the taker pages -> autograde (provisional while an open answer is pending) -> manual review -> final grade -> CSV -> close session. 349 tests pass, ruff clean.
- **Deviations from the plan, to revisit:** questions/options are not separate tables (the Test Document JSON is the source of truth, KT-101 is only partly done); no in-browser test editor (tests come from JSON import, KT-203 not started); no PDF sheets (browser print CSS only), no student/group roster, no LLM, no Ukrainian translation, no backups/launcher; ALLOWED_HOSTS is `*`; `one_question_per_page` ignored; no login throttling.
- Server caps `choose_n` selections at `n` (the scoring formula would otherwise reward ticking everything).
- Next: in-browser editor, PDF sheets, then Phase 6 (people).

## 2026-11-10: Planning groundwork

- Turned [concept.md](concept.md) into [plan.md](plan.md), covering the stack, architecture, data model, grading rules, exchange format, the LAN delivery design, UI guidelines and a roadmap of 10 phases (78 tasks).
- Recommended stack: Django 6 + HTMX + SQLite (WAL) + Waitress + WhiteNoise, fpdf2 for PDFs, segno for QR codes, pydantic for the exchange schema, and an optional LLM through an OpenAI-compatible API (Ollama by default).
- Set up tracking: [BOARD.md](BOARD.md), [issues/](issues/) with issue files for the Phase 0 tasks, [decisions/](decisions/) with ADR-0001 to ADR-0006 (proposed), and [specs/](specs/).
- Noted for setup: the repository sits in OneDrive, so the database and virtual environment must live outside it (plan §19.3).
- **Next:** review the open questions (plan §23, especially Q1 on question types), accept the ADRs, then start KT-001.
