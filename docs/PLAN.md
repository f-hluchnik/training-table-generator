# Plan

## 1. Goal

Automate building a printable training-table outline like `docs/reference/2026-marathon-training.pdf` from a handful of inputs. The tool is a plan compiler, not a coach (D-001). The runner prints the sheet, colours it by hand during the season (D-007), and adapts it to life with the rules printed on it (D-008).

## 2. Requirements (owner, 13 Nov 2026)

- **R-1** One A4 landscape page per plan, laid out as in the reference (§5). Plans above about 40 weeks continue on a second page, so the cells stay large enough to colour (D-028).
- **R-2** Inputs: any number of races on any dates; plan start as a date or as a number of weeks; paces with defaults and overrides; starting load (D-004, D-005).
- **R-3** The plan is an outline: weekly planned km is an approximation; a week is a success at ≥ 80 % (D-006).
- **R-4** Unrealistic or risky input gives warnings, never a refusal (D-001).
- **R-5** "Just the right amount of simple": few required inputs, everything else defaulted and overridable.
- **R-6** A command-line tool, with a landing page (D-051) and a page that runs the same generator in the browser (D-052; D-002 and D-036 had ruled a website out).

**Non-goals:** recording or analysing actual runs, adapting the plan to past performance, assigning sessions to days, multi-sport training.

## 3. Architecture

```
seasons/2026.toml ──spec──▶ Season ──layout──▶ phases ──expand (+ checks)──▶ Plan with warnings
                                                                                  │
                                                                       plan.json ◀┘──render (Typst)──▶ plan.pdf
```

The generator page (D-052) runs the same pipeline in the browser under Pyodide, from a form instead of a file, and draws `plan.json` itself. The build runs in a Web Worker with a timeout, the page limits a plan to 104 weeks (`web.MAX_WEEKS`; the core has no limit) and a Content-Security-Policy applies (D-053):

```
form ──web (types the texts, then spec ──▶ expand ──▶ export)──▶ plan.json ──site/sheet-render.js──▶ the sheet on the page, printed by the browser
```

Modules of the package `ttg`. Everything marked *pure* follows D-013.

| Module | Responsibility | Pure |
|---|---|---|
| `model` | immutable dataclasses: `Season`, `Race`, `Paces`, `Phase`, `Week`, `Session`, `Plan` | yes |
| `paces` | `Pace` type; defaults from a race result (D-015); overrides | yes |
| `calendar` | Monday-based weeks, week ↔ date, month of a week (the month containing its Thursday) | yes |
| `layout` | backward phase layout, compression, layout warnings (`TRAINING_MODEL.md` §5) | yes |
| `sessions` | session catalogue, progressions, km estimate (§1, §3, §4) | yes |
| `long_run` | long-run growth, caps, deload, taper and restart (§4, §6) | yes |
| `expand` | season → plan: picks the expander for the kind of plan (`Expander`), collects every warning (D-037) | yes |
| `race_plan` | a trained runner's phase rules → weeks (D-030) | yes |
| `beginner_plan` | a beginner's weeks: `race_plan` with the rules of `beginner` (D-054) | yes |
| `beginner` | the beginner's rules and numbers (`TRAINING_MODEL.md` §11) | yes |
| `maintenance` | a plan without a race: its weeks (D-075) | yes |
| `overrides` | applies `[overrides]` to the expanded weeks (D-030) | yes |
| `easy_runs` | a trained runner's easy runs from week to week (D-059, D-068) | yes |
| `checks` | warnings W-3 to W-13 (§7); W-1 and W-2 come from the layout and the expansion | yes |
| `export` | `Plan` → JSON-ready dict including display strings (D-012) | yes |
| `spec` | read and validate `season.toml` → `Season` (errors for invalid input) | no |
| `render` | write `plan.json`, call Typst with the template `src/ttg/plan.typ` (D-035) | no |
| `cli` | `ttg build SEASON.toml [-o DIR]` → `plan.json`, `plan.pdf`; warnings on stderr | no |
| `web` | the generator page's entry point (D-052): the form's texts → season tree → `plan.json` and the season file text; imports no Typst | yes |

**Errors vs warnings:** invalid input (unparsable date, start after the last race, negative km) is an error and nothing is built. Questionable input is a warning, and the plan is still built.

**Dependencies:** `typst` from PyPI (pinned; the Typst compiler bundled, no separate install). For development: `pytest`, and `ruff` and `mypy`, pinned, which CI runs (D-040), and `playwright`, pinned, for the page tests in a headless Chromium (D-092; `playwright install chromium` once). Nothing else. Python ≥ 3.11, in a virtual environment (D-011).

## 4. Data contracts

### season.toml (input, D-011, D-025)

Required: at least one race, a race result as the pace anchor, and the starting load. A beginner needs only the starting load (D-054); a maintenance plan has no race (D-075). Everything else is optional. Unknown fields are errors.

Minimal example:

```toml
start = 2027-05-03            # or: weeks = 20  (neither → next Monday)

[[race]]
name = "Prague Marathon"
date = 2027-10-10
distance_km = 42.195          # priority = "A" by default

[paces]
race_result = { distance_km = 42.195, time = "3:30:02" }

[load]
easy_run_km = 12
long_run_km = 15
```

All fields:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `start` | date | — | Week 1 is the Monday-based week containing it. At most one of `start` and `weeks`; neither → the next Monday, today if it is a Monday (D-004, D-029). |
| `weeks` | integer ≥ 1 | — | Plan length: the plan ends with the week of the last race day and has this many weeks. In a maintenance plan: the length, default 12, allowed with `start` (D-075). |
| `[sheet] title` | text | `"training plan"`; maintenance `"maintenance plan"` | Title printed on the sheet. |
| `[sheet] rules` | list of texts | TRAINING_MODEL §8 | "Life happens" rules in the footer (D-008). |
| `[[race]] name` | text | required | Unique. |
| `[[race]] date` | date | required | First race day; its week is the race week (D-029). |
| `[[race]] end` | date ≥ `date` | — | Last day of a multi-day race. |
| `[[race]] distance_km` | number > 0 | required | Decides the race type (TRAINING_MODEL §5). |
| `[[race]] priority` | `"A"`, `"B"`, `"C"` | `"A"` | D-017. |
| `[[race]] taper_weeks` | integer ≥ 1 | by distance | Includes the race week (D-009). Not for C races. |
| `[[race]] specific_weeks` | integer ≥ 0 | by distance | Race-specific block. Not for C races. |
| `[[race]] recovery_weeks` | integer ≥ 0 | by distance | Recovery after the race. Not for C races. |
| `[[race]] goal` | `true`, `false` | `false` | A distance by a date, not an event: printed `GOAL 10 km` (D-054). |
| `[[race]] hilly` | `true`, `false` | `false` | Climbs, not a steady pace, decide the effort; the race-specific block leans into hill repeats (D-041). On a C race it only labels it (D-085). |
| `[paces] race_result` | `{ distance_km, time }` | required, except for a beginner | Anchor for the default paces (D-015); `time` is `"h:mm:ss"` or `"m:ss"`. A beginner may leave out `[paces]` altogether (D-054). |
| `[paces] easy`, `mp`, `threshold`, `interval` | `"m:ss"` per km | derived | Overrides (D-005). |
| `[load] beginner` | `true`, `false` | `false` | The beginner's rules, TRAINING_MODEL §11 (D-054). |
| `[load] maintenance` | `true`, `false` | `false` | A plan without a race, TRAINING_MODEL §12 (D-075). |
| `[load] easy_run_km` | integer ≥ 1 | required; a beginner: ¾ of `long_run_km` | Length of an easy run (D-022). |
| `[load] long_run_km` | integer ≥ 1 | required | Long run of the first week. |
| `[load] grow_easy_runs` | `true`, `false` | `false` | The easy runs may grow, in any plan (D-079); by default only the long run does. |
| `[load] runs_per_week` | integer 3–6; a beginner 2–4; maintenance 2–6 | 4; a beginner 3 | D-016, D-054, D-075. |
| `[overrides] N` | table | — | Changes to week N (D-012); fields below. |
| `… easy` | `"regular"`, `"reduced"` | computed | Easy-run pattern (D-022). |
| `… quality` | table, see below | computed | The quality session. |
| `… long_run_km` | integer ≥ 0 | computed | 0 = no long run. |
| `… note` | text | computed | Replaces the last column (planned km or *taper*, *race*, …). |

A quality session is `{ type, reps, minutes | km }`. `type` is `"H"`, `"I"`, `"T"` or `"MP"` with `reps` and exactly one of `minutes` or `km` per repetition; `"S"` (strides) and `"none"` take no other field. Examples:

```toml
[overrides]
1  = { easy = "reduced" }
13 = { quality = { type = "H", reps = 10, minutes = 1 } }
20 = { quality = { type = "MP", reps = 3, km = 3 }, note = "check" }
```

**Errors** (nothing is built; the message names the field, e.g. `race[2].date: …`): unknown field, wrong type, value out of range, missing required field, `start` together with `weeks` (except in a maintenance plan), a race in a maintenance plan, a race ending before `start`, duplicate race names, `end` before `date`, a phase length on a C race, a race before week 1 when the start comes from `weeks` or defaults to next Monday (checked when the calendar is built, `ttg.calendar`), an override for a week past the end of the plan (`overrides.N`, checked by `ttg.overrides`), an override that would replace a race in its cell (D-038).

An override changes only its own week; the progressions of the following weeks ignore it (D-030).

The 2026 reference and the test season are in `seasons/`.

### plan.json (contract between expand and render, D-012, D-027)

Everything the sheet shows, computed in Python, including the display strings. The template only lays it out. A hand-made sample of 2026 weeks 1–4 is `tests/fixtures/sample-plan-2026-weeks-1-4.json`.

```json
{
  "schema_version": 6,
  "title": "marathon training plan",
  "paces": [{"code": "I", "pace": "4:15 + 2′ jog", "label": "hard"}, ...],
  "gauge": {"boxes": 80, "label_every_km": 10},
  "weeks": [{
    "number": 23,
    "days": [{"date": "2026-10-05", "text": "5", "race": false}, ..., {"date": "2026-10-10", "text": "10", "race": true}, {"date": "2026-10-11", "text": "11", "race": false}],
    "month": "oct",
    "kind": "race",
    "phase": 6,
    "phase_label": "taper",
    "phase_short": "tap.",
    "easy": {"km": [12, 6], "text": "12+6"},
    "quality": {"type": "none", "km": 0, "text": "–"},
    "long": {"km": 0, "mp_km": 0, "text": "RACE 42 km"},
    "planned_km": 18, "note": "race"
  }, ...],
  "footer": {
    "races": [{"dates": "28–29 aug", "name": "Beskydská sedmička", "details": "B"}, {"dates": "10 oct", "name": "Běhej Lesy Lednice", "details": "A"}],
    "rules": ["Short on time: …", "Tired or ill: …"],
    "success": "A week counts as fully done at 80 % of its planned km."
  },
  "warnings": [{"code": "W-4", "week": 14, "message": "…"}]
}
```

| Field | Meaning |
|---|---|
| `paces` | The pace legend, in print order; `pace` and `label` may be empty. |
| `gauge.boxes` | The highest planned week rounded up to the next `label_every_km`; one box per km (D-019). |
| `weeks[].days` | Always 7 entries, Monday to Sunday, in the last week too (D-071); `text` is the printed day of the month; `race` marks a race day (printed bold). |
| `weeks[].month` | The month containing the week's Thursday. |
| `weeks[].kind` | `build`, `deload`, `specific`, `bridge` (the first week after a recovery block, D-050), `taper`, `race`, `recovery`. |
| `weeks[].phase` | The phase's number on the sheet, from 1; the phase column groups by it (D-037). |
| `weeks[].phase_short` | The short form of `phase_label` (*base*, *bld.*, *spec.*, *tap.*, *rec.*, *10k*, *half*, *42k*, *ult.*, *mnt.*), shown when the band is too short for the word at a readable size (D-044). |
| `weeks[].phase_label` | The phase column text (D-026): *build* (*base* in a long block's earlier weeks, D-073), *taper*, *recovery*, and for a race-specific block the race type, or *specific* when the race is not that distance (D-042); *maintain* for a maintenance plan (D-075). |
| `weeks[].quality.type` | As in the season file: `H`, `I`, `T`, `MP`, `S`, `none`; or `race` for a C race up to 10 km, which replaces the quality run (D-017, D-030). |
| `weeks[].quality.km` | The estimate of `TRAINING_MODEL.md` §3; a C race counts its distance (D-030). |
| `weeks[].long.km` | The long run. A race replaces it in its race week, or a C race from the half marathon up; an A or B race counts 0, a C race its distance (D-030). |
| `footer.races` | Every race, in date order, printed under the pace legend as `28–29 aug: Beskydská sedmička (B)`; empty in a maintenance plan: `dates`, `name`, and `details`, the priority and `hilly` if marked (D-030, D-041, D-047). |
| `footer.pace_stages` | Empty unless a race has a `goal_time`; else `{weeks, text}` per stage, printed `wk 1–11: MP 4:59, T 4:40, I 4:18`, and the legend's moving paces read `4:59 → 4:44` (D-083; `schema_version` 7). |
| `weeks[].note` | The text of the last column: the planned km in build, deload and specific weeks; *taper*, *race* or *recovery* otherwise; or the override's `note` (D-030). |
| `warnings` | Not printed on the sheet; `week` may be `null`. |

All km are whole numbers. Month cells span the consecutive weeks of one month, phase cells those of one `phase`; a span continued on the next page is labelled again there (D-037). This grouping is layout, not logic, and so is fitting a band's label to its length: a label shrinks to fit its band, and below 5 pt a phase band shows `phase_short` (D-044).

## 5. The sheet (R-1)

Column order as in the reference:

1. Month (rotated, spanning its weeks)
2. Week number
3. Mon–Sun day numbers: the colouring cells; race days bold; the race week shows all seven days
4. Gauge (D-019)
5. Phase (rotated, spanning its weeks)
6. ER
7. QR
8. LR
9. Planned km (grey) or a note (e.g. *taper*, *race*)

Below the table:
- the pace legend, one entry per session code in the table: the code bold, its pace roman, its description italic, a thin rule between entries (e.g. **ER**: 5:30 *easy* | **S**: 6 km + 6×20″ *fast, relaxed strides* | **H**: *hard uphill effort, jog down* | **I**: 4:15 + 2′ jog *hard* …; D-034, D-047)
- the races, the date first: **28–29 aug**: Beskydská sedmička *(B)* | **10 oct**: Běhej Lesy Lednice *(A)* (D-047)
- the life-happens rules and the 80 % rule (D-008, D-006); the gauge has no 80 % marker (D-045)

No colour legend: the sheet is black and white, and the colours the runner uses are his own (D-032).

Typography (D-048): the whole table in a monospace face, so letters and figures line up; the title and the footer's words in a serif, the footer's codes, paces and dates in the table's monospace. Line weights follow D-024 with the values of D-048. A band label is set rotated or horizontal, whichever gives it the larger size. The table's text shrinks with the rows of long plans, from 8 pt to 7 pt at the smallest rows (D-049).

## 6. Acceptance (D-020)

- `seasons/2026.toml` reproduces the reference table week for week (with its overrides). Differences that are intentional (D-018 notation) are listed in the test.
- `seasons/test-2027.toml` is reviewed by the owner once and then frozen as a snapshot.
- Unit tests for paces, calendar, layout (including close races and short plans), progressions and checks.
- The PDF for both seasons builds, and a page image is inspected after renderer changes.

## 7. Later

- Elevation for mountain ultras (Q-5).
- Localisation of the sheet labels (Czech), if wanted.
