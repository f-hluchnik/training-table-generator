# Tickets

Status: **todo**, **in progress**, **done**, **blocked (reason)**. One branch per ticket, named `t-NN-short-name`.

All decisions needed for T-01–T-10 are made (D-001–D-029). Q-5 is for the later ticket (T-12). The website (T-11) and coloured print (T-13) were dropped in S6 (D-036); the generator in the browser came back as T-24 (D-052).

```
T-01 ─▶ T-02 ─┬─▶ T-03 ─┐
              ├─▶ T-04 ─┼─▶ T-06 ─▶ T-07 ─▶ T-09 ─▶ T-10
              ├─▶ T-05 ─┘                  ▲
              └─▶ T-08 (from a hand-written plan.json) ─┘
```

---

### T-01 Project skeleton — done
- `pyproject.toml`: package `ttg`, `requires-python >= 3.11` (D-011), `typst` pinned, `pytest` as a dev dependency, console script `ttg`.
- Development in a virtual environment: `python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'`, documented in the README.
- `src/ttg/` layout, `tests/`, `seasons/`, `templates/`.
- `.gitignore` covers `__pycache__`, `.venv` and build output (`out/`).
- GitHub Actions workflow running `pytest` on push.
- The prototype stays untouched until T-10.

**Done when:** `pip install -e .[dev] && pytest` passes on a clean checkout (with an empty test suite plus one smoke test) and CI is green.

### T-02 Domain model and season file — done
- `model` dataclasses, `spec` loader and validation with clear error messages.
- Fix the `season.toml` schema (PLAN §4).
- Fix the `plan.json` schema and write a hand-made sample for the first 4 weeks of 2026, which T-08 uses.
- Write `seasons/2026.toml` (from `docs/reference/`) and `seasons/test-2027.toml`.

**Done when:** both seasons load; invalid files (bad date, start after the last race, unknown field) fail with a message naming the field; the schema is documented in PLAN §4.

*Done 13 Nov 2026 (S1):* schemas D-025–D-027. The `Pace` type (parse and format) was salvaged here because the loader validates paces; T-03 adds the derivation. Only the input-side model exists; `Phase`, `Week` and `Plan` come with T-04 and T-06. Sample: `tests/fixtures/sample-plan-2026-weeks-1-4.json`.

### T-03 Paces — done
- `Pace` (parse, format) exists since T-02; add what the derivation needs.
- VDOT from a race result and derived easy / MP / T / I (D-015); overrides.
- Verify against Daniels' published tables for at least three VDOT values.

**Done when:** tests pass, including the 3:30:02 check in `TRAINING_MODEL.md` §2, with deviations from the table documented.

### T-04 Calendar and phase layout — done
- Monday weeks; the month of a week; race weeks, multi-day races; plan length from `start` or `weeks`.
- Error when a race falls before the start implied by `weeks` (the loader only checks an explicit `start`).
- Backward layout and compression with warnings (`TRAINING_MODEL.md` §5).
- Calibrate the default lengths table and record the sources.

**Done when:** tests pass for:
- the 2026 layout (with its overrides) matching the reference phases;
- one race;
- two A races 3 weeks apart;
- a C race inside a build;
- a 6-week plan for a marathon (warning);
- start after the race (error).

*Done 13 Nov 2026 (S3):* `ttg.calendar` and `ttg.layout`; the layout rules, the calibrated lengths and the calendar edge cases are D-029. The test cases and their expected layouts were confirmed by the owner before implementation (`tests/test_layout.py`). The layout returns phases (`build`, `specific`, `taper` ending with the race week, `recovery`); deload and race weeks are week kinds that T-06 sets inside them. C races get no phase; T-06 finds their week with `Calendar.week_of`. Warnings W-1 and W-2 come from the layout. `SeasonError` moved to `ttg.model`, so the pure core doesn't import the loader.

### T-05 Sessions and progressions — done
- Session catalogue (`TRAINING_MODEL.md` §1); 3–6 runs per week (D-016); regular and reduced easy runs (D-022).
- H/I/T progressions salvaged from the prototype, MP repeats, LR with MP km, strides.
- Quality km estimate; T cap.

**Done when:** tests reproduce the 2026 quality sessions and their km.

*Note (T-05):* the session types and reps are reproduced exactly; the km only within 3 km, because the owner's km are hand estimates (`TRAINING_MODEL.md` §3). Left for T-06: LR progression and caps, `LongRun` printing (`28 km (10 MP)`), which week gets which session. The hill rule keeps doubling the duration every 4th occurrence (5×2′, 5×4′, …); not capped, since 2026-length plans never reach it. *Limited since S8: reps of at most 2′, 20′ in all, held at 9 × 2′ (D-043).*

### T-06 Week expansion and overrides — done
- Phase rules → weeks, the 3:1 cycle, phase labels (D-026), LR progression and caps, deload, taper, race and recovery weeks.
- `[overrides]`, with an error for an override past the last week; `export` to `plan.json` (D-027).
- Prune `seasons/2026.toml` overrides that the defaults make unnecessary, and list the remaining differences (D-020).

**Done when:** golden test: `seasons/2026.toml` produces the reference table week for week (intentional differences listed in the test). `test-2027` is reviewed by the owner and frozen as a snapshot.

*S5 (13 Nov 2026):* `ttg.expand` (phases → weeks, overrides), `ttg.long_run` (growth, caps, deload, taper, restart), `ttg.export` (plan.json); the rules are D-030. Golden test `tests/test_golden_2026.py`: no overrides were added to copy the reference (owner); every difference is listed with its reason. Snapshots of both seasons in `tests/fixtures/plan-*.json` (`tests/test_snapshots.py`); the generated 2026 plan replaced the hand-transcribed `sample-plan-2026-full.json`. `build_session` gave way to per-type progressions (`progression_session`), so a rotation can continue across phases and past a C race. After the owner's first review (S5): longer C races replace the long run, the I progression is capped, races print their distance and are listed in the footer, a C race in a recovery block warns. Coach review of test-2027 (D-033): MP long runs alternate with plain ones, no MP in a tune-up race's week, strides in race week. The owner approved test-2027 with these rules; `plan-test-2027.json` is frozen.

### T-07 Checks — done
Warnings W-3 to W-8 (`TRAINING_MODEL.md` §7), each a small function with a named threshold constant. W-1 and W-2 come from the layout since T-04 (D-029); T-07 only merges them.

**Done when:** each check has a firing and a non-firing test; 2026 produces the expected warnings (W-4, W-8, shortened specific block).

*Done 13 Nov 2026 (S5):* `ttg.checks` (`check(plan)` returns every warning, ordered by week); D-031. 2026 warns W-8, W-4 (weeks 13, 14), W-3 (week 14, the 40 km override) and W-1. The snapshots now carry the warnings. Since the I progression is capped (D-030), W-6 and W-7 fire only for overrides; test-2027 has none.

### T-08 Typst renderer — done
- `plan.typ` (first `templates/plan.typ`, since T-09 `src/ttg/plan.typ`) reproducing the reference sheet from `plan.json` (PLAN §5), starting from `tests/fixtures/sample-plan-2026-weeks-1-4.json`; gauge per D-019 (1 km per box, 80 % marker); line hierarchy per D-024; an ER column wide enough for 4 easy runs.
- Fonts: choose ones bundled or commonly available, and document the choice (D-028).
- Added: `ttg.render` (`render_pdf`, `render_file`; the plan reaches Typst as the `plan` input), and `tests/fixtures/sample-plan-2026-full.json`, the whole 2026 table transcribed for layout tests (MP km in long runs are placeholders). T-06 replaced it with the generated snapshots `plan-2026.json` and `plan-test-2027.json`.
- Packaging: `render.TEMPLATE` points into the repository, so it works from a checkout or an editable install. Shipping the template inside a wheel was left to T-09 (done, D-035).

**Done when:** the hand-made sample renders, and later the full 2026 plan. Compare a page image side by side with the reference PDF; the owner approves the look on a printed page (D-024).

*Done 13 Nov 2026 (S5):* the owner approved the printed look and D-028. Added: a minimum row height of 3.7 mm; plans above about 40 weeks continue on a second page with the header repeated (D-028).

### T-09 Command line — done
- `ttg build SEASON.toml [-o DIR]` writes `plan.json` and `plan.pdf` and prints warnings.
- Exit code 0 when built (with or without warnings), non-zero on input errors.

**Done when:** an end-to-end test builds both seasons.

*Done 13 Nov 2026 (S6):* `ttg.cli` (`build`), `render.write_outputs`; `tests/test_cli.py` builds both seasons and compares `plan.json` with the snapshots. Warnings go to stderr as `warning W-4 (week 13): …`, the written paths to stdout; an input error (invalid season, unreadable file) prints `ttg: error: …` to stderr, exits 1 and writes nothing. Without `-o` the output goes to `out/<season file name>/`, so two seasons never overwrite each other. The Typst template moved into the package (`src/ttg/plan.typ`) and is declared as package data, so an installed wheel renders too (D-035). CI builds both seasons and keeps the PDFs as a build artefact.

### T-10 Remove the prototype — done
Delete the prototype files and Flask (D-014); update the README.

**Done when:** the repository contains only the new package; tests and both builds pass.

*Done 13 Nov 2026 (S6):* deleted `config.py`, `generator.py`, `build.py`, `my_plan.py`, `plan_table.py`, `app.py` and `templates/index.html` (the Flask page; `plan.typ` had moved into the package in T-09). Flask was not declared in `pyproject.toml`, so no dependency needed removing. Nothing in `src/` or `tests/` referenced the prototype. The salvaged parts (`Pace`, the H/I/T progressions, the quality-km estimate) live on in `ttg.paces` and `ttg.sessions`. Both seasons build unchanged (the snapshots are identical).

### T-14 Review and refactoring — done
A whole-project review by an architect and an engineer (S7, 13 Nov 2026), and the owner's answers to its questions (Q-7–Q-10).

*Bugs fixed:*
- **Long plans lost weeks.** A month or phase band longer than a page could not break (Typst cells spanning only fixed-height rows are unbreakable by default), so a real 60-week plan put the title alone on page 1, the table on page 2 and cut off weeks 55–60. The bands are now breakable, and a band continued on the next page is labelled again there (D-037). The old test repeated 2026's short bands and missed it; the new ones render a generated 60-week plan.
- **Crashes instead of input errors:** `nan`/`inf` distances, a season file that is not UTF-8, an override key like `²`, and a deload after three long C races (an `assert`). The first three are `SeasonError`s naming the field; the deload reduces the plan's first long run.
- **Two adjacent phases with one label** (back-to-back tapers) merged into one band: `plan.json` 2 numbers the phases (D-037).

*Behaviour changed (owner):* an override can no longer replace a race (D-038); W-4 and W-5 skip a race in the long run's place (D-039).

*Code:* `Plan.warnings` holds every warning (`expand` runs the checks; `export(plan)` takes no separate list, so it cannot drop W-3 to W-8 by mistake). `ruff` and `mypy --strict` in CI (D-040), with the typing they asked for: required `spec` fields read through a `REQUIRED` default, `Session` repetitions narrowed. `Race.date` no longer shadows `datetime.date`. `gauge.km_per_box` dropped, `render_file` removed (unused), `MARATHON_KM` defined once, the template computes its bands once. Shared test helpers in `tests/support.py`.

*Verified:* both reference seasons produce the same `plan.json` as before except for the contract change (`schema_version` 2, `weeks[].phase`, no `km_per_box`); their sheets are unchanged by eye; the 60-week plan has two pages with every week and every band labelled.

### T-15 Hilly races — done (merged in #21; #20 had gone into the T-14 branch)
Q-8 (b), owner S7: a `hilly` marker on a race leans its race-specific block into hill repeats, as an experienced coach would adjust it; the race type, phase lengths and caps stay by distance.

*S7:* `[[race]] hilly = true` (D-041, proposed by the coach, for the owner in the PR). The specific block alternates hill repeats with the race's own intensity, threshold instead of marathon pace; no MP km in the long runs; the footer marks the race `(A, hilly)`. Everything outside the specific block is unchanged (tested). Both reference seasons are unchanged (no hilly race).

*S8 (13 Nov 2026):* PR #20 was stacked on #19 and merged 14 seconds after #19, so it went into `t-14-review-refactor` instead of `main`. The same commit is brought to `main` in a new pull request, unchanged; checked again there: lint, types, 331 tests, both reference seasons' `plan.json` identical to `main`. Checked on long hilly plans: with hills every other week, the uncapped hill progression peaks at 8 × 2′ in a hilly test-2027, 6 × 4′ in a 43-week and 9 × 4′ (36′ of hard climbing) in a 52-week hilly plan, the order of the 40′ threshold cap. *Owner, S8:* cap it, and label no race-specific block with a distance its race is not. Then (owner): never more than 2′ of uphill running in one rep, and a warning for overrides. Done in the same PR: hill reps of at most 2′ and at most 20′ of effort, the progression held at 9 × 2′, warning W-9 for overrides (D-043); a 30 km race's block is labelled *specific* (D-042). Both reference seasons unchanged; a 30 km hilly sheet inspected. The README was rewritten to explain the whole tool without the other documents.

### T-16 Band labels fit their bands — in review
*Owner, S8:* *recovery* overlapped its band on a generated sheet. Every month and phase label now shrinks to fit its band; a phase band too short for its word at 5 pt shows a short form from `plan.json` (`phase_short`, schema 3), e.g. *rec.* for a one-week recovery (D-044). Tested: on a 38-week plan with one-week taper and recovery bands every label fits, the short forms print at ≥ 5 pt; the 2026 sheet keeps every label at 8 pt, test-2027 all but its one-week *oct* (7.7 pt); the reference seasons' `plan.json` differ only by `phase_short` and the version. Sheet inspected.

*Also reported (S8):* an 18 km race's block printed *half*. On `main` (D-042, merged in #21) it prints *specific*, checked with an 18 km season; the sheet was most likely built from a checkout before #21 (`git pull`).

### T-17 No 80 % marker — in review
*Owner, S8:* remove the 80 % marks from the gauge and reword the success rule (D-045). The marker and `weeks[].box_80pct` are gone (`plan.json` 4); the footer reads "A week counts as fully done at 80 % of its planned km." Branched from T-16 (#22), which also changes the `plan.json` version. Snapshots regenerated: only `box_80pct`, the footer text and the version change. 2026 sheet inspected.

### T-18 Output next to the season file — in review
*Owner, S8:* the output folder depended on the folder `ttg` was run from. The default is now `out/<season file name>/` next to the season file (D-046); `-o` is unchanged. Tested: a build from another folder writes next to the season file and creates no `out/` in the working folder; checked by hand from two folders.

### T-19 A quiet footer — in review
*Owner, S8:* the legend should look minimalistic. The footer's typography is quieter (D-047): code bold, pace plain, description grey, no punctuation clutter; races and rules separated by grey dots. Two legend texts tidied in `plan.json` (`4:15 + 2′ jog`, *fast, relaxed strides*). Snapshots regenerated, diff reviewed; 2026 and a hilly test-2027 sheet inspected. *Owner's review:* a colon after each code; the race dates set apart (bold, first; `footer.races` structured, `plan.json` 5); then, after trying a grey `|` and a map-like key, hierarchy by type alone: descriptions italic instead of grey, a thin black rule between entries. Sheet inspected again (full page).

### T-20 Sheet redesign — in review
*Owner, S8:* "what would an experienced designer change on our table?" Rendered variants; the owner chose the table in the mono with light fills and the footer's data in the mono (D-048). Built: the whole table in DejaVu Sans Mono, the note column 7 pt in a 1 mm wider column; `6×1′` notation; outline 1.2 pt for the frame only, group 0.6 pt; paler fills; regular day names and codes; week numbers grey; 14 pt title aligned with the table. In the mono a one-week band's short form was about 3 pt rotated, so a band label is now set rotated or horizontal, whichever is larger (5.6 pt). Branched from T-19 (#25). Checked: the snapshots change only in the notation; the golden test reads the reference in the new typography; 40 weeks on one page, 60 on two; sheets inspected: 2026, a 38-week plan with one-week bands, page 2 of a 60-week plan.

### T-21 Smaller text for long plans — in review
*Owner, S8:* the font should be a bit smaller for long plans (example: 40 weeks). The table's text shrinks in proportion to the row height, from 8 pt at full rows to 7 pt at the smallest (D-049); title and footer unchanged. Tested: 2026 (23 weeks) stays at 8 pt, 30 weeks between, 40 weeks at 7 pt; the 40-week plan still fits one page; sheet inspected. `plan.json` unchanged.

### T-22 Bridge week and footer notes — done (merged in #28)
*Owner, S9:* the 2027 coach review (D-050). The first week after a recovery block is a bridge: regular easy runs, the week's session at half its reps, the restart long run without MP km; the 3:1 count starts after it. Two footer notes: vary the easy runs; re-check paces. `plan.json` 6. Tested: kinds, quality, long run, easy runs and the cycle around a bridge; no bridge without recovery; `bridge_session` halving. 2026 golden: weeks 20–21 listed as differences (MP 1 × 3 km and 24 km in the bridge, MP km in week 21). Snapshots regenerated, diff reviewed. 2027 and 2026 sheets inspected; the footer now wraps onto two lines between entries.

### T-23 Landing page — in review (#29)
*Owner, S9:* a small bilingual (Czech, English) GitHub Pages page for people who want to use the generator: purpose, philosophy, usage; less technical than the README. Design iterated with the owner before the PR (D-051). Draft 1: `site/` with both languages, the example sheet drawn from the built `plan.json`, the Pages workflow. Checked: both pages at 1440 and 390 px; colouring a day and the km gauge by mouse and keyboard; no console errors. Not verifiable here: the workflow itself (needs Pages enabled). *Draft 2 (owner's review):* km coloured green/yellow/red by share of plan; T and MP list their 2′ jog; strides explained; paces: derived from a race result or set in the file; sources described honestly with examples; every option in a folded reference, guarded by `tests/test_site.py`; the whole season and the sheet's footer on the page instead of a PDF download; the owner's Czech terms. Czech reviewed by two independent AI reviewers (linguist, writer); a native human proofread is still advised. *Draft 3 (owner's review):* install code keeps its lines (an inline-code rule had collapsed them); no warm-up sentence (every km of a quality run already counts: `sessions.session_km`); restructured after an AI web-designer review: what-you-need line in the hero, minimal file, common changes, *Keep your paces current*, a reference in three folds. New Czech passages reviewed again by the two AI reviewers. Then: the red corner is the fifth mark in a day's click cycle; the example race is Běhej lesy Lednice (the page's TOML example builds without warnings).

### T-24 The generator in the browser — in review
*Owner, S10:* "what would it take to make it possible to generate the table on the website?" Then: Pyodide, a form in Czech and English with all the fields, and a printout that may differ from the PDF if that simplifies it (D-052).

Built: `ttg.web` (the form's texts → `parse_season` → `expand` → `export`, plus the season file written back); `site/generator/` and `site/cs/generator/` (the form, the sheet, print, download of the season file, the last form kept in the browser); `site/sheet-render.js` (the sheet's drawing, taken out of `sheet.js` and shared with the landing page's example); `site/generator.js`, `site/generator.css`; the Pages workflow builds the package as `site/ttg.whl`; both landing pages link to the generator.

Checked: 415 tests (new: `tests/test_web.py`, the generator page's guards in `tests/test_site.py`), ruff, mypy. In headless Chrome with the Pyodide 314.0.8 files from npm, both pages: a 2027 marathon builds 32 weeks; the 2026 season entered by hand gives the 23 weeks and the five warnings of the golden test; an invalid entry marks its field; the Czech decimal comma; rows and changes added and removed; the form restored after a reload; the season file downloaded. Printed to PDF: 23, 32 and 40 weeks on one A4 landscape page, 60 weeks on two, blank. The sheet inspected.

Not verified: the jsDelivr path of this Pyodide version (the sandbox cannot reach it); the Pages workflow; a real printer; Safari and Firefox. Known gaps: errors, warnings and the sheet's labels are English on the Czech page too; a plan above 40 weeks prints a second page without the header; the Czech text wants a native proofread (as T-23).

### T-25 A safe web generator — in review
*Owner, S10:* "the tool should not refuse a plan, but the website could [...] If not, then we should use the Web Worker. But I want the app to be safe since it's online." (D-053)

Built: the 104-week limit in `ttg.web` (`MAX_WEEKS`, `_check_length`); `site/generator-worker.js` and a worker client in `generator.js` with a 10 s timeout, a restart, and a message of its own; a Content-Security-Policy on both generator pages; the generator pages' `.slow` alert.

Checked: 424 tests (new: the limit and the cases it refuses in `tests/test_web.py`, the policy and the worker in `tests/test_site.py`, mutation-checked), ruff, mypy. In headless Chrome: the 1900 start refused in 0.09 s; a forced runaway build terminated at about 10.5 s and the next build succeeded; both pages under the policy, with no console violations.

Not verified: the live Pages site and jsDelivr (unreachable from the sandbox); Safari and Firefox. Open for the owner: serve Pyodide from the site instead of jsDelivr (D-053).

### T-26 A keyboard with a colon for times — done (merged in #33)
*Owner, S11:* on an iPhone (Safari) the race time and the paces could not be typed: their fields asked for the numeric keypad, which has no colon. No phone keypad has one (`inputmode` numeric, decimal and tel alike), so the five fields that take `m:ss` or `h:mm:ss` now use the full keyboard, without autocorrect, capitals or spell-check. The distance and the whole-number fields keep their keypads. `tests/test_site.py` fails if a field whose placeholder has a colon asks for a keypad. Not verified on a real iPhone (no device in the sandbox).
### T-27 Beginner mode — done (merged in #34)
*Owner, S11:* small starting numbers gave hard sessions in week 1, a long run growing 3 → 5 → 7 km and a 16 km peak before a first 10 km; asked for a gentle mode with a coach's advice, a motivating plan without warnings. After the first version, the owner's review and a second coach review changed the rules: gentle intensity earlier and inside a run, the long run kept with 2 runs, a slower start, goals and no race (D-054).

Built: `[load] beginner` and `[[race]] goal` (`ttg.spec`; `race_result`, `[paces]`, `easy_run_km` and the race optional for a beginner; 2–4 runs); `ttg.beginner` (the rules and their constants, TRAINING_MODEL §11); `_BeginnerExpander` in `ttg.expand` on small hooks of the standard expander (the long run before the easy runs within a week, the easy run's length for floors, the deload's long run, the quality km by week); the session type F (fartlek); the legend and the beginner's footer rules; reps under a minute in seconds (`6×30″`); `GOAL` on the sheet; checks W-10 and W-11 for the standard mode, W-12 for a beginner; the web entry point; a beginner checkbox, a goal checkbox and F on the generator page (the form's redesign is T-28); both landing pages' reference.

Checked: tests (`tests/test_beginner.py`; W-10, W-11 in `tests/test_checks.py`), ruff, mypy; both reference seasons build an identical `plan.json`; the owner's case follows the second coach review's table; a beginner's sheet rendered and inspected.

### T-28 A short form — done (merged in #35)
*Owner, S11:* the form is overwhelming at first sight (D-055). Built on T-27: the level choice first; *Your race or goal* with the goal checkbox, every race removable ("just start running"); the race's date and distance, the runs and the recent race visible; everything optional in one *More options* fold; race name and priority in the race's fold, an unnamed race named as its row; the level, when left open, decided by `ttg.web` (no race time, or W-11) and shown afterwards. Both languages.

Checked: tests (the level in `tests/test_web.py`), ruff, mypy. In headless Chrome with the Pyodide 314.0.8 files from npm, both languages: no race and an open level builds 9 weeks to `GOAL 5 km` as a beginner, and a reload keeps it without a race; a goal prints `GOAL 10 km` and "10 km (goal)"; an open level with a 3 km long run and no race time builds a beginner's sheet with no warnings and sets the level; "I train regularly" requires the race time; with 1 km / 3 km it shows W-10 and W-11; a reload keeps the level; no console errors under the policy. The phone view is shorter (2,521 → 2,087 px at 390 px). Not verified: Safari, Firefox, a real iPhone.

### T-29 More runs don't hold the long run back — done (merged in #36)
*Owner, S11:* with 4 runs a week from 1 km easy runs, a beginner's long run peaked at 7 km before a 10 km goal, against 9 km with 2 or 3 runs: every easy run had to catch up to half the long run before the long run's turn. Now only one has to (the step goes to the easy runs while even the longest is under half the long run). And the quality run moves from the shortest to the longest of the short runs: with the new rule a 1 km run would otherwise have carried F 6 × 1′, about 12 minutes with its walk breaks.

Checked: the owner's case peaks at 9 km with 2, 3 and 4 runs, with the same weekly totals as before (4 runs: 6 → 16 km); every F or H sits in a run of at least 2 km; tests (`test_more_runs_do_not_hold_the_long_run_back`), ruff, mypy; both reference seasons build an identical `plan.json`.
### T-30 A centred page — done (merged in #37)
*Owner, S11:* the whole site is aligned to the left on a desktop, which feels odd. The page is now a block as wide as the example sheet with a little air (`--page: 72rem`; the sheet is about 70.7rem), centred, with the text column flush left inside it: text, masthead and sheet share one left edge, and a wide screen has even margins. Phones are unchanged (the page is wider than their screen). The generator's print layout drops the width (`max-width: none`), as it drops the padding. Checked by eye at 1440 and 1920 px, both pages. Then (owner): the example sheet still stuck out past the text. Of two mock-ups (cropped to the text width, or without the gauge) the owner chose the second: the first weeks show the calendar and the sessions, about as wide as the text, and *Show the whole season* adds the kilometre gauge; the caption says so. Checked at 1440 and 390 px in both languages: the gauge hidden in the preview and shown in the whole season, no console errors.

### T-31 A centred column — in review
*Owner, S11, after #37 was merged:* The site still sat on the left, because the 72rem block was twice as wide as its text. Now the column itself is centred and only as wide as its content (`--page: 44rem`: the form, the example's first weeks), and a whole sheet, on the landing page or built on the generator page, breaks out of it, up to 80rem, centred on the column (`--wide`); the sheet's footer no longer widens the sheet (`contain: inline-size`). Measured at 1920, 1440 and 390 px: column, preview, whole sheet and built sheet symmetric, no sideways scroll of the page; a 32-week plan still prints on one A4 page.

### T-32 Band labels fit on the web sheet — done (merged in #39)
*Owner, S12:* a phase word longer than its band stretched the row on the web sheet. The month and phase labels are now fitted like the PDF's (D-056). Checked in headless Chrome: the five seasons of the owner's coach review drawn on a test page, every row 31.4 px and every label inside its band (before: up to 42.1 px); the generator page (Pyodide 314.0.8 from npm) with the two-race season: on screen and printed (emulated, `beforeprint` dispatched) the rows are uniform, the one-week *taper* is set horizontally and the two-week recovery band shows *rec.* in print, as in the PDF; back to the screen fit after printing; no console errors; both landing pages' example sheets. Not verified: a real printer's print dialog (Chrome's `window.print()` cannot run headless), Safari and Firefox.

### T-33 Required fields are marked — done (merged in #40)
*Owner, S12:* on the generator page it is not immediately clear which fields are mandatory. A field that must be filled in now carries an asterisk after its label, and a line at the top of the form says what it means, in both languages. The asterisk is drawn by CSS from the `required` attribute (`.field:has(> :required)`), which the page already sets by the level (D-054, D-055), so it is always current: with the level open or "new to running" the race's date and distance and the long run; with "I train regularly" also the easy run and the recent race. A week's change now requires its week (the generator already did: `overrides[n].week: missing`). Screen readers keep hearing "required" from the attribute, not the asterisk. Checked in headless Chrome, both languages: the marked labels for each level; a phone width. `tests/test_site.py` pins the required controls and the note. Not verified: Safari, Firefox.

### T-34 Marathon pace is not called a goal pace — done (merged in #41)
*Owner, S12:* the form said "Marathon pace is the place for a goal pace", calling marathon pace what is meant as a goal pace. *Coach and engineer:* the field really is marathon pace: the plan uses it only for marathon-pace work (MP repeats and MP km in long runs), which only a marathon's specific block has (TRAINING_MODEL §4); a 10 km or half plan never uses it, so a goal pace for those races entered there would change nothing on the sheet. Renaming it *goal pace* would invite exactly that. So the misleading sentence is gone, and the field says what it is for: "Only training for a marathon uses it. Your goal marathon pace goes here." (both languages); the README's field table says "goal marathon pace" as the landing pages already did. No change to the season file (`mp`) or the plan. Checked: the paces fold in both languages in headless Chrome; tests.

### T-35 The S12 coach review — in review
*Owner, S12:* an experienced coach's review of five generated plans; the owner agreed to the proposals (D-057) and asked for a note that easy runs are a flexible base (D-058). Built: fewer interval reps in a week too small for 5 × 3′ (`sessions.capped_interval_session`); a beginner's deload with a 75 % long run and shorter easy runs; 2 km long-run steps in a beginner's race-specific block from 10 km; no F or H in a run under 2 km (`beginner`); MP in the legend only when used (`export`); the easy-run note in the footer, README, landing pages and TRAINING_MODEL §8. W-4 stays a warning (owner).

Checked: tests (new ones for each rule, each failing without it), ruff, mypy; both reference seasons build the same `plan.json` except the footer sentence (snapshots regenerated, diff reviewed); the five review seasons rebuilt and compared with the owner's files: intermediate I 5 × 3′ → 3 × 3′ and no W-7, no MP in its legend; beginner half deloads 15/18/21/24/27/28 → 11/14/16/19/22/23 km and a 16 km peak; beginner 10 km deloads 10/12/12 → 7/9/9 km; total beginner's week 6 strides instead of H 6 × 30″; advanced only the footer. Sheets inspected: 2026 and the beginner half.

*Independent review (a separate agent that had not seen the work):* its findings were taken: the taper ceiling was dropped (it cut intensity where the guidance keeps it, and the intermediate plan's taper is already 73 % of its real peak week; D-057); the 2 km step's citation corrected against Higdon's schedules; the footer note says "(not in the taper)"; tests for the step's clamp at the cap and the deload's floor; stale comments and decision cross-references; Czech wording. Its other findings are follow-ups (below).

### T-36 Coaching refinements — in review
*Owner, S13:* refinements for all three levels after reading five generated plans (D-059–D-067). Built: no easy pace past 7:00/km; marathon easy-run growth, MP in every specific long run, repeats up to 4 × 3 km; hilly footer cue; W-4 advice; T 4 × 1 km before shorter races; a beginner's half to 18 km; 2-run and total-beginner intensity. The five profiles are snapshot tests. `plan.json` stays at 6.

*Open:* the 73 km marathon peak against the expected 80–85, and MP twice a week (D-060).

### T-37 Load distribution — in review
*Owner, S14* (D-068–D-074): easy runs grow while the long run dominates; total-beginner steps; a gentler bridge; 7 days every week; plan-wide advice for frequent warnings; *base* labels; a taper halves the grown easy run (D-074). Stacked on T-36.

*Open:* the intermediate plan (3 runs) still has W-4 in 10 of 19 weeks, as its inputs give; beginners with 2 runs still have weeks without a separate easy run.

### T-38 Maintenance plan — in review
*Owner, S15:* a plan without a race, with gentle progression, 2–6 runs for everyone and a note to take it lightly (D-075–D-078). Built: `[load] maintenance`; `ttg/maintenance.py`; overrides moved to `ttg/overrides.py` so both kinds of plan share them; the web form in both languages and the two reference pages.

Checked: tests (`tests/test_maintenance.py`), ruff, mypy; the reference seasons and the five profiles build an unchanged `plan.json`; sheets inspected (trained and beginner); the generator page tried in Chrome with a local Pyodide, both languages. Own review only.

*Follow-up:* `expand.py` still holds both race planners; splitting them as maintenance is split would make it easier to read. *Done in T-39.*

### T-39 Refactoring — in review
*Owner, S16:* a senior engineer's pass over the Python core; no change in behaviour. The code was in good shape, so this fixes its structural problems rather than rewriting it.

- **`expand.py` split** (T-38's follow-up): `expand` keeps the pipeline (pick the expander, merge the warnings) and an `Expander` Protocol for the three kinds of plan; a trained runner's weeks are in `race_plan` (`RaceExpander`), a beginner's in `beginner_plan` (`BeginnerExpander`, still a subclass: it overrides six hooks; composition would be a larger change for nothing on the sheet).
- **One place per rule:** the plan's first Monday and a plan of whole weeks (`calendar.plan_start`, `Calendar.of_weeks`; were in three places); a reduced week's easy runs (`sessions.reduced_easy_runs`; four places); the loading long run's bookkeeping (`_Progress.record_loading_long_run`; copied in both race expanders).
- **No derived data stored:** `Week.long_run_km` is a property of `Week.long_run`; `counted_long_run_km` moved from `overrides` to the model.
- **Dependencies and magic numbers:** `round_km`, the sheet-wide whole-km rule (D-025), moved from `sessions` to the model, so `long_run`, `overrides`, `checks` and `export` no longer import the session catalogue for it; `Pace.km_per_minute` and `Pace.minutes_for` replace a second `SECONDS_PER_MINUTE` in `export` and raw 60s in `beginner`.

Checked: tests (604, new ones for the new helpers), ruff, mypy; the `plan.json` of 176 season variants identical before and after (both reference seasons, the five profiles, and each with every runs-per-week, the other level, maintenance of 6/12/30 weeks, a beginner without a race, overrides, two other paces, on two dates); both reference PDFs build, the 2026 sheet inspected. Not touched: the site's JavaScript (reviewed, clean), the template, the season file, `plan.json`.

### T-40 Site wording and fact check — in review
*Owner, S16:* drop "You need your race dates, one recent race time and how far you run now" (it can put off someone just starting); call the race result a running result, which may be left empty; fact-check the whole site against the code.

Changed, both languages (the README where it said the same): the sentence is gone; the result is "a recent running result" (on the form "Your last running result"), a race or a timed run, and the form says plainly that leaving it empty gives the gentle plan and only "I train regularly" needs it (checked with `web.generate`). Claims that were not true: the easy runs "stay the same all season" / "printed equal" (they grow, D-059, D-068); a beginner gets "no warnings" (W-12) and "strides and short hills only" (also fartlek); a complete beginner's intensity starts two weeks later (D-065) and has no faster run in a maintenance plan; "two rules printed on every sheet" (a beginner's and a maintenance sheet have others); a B race's taper is not shorter up to 10 km; "the long run never goes above its limit" (an override or a long start can, W-5); the shortening order missed the recovery's last week; W-1 also covers races in one week and a tune-up in a recovery; W-3 compares building weeks only; W-12 covers ultras; the plan starts today on a Monday; "Regular: all the same length"; an unnamed goal is named by its distance; "for experienced runners" (there is a beginner mode). Advice corrected: a 5 km test run "as fast as you comfortably can" gives paces slower than the runner's fitness, since the formula treats the time as a race; now "as fast as you can hold to the end". The loading message said about 10 MB; Pyodide 314.0.8 is about 6.5 MB gzipped and 13.5 MB unpacked (npm package), so it says "several MB". Added F to the sheet's codes, GOAL to RACE, and the maintenance plan's default title.

Checked against the code: the example paces (3:30:02 → 5:37, 4:40, 4:18, 4:59), phase lengths and caps, the example season (two C races and a marathon), the 2026 threshold anecdote (TRAINING_MODEL §2), the beginner and maintenance rules, the warning thresholds, the form's behaviour with an empty result. Tests, HTML and JSON blocks parse; pages viewed in headless Chrome. Not verified: jsDelivr's actual compression of the Pyodide files (not reachable from the sandbox), offline use after the first load (the page no longer promises it).

### T-41 AI disclosure; "Training table" instead of "generator" — in review
*Owner, S16:* say honestly, briefly and without making it sound like AI slop, that AI was used heavily for the project and for the 2026 plan it grew from, and what the author's own part is (the colouring-in sheet from his own running, checking and pushing back on AI suggestions); in the README too, and in a footer on the form's pages. Then: drop "generator", which sounds like generative AI.

Built: the note ("This project was made with a lot of help from AI, …") in the footer of all four pages, both languages, and in the README's introduction; the form's pages gain the landing pages' footer, hidden in print (`no-print`) so it never lands on the sheet. "It began as one runner's hand-made plan" is dropped. The site is called *Training table* / *Tréninková tabulka*; the browser page is "the online form", the command line `ttg`. Unchanged, so no link breaks: the paths (`/generator/`), the repository's name, file names and code identifiers; internal docs (PLAN, DECISIONS) keep "generator page" as history.

Checked: tests, HTML and JSON blocks parse, no visible "generator" left on the site; the footers viewed in headless Chrome, and the form page's footer is hidden under print media.

### T-42 Goal times, ultra rules, advanced option, disclaimer — in review
D-081 to D-084. Reference and profile plans are unchanged apart from `schema_version` 7 and the empty `pace_stages`. Numbers marked [default] await the owner's review.

### Later (not scheduled)
- **Threshold volume in small weeks** (S12 review): T grows to 40′ whatever the week, while I is held to 8 % of it; check Daniels' T limit per session (said to be about 10 % of the week) in the book, then decide (D-057).
- **A deload just before a taper** (S12 review): the taper week can be no lighter than the deload before it (a 5-run half: 52 then 53 km).
- **A beginner's legend lists F and H** even when a plan with 1 km runs never uses them; and the footer's "T and MP by a race or test" also shows on sheets without MP (S12 review, nits).
- **T-12** Elevation for mountain ultras (Q-5). *Evaluated in S7; parked by the owner (Q-7).* The race-type gap it found is covered by T-15 (`hilly`).

#### T-12 evaluation (S7)
The ticket is a title only: no requirement and no done-criterion. *Owner, S7:* keep it parked (Q-7); Q-8 became T-15.

- **The real gap is not elevation on the sheet but the race type.** The type comes from the distance alone (`RaceType.of`), so a 30 km mountain race with 2,000 m+ is a *marathon*: MP repeats, MP long runs, a 32 km cap. That is the wrong training for it. The 2026 ultra (101 km, about 5,300 m+) worked only because any distance above a marathon is an *ultra*.
- **Coach:** for mountain races the specific stimulus is the elevation change per km of the race, not the weekly total; Koop matches the race's gain and loss per mile across the weekly training and finds no dose-response in total vertical (CTS, trainright.com). Hill repeats are already in the ultra rotation (D-023).
- **Smallest useful design** (if it is ever scheduled):
  1. One optional input, `[[race]] elevation_gain_m` (default 0; a new field needs a decision, CLAUDE.md §3).
  2. The race type uses ITRA's km-effort, km + gain / 100 (itra.run), or only replaces MP work (Q-8).
  3. Long runs of the race-specific block print a climbing target at the race's density, `30 km (1600 m+)`, like `28 km (10 MP)` (D-018). No new column and no weekly elevation gauge: the sheet has no room, and the runner plans the route.
  4. `plan.json`: an additive `long.climb_m`, the next `schema_version`.
- **Out of scope:** descent, time-on-feet long runs, per-session elevation, weekly totals.
- **Cost:** about one session (spec, model, expand, export, tests). Check that the LR column (27 mm) fits `32 km (1700 m+)`. `seasons/2026.toml` can stay without elevation so the golden test is untouched.
- **Recommendation:** park it until a season has a mountain race; then do points 1–3.

### T-43 `hilly` on C races — in review
D-085. The parser no longer rejects it; it labels the race and adds the hilly rule line.

### T-44 Explain how C races fit the long-run build — in review
D-086. Text only, in `site/index.html` and `site/cs/index.html`.

### T-45 Stepped long-run build cap — done
D-087. `long_run.stepped_build_cap`, counter in `race_plan._Progress`; tests in `tests/test_expand.py`; docs in TRAINING_MODEL §6 and README.

### T-46 Clean print from the browser — done
D-088. `generator.css` (`@page` margin 0, body padding in print), the hint on both generator pages.

### T-47 Paste a season file into the generator page — done
D-089. `spec.parse_season_text`, `web.generate_from_text` / `generate_text_json`, worker request `generateText`, the box on both generator pages; tests in `tests/test_web.py`.
### T-48 Given paces are the current fitness; progress switch — in review
D-090. `progression.py` (rewritten around `_Fitness`), `Paces.progress`, W-17, the checkbox on both generator pages, docs on both landing pages, README and TRAINING_MODEL; tests in `tests/test_goal_ultra_advanced.py` and `tests/test_web.py`.

### T-49 Site: how the long run grows — in review
D-087 on both landing pages: build limit, the step after four weeks, the specific block's full cap, with a table (EN and CS). The other behaviour of this session (goal paces, `progress`, W-16/W-17, C races, ultras, the paste box, the print hint) was documented with its own ticket.

### T-50 Goal times on hilly races — done
D-091. `spec._check_goal_times`; wording in README and both landing pages (the Czech page also still said a given pace "stays"; fixed).
### T-51 Page tests in a real browser — done
D-092. `tests/test_page.py`, `playwright` in the dev extras, a CI step for the browser.

### T-52 Site proofreading (EN and CS) — in review
Fixes from a read-through of the four pages: the Czech "common changes" still offered `mp`, not `goal_time`; stale "flat races" hints on both forms (D-091); "dosáhnou se" and other wording; the paces-current section now mentions that `goal_time` moves them; "loading" and "building" weeks unified. The structure suggestions (page navigation, splitting the field list) are not done: they wait for the owner.

### T-53 Site structure (EN and CS) — in review
Owner agreed to the review's suggestions, 19 Dec 2026. The field reference is three folds, not one; the behaviour rules (priority and C races, hilly, easy runs, beginner, maintenance, advanced, goal times and paces) moved out of the field entries into a bulleted fold "How the plan is built", which the entries link to; an "On this page" line on both landing pages; links to folds open them (`site/folds.js`); both forms start with a link to the paste box; one line on VDOT; "The plans are an outline". Tests in `tests/test_page.py`. Stacked on T-52 (PR #61). Not done here: translating the plan's own messages and labels (T-54).

### T-54 Czech sheet (`[sheet] language`) — in review
D-093, part 1 of 3: `texts.py`, the field, `plan.labels`, the form select on both pages, docs. Parts 2 (warnings) and 3 (errors) follow.

### T-55 Czech warnings — in review
D-093 part 2: warnings as catalogue messages in English and Czech, catalogue tests, pages updated. Part 3 (errors) follows.

### T-56 Levels and the advanced level — in review
D-094: level choice on both forms, second quality run (QR2), easy-run cap 12 km, docs (README, both landing pages, TRAINING_MODEL), tests incl. a page test. Part 3 of D-093 (error messages in Czech) is next.

### T-57 Czech error messages — in review
D-093 part 3: all season-file and form errors as catalogue messages in English and Czech, rendered in the language of `[sheet]`; page, command line and tests. Completes the Czech translation of the tool.
