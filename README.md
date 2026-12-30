# Training table

`ttg` is a command-line plan compiler for runners. You describe a season in a short text file: your races, when the plan starts, a recent running result and what you run now. From that it builds a printable A4 landscape training table (PDF), one row per week, in the style of [`docs/reference/2026-marathon-training.pdf`](docs/reference/2026-marathon-training.pdf).

There is also an online form that makes the same sheet in the browser, with no install ([`site/generator/`](site/generator/), on the project's GitHub Pages; see [Development](#development)). The rest of this README is about the command-line tool, which makes the PDF.

The table is an **outline, not a prescription**. You print it, put it on the wall, colour a cell after each run and adapt the plan to life as you go. The tool automates the tedious, error-prone parts: dates, phases, session progressions, km arithmetic and layout. It never refuses a plan. If something looks risky (races too close together, a plan too short, a long run too big), it still builds the plan and prints a warning.

This project was made with a lot of help from AI, as was the 2026 training plan it grew from. The idea of a sheet you colour in comes from the author's own running, and he checked the AI's suggestions along the way, pushing back where they did not fit.

## Contents

- [The sheet](#the-sheet)
- [Set-up](#set-up)
- [Making your plan](#making-your-plan)
- [The season file](#the-season-file)
- [How the plan is built](#how-the-plan-is-built)
- [Warnings](#warnings)
- [How it works inside](#how-it-works-inside)
- [Development](#development)

## The sheet

One row per week, with these columns. Rows get shorter in long plans and the table's text shrinks a little with them (from 8 to 7 pt at about 40 weeks); plans longer than that continue on a second page.

| Column | Shows |
|---|---|
| Month | The month a week belongs to (the month of its Thursday), spanning its weeks. |
| Week | The week number, from 1. |
| Mon–Sun | The day of the month: **one cell per day to colour after each run.** Race days are bold; the last week shows all seven days, also those after the race. |
| Gauge | One narrow box per km, labelled every 10 km. At the end of the week, colour as many boxes as km you ran. **A week counts as fully done at 80 % of its planned km.** |
| Phase | Where you are in the season: *base* and *build* (a general block longer than 8 weeks is *base* but for its last 8), the race-specific block (*10 km*, *half*, *marathon*, *ultra*, or *specific* for a race of another distance, e.g. 30 km), *taper*, *recovery*. A label shrinks to fit a short band; a band too short for the word, such as a one-week recovery, shows a short form, set horizontally: *base*, *bld.*, *spec.*, *tap.*, *rec.*, *10k*, *half*, *42k*, *ult.* |
| ER | The easy runs, km each: `12+12`, or `12+6` in a lighter week. |
| QR | The quality run (codes below). |
| QR2 | An advanced plan with 5 or more runs a week: the second quality run. |
| LR | The long run: `24 km`, or `28 km (10 MP)` with the last 10 km at marathon pace. |
| (last) | In grey: the week's planned km, or *taper*, *race*, *recovery*, or your own note. |

Session codes:

| Code | Meaning |
|---|---|
| `H: 6×1′` | Hill repeats: 6 × 1 minute hard uphill effort, jog down. By effort, no pace. |
| `I: 5×3′` | Intervals: 5 × 3 minutes at interval pace, 2′ jog between. |
| `T: 3×8′`, `T: 6×1 km` | Threshold: repeats at threshold pace, 2′ jog between. |
| `MP: 3×3 km` | Marathon-pace repeats, 2′ jog between. |
| `S` | An easy run of half the easy-run length with 6 × 20″ fast, relaxed strides (4 × 20″ for a total beginner). |
| `RACE 21 km` | A race in place of the session. |
| `–` | No session. |

The planned km assume a 10′ warm-up and a 10′ cool-down around every quality run. Below the table, the sheet prints the pace legend (e.g. **ER**: 5:37 *easy* | … | **I**: 4:18 + 2′ jog *hard*, the description in italic; MP only when the plan has marathon-pace work), the races, date first (**10 oct**: Marathon (A)), the "life happens" rules (*Short on time: drop an easy run → intensity → long run. Tired or ill: drop intensity first.*), two notes (*Easy runs are the base: split them as you like, or run a little more if it stays truly easy (not in the taper). Consistency counts most. Re-check paces after A races and every 2–3 months: easy by heart rate, T and MP by a race or test.*) and the success rule (*A week counts as fully done at 80 % of its planned km.*)

The sheet is black and white, and the colours are yours. The reference season used green for easy, yellow for quality and blue for long runs, with a red triangle in a corner for an unexpected event (illness, a trip). The week's km boxes were green at 80 % of the planned km or more, yellow from 50 %, red below.

## Set-up

You need **Git**, **Python 3.11 or newer** (check with `python3 --version`) and a terminal. Nothing else: the Typst compiler that draws the PDF, and its fonts, come with the Python package `typst`.

1. **Get the code:**

   ```sh
   git clone https://github.com/f-hluchnik/training-table-generator.git
   cd training-table-generator
   ```

2. **Create a virtual environment** (a private folder for this project's packages, so nothing is installed system-wide):

   ```sh
   python3 -m venv .venv
   ```

3. **Activate it.** Do this in every new terminal before using the tool. Afterwards the prompt starts with `(.venv)`.

   ```sh
   . .venv/bin/activate          # macOS and Linux
   .venv\Scripts\activate        # Windows (PowerShell or cmd)
   ```

4. **Install the tool** (with the test tools):

   ```sh
   pip install -e '.[dev]'       # on Windows cmd, use " instead of '
   ```

5. **Check that it works:** `ttg --version` prints the version, and `pytest` should pass every test (about 330, a few seconds).

Only the macOS/Linux commands have been run by the author; the Windows lines are the standard equivalents.

**Problems.** If you get `python3: command not found` or a version below 3.11, install a current Python from [python.org](https://www.python.org/downloads/) and use its `python3` (on Windows, `py -3`) in step 2. If you get `ttg: command not found`, the virtual environment is not active (step 3). To update later, run `git pull`, and if `pip` complains, repeat step 4.

## Making your plan

1. **Write a season file.** The smallest useful one:

   ```toml
   start = 2027-05-03            # or: weeks = 20   (neither: the plan starts next Monday)

   [[race]]
   name = "Prague Marathon"
   date = 2027-10-10
   distance_km = 42.195

   [paces]
   race_result = { distance_km = 42.195, time = "3:30:02" }   # a recent race or full-effort timed run; all paces derive from it

   [load]
   easy_run_km = 12              # the length of one easy run
   long_run_km = 15              # the long run of the first week
   ```

   Two complete examples are in [`seasons/`](seasons/). [`test-2027.toml`](seasons/test-2027.toml) has two tune-up races and a marathon, with everything else defaulted. [`2026.toml`](seasons/2026.toml) is the reference season, with overrides.

2. **Build it:**

   ```sh
   ttg build seasons/my-season.toml                # writes seasons/out/my-season/plan.pdf and plan.json
   ttg build seasons/my-season.toml -o my-plan/    # or into a folder of your choice
   ```

   By default the output goes into `out/<season file name>/` **next to the season file**, so it lands in the same place whichever folder you run `ttg` from. `out/` folders are ignored by Git.

3. **Print `plan.pdf` on A4, landscape, at 100 % scale** (not "fit to page"), so the cells keep their size for colouring.

**Warnings** about the plan are printed in the terminal as, e.g., `warning W-4 (week 13): …` (see [Warnings](#warnings)). They don't stop the build. **An invalid season file** prints the field at fault, e.g. `ttg: error: my-season.toml: race[1].date: expected a date like 2026-05-04 (without quotes), got "2027-10-10"`. In that case nothing is written and the exit code is 1. `plan.json` holds the same plan as data; you don't need it for printing.

To change the plan, edit the season file and build again. Never edit the output: rebuilding always starts from the season file.

## The season file

The season file is a [TOML](https://toml.io) file. Required: at least one race (none for a [maintenance plan](#maintenance-plan)), a race result and the load. Everything else is optional. A misspelled or unknown field is an error, so a typo can't be silently ignored.

| Field | Value | Default | Meaning |
|---|---|---|---|
| `start` | date | – | Week 1 is the Monday–Sunday week containing this date. |
| `weeks` | whole number ≥ 1 | – | Alternatively, the plan's length; it ends with the week of the last race. Give `start` or `weeks`, not both; with neither, the plan starts next Monday (today if it is a Monday). In a maintenance plan it is simply the length (default 12) and may go with `start`. |
| `[sheet] language` | `"en"` or `"cs"` | `"en"` | The language of the sheet's texts (months, weekdays, phase labels, legend, default rules, warnings, and the messages about a mistake in the file). A mistake in the file itself is reported in this language when the `[sheet]` table can be read, else in English; the TOML parser's own wording and the system's file errors stay English (D-093). |
| `[sheet] title` | text | `"training plan"`; maintenance: `"maintenance plan"` | The title on the sheet. |
| `[sheet] rules` | list of texts | see [The sheet](#the-sheet) | The "life happens" rules in the footer. |
| `[[race]]` | | | One section per race, any number, any dates. |
| `name` | text | required | Unique; printed in the footer. |
| `date` | date | required | The (first) race day. |
| `end` | date | – | The last day of a multi-day race. |
| `distance_km` | number > 0 | required | Decides the race type: up to 10 km, half marathon, marathon, longer = ultra (0.1 km slack, so 21.1 and 42.2 count). |
| `priority` | `"A"`, `"B"`, `"C"` | `"A"` | A: full taper and recovery. B: taper one week shorter (up to 10 km it is the race week either way). C: a tune-up race inside the training, with no phases of its own. |
| `taper_weeks` | whole number ≥ 1 | by race type | The taper, including the race week. |
| `specific_weeks` | whole number ≥ 0 | by race type | The race-specific block. |
| `recovery_weeks` | whole number ≥ 0 | by race type | Recovery after the race. |
| `goal_time` | `"h:mm:ss"` or `"m:ss"` | none | The time you want to run here. MP, T and I rise from your current paces in a few steps and reach the goal as the race's specific block begins; easy pace stays. The paces by week are printed under the table. A and B races up to a marathon, hilly ones too (give the flat-course time; no allowance is made for climbs), not for ultras or beginners. |
| `[load] advanced` | true or false | false | The advanced level (the form's "Advanced"): with 5 or more runs a week a second quality run (column QR2) in each loading week, easy runs up to 12 km, and for a marathon more marathon pace in long runs (8, 10, 12 … up to 16 km). Not with `beginner` or `maintenance`. |
| `hilly` | `true`, `false` | `false` | A course where climbs, not a steady pace, decide the effort (trail, mountain): its race-specific block leans into hill repeats. |
| `goal` | `true`, `false` | `false` | A distance you aim to cover by the date, not an event: printed `GOAL 10 km` instead of `RACE 10 km`. |
| `[paces] race_result` | `{ distance_km, time }` | required, except for a beginner | A recent race or timed run; `time` is `"h:mm:ss"` or `"m:ss"`. All paces derive from it, as from a race. No race yet? Run 5 km on your own as fast as you can hold to the end and use that. |
| `[paces] progress` | `true`/`false` | `true` | Whether MP, T and I rise towards the races' `goal_time`; `false` keeps the current paces and W-17 warns about a goal that differs. |
| `[paces] easy`, `mp`, `threshold`, `interval` | `"m:ss"` per km | derived | Your current pace in place of the derived one, from the first week on; with a `goal_time` it rises to the goal's pace (D-090). |
| `[load] beginner` | `true`, `false` | `false` | Build up gently: about 1 km more a week (2 km steps for a long run of 10 km or more in the race-specific block), lighter weeks with a shorter long run, gentle intensity by effort (strides, fartlek, short hills, inside a run of at least 2 km), only warning W-12. A half marathon peaks at 18 km with enough other running; with 2 runs a week half of the build weeks are all easy; with 3 or more, an easy run takes a build step while the long run is more than half the week; a total beginner starts strides in week 5 and, towards at most 5 km, steps up every loading week (`docs/TRAINING_MODEL.md` §11). Makes `race_result`, `easy_run_km` and the race itself optional; without a race the plan works towards 5 km in 9 weeks. |
| `[load] maintenance` | `true`, `false` | `false` | No race: a [plan for keeping fit](#maintenance-plan). Give no `[[race]]`. |
| `[load] easy_run_km` | whole number ≥ 1 | required, except for a beginner | The length of an easy run. A beginner's easy runs grow, from ¾ of the long run if not given. |
| `[load] long_run_km` | whole number ≥ 1 | required | The long run of the first week. |
| `[load] grow_easy_runs` | `true`, `false` | `false` | Let the easy runs grow (towards a marathon, while the long run is more than half of the week, in a maintenance plan, in a beginner's plan), never past 10 km a run: for more, add a third easy run. By default they keep their length through the whole plan and only the long run grows; a lighter week still shortens them. |
| `[load] runs_per_week` | 3–6; a beginner 2–4; maintenance 2–6 | 4; a beginner 3 | Always one quality run and one long run; the rest are easy runs. A beginner with 2 runs does the quality run inside the short run. |

The phase lengths are not allowed on a C race, because it has no phases of its own. `hilly = true` is: it only labels the race on the sheet and adds the hilly note.

**Overrides** change single weeks, keyed by week number. An override changes only its own week; the following weeks are still computed from the rules.

```toml
[overrides]
1  = { easy = "reduced" }                                  # "regular" or "reduced" (the last easy run halved)
13 = { quality = { type = "H", reps = 10, minutes = 1 } }  # any quality session
14 = { long_run_km = 40 }                                  # 0 = no long run
20 = { quality = { type = "MP", reps = 3, km = 3 }, note = "check" }   # note replaces the last column
```

A quality session is `{ type, reps, minutes }` or `{ type, reps, km }` with `type` one of `"H"`, `"I"`, `"T"`, `"MP"`, or just `{ type = "S" }` (strides) or `{ type = "none" }`. Overriding a cell that holds a race, or a week past the end of the plan, is an error.

**Other errors:** a missing required field, a value of the wrong type or out of range, `end` before `date`, two races with the same name, a race before the plan starts.

## What this tool is, and is not

It only computes a training plan. Following it doesn't guarantee you'll reach your goals, and its warnings won't catch every unrealistic expectation. For example, if your longest run is 8 km today and your half marathon is a month away, the long run still grows only gradually, so it may stay too short for the race.

## How the plan is built

The rules follow established coaching guidance (Daniels, Pfitzinger, McMillan, Koop and others); each number in the code cites its source or says it is our own default. Details and sources: [`docs/TRAINING_MODEL.md`](docs/TRAINING_MODEL.md).

**Paces.** Derived from your race result with Jack Daniels' VDOT formula: threshold at 88 % of VDOT, interval at 97.5 %, easy at 70 %, marathon pace at the race-equivalent marathon time. Hills go by effort. An easy pace slower than 7:00/km is not printed: the sheet says *conversational*. For example, a 3:30:02 marathon gives easy 5:37, MP 4:59, threshold 4:40 and interval 4:18 per km.

**A week** has one quality run, one long run and the rest easy runs. Easy runs are all `easy_run_km`. With `grow_easy_runs = true`, towards an A race of 42 km or more with 4 or more runs a week, two of them grow by 2 km, one after each deload, and while the long run is more than half the week one easy km is added each loading week, never past 10 km a run (an easy run has to be easy; add a third run instead); a deload keeps as much of it as that limit needs. In lighter weeks (deload, taper, race and recovery) the last one is halved; taper and race weeks halve the grown run, recovery weeks the one from the season file. The sheet gives each a length, but they are a base, not a prescription: split them as suits you (5 + 5, 7 + 3), or run a little more (7 + 7) if it is still truly easy for you (not in the taper). What counts is running them week after week; consistency matters more than any one week's split. The week's planned km is the sum of all runs. A quality run's km are estimated from warm-up, work, recoveries and cool-down. The tool doesn't assign runs to days: you fill in the calendar.

**Phases** are laid out backward from each A and B race: *build* (general preparation), then a *race-specific* block, then a *taper* ending with the race week, then *recovery*. The default lengths in weeks:

| Race type | Taper (incl. race week) | Specific | Recovery | Long-run cap |
|---|---|---|---|---|
| up to 10 km | 1 | 3 | 1 | 16 km |
| half marathon | 2 | 4 | 2 | 21 km |
| marathon | 2 | 6 | 2 | 32 km |
| ultra | 3 | 6 | 3 | 40 km |

An ultra of 80 km or more gets 4 weeks of recovery. There are no intervals in the three weeks after an ultra of 50 km or more (threshold instead), nor in the last four weeks of the specific block of a hilly one (hills instead).

When there isn't enough time, blocks give way in this order, each one only as far as needed: build weeks, then the race-specific block, then the previous race's recovery (down to one week), then the taper (down to the race week), and last the rest of that recovery. Every shortened block gives a warning. Two A or B races in the same week share one race week.

**Build weeks.** Three loading weeks, then a deload week, repeating. The count restarts after the bridge week that follows a race (below) and runs on into the race-specific block. The quality run rotates hills → intervals → threshold, and each type progresses each time it comes round:

- **Hills:** 6×1′, one rep more each time; at 10 reps, half the reps at double the length (5×2′, …), held at 9×2′: reps of at most 2′ and at most 20′ of hill effort.
- **Intervals:** 5×3′ → 6×3′ → 5×4′ → 6×4′ → …, held at no more than 10 km or 8 % of the week at interval pace. A week too small even for 5×3′ gets fewer reps, down to 3×3′.
- **Threshold:** 3×8′ → 3×10′ → 4×8′ → 4×10′ → 5×8′, at most 40′ in total.

The long run grows by 2 km per loading week up to 75 % of the race's cap; a cap held for four loading weeks then rises one step (2 km), up to 87.5 % (marathon: 24, 26, 28 km), so a long plan does not sit on one long run for months. The race-specific block reaches the full cap.

**Deload week:** strides instead of the quality run, the long run at 75 % of the last one, lighter easy runs.

**Race-specific block.** The long run grows to the full cap. The quality run depends on the race:

| Race | Quality run | `hilly = true` |
|---|---|---|
| up to 10 km | intervals and threshold alternating | H → I → H → T |
| half marathon | threshold | H → T |
| marathon | MP repeats, 3×3 km, one rep more each week up to 4×3 km; every long run but a deload's ends with MP km (6, 6, 8, 8 …) | H → T, no MP km in the long runs |
| ultra | the build rotation, H → I → T | H → I → H → T |

A hilly race keeps its type, phase lengths and caps, and the footer marks it `(A, hilly)` and, with the default rules, adds a cue to keep the hill runs and take long runs over rolling terrain. Its block has hill repeats every other week, and a hilly course has no steady pace to rehearse, so threshold takes the place of marathon pace. Without hills nearby, an incline treadmill or any short rise works for the climbs. The descents are what flat training can't give: a few days in hilly terrain 4–6 weeks before the race helps most.

**Taper.** In the weeks before the race week: threshold 6 × 1 km (4 × 1 km before a race shorter than 42 km) and a long run of 75 % of the peak since the last race, 60 % in the week just before the race week. **Race week:** strides; the race takes the long run's place and its km aren't counted. **Recovery:** easy runs only in the first week, then a long run of one easy-run length. **Bridge week:** the first week after the recovery, whatever its phase, eases back into training: easy runs halfway back to full, the quality run the plan has for that week at half its reps (`T: 5×8′` becomes `T: 2×8′`), and a long run halfway from the recovery's to the restart (75 % of the previous peak, which the next week runs), without MP km. Then the 3:1 cycle starts afresh. Without a recovery block (`recovery_weeks = 0`) there is no bridge week. A shortened long run is never shorter than an easy run.

**Paces over the season.** The paces come from one race result, so they don't follow your fitness by themselves. Re-check them after each A race and every 2–3 months: let the easy pace drift faster at the same heart rate, but change threshold and marathon pace only after a race or a test effort. Then update `race_result` (or `mp`) and rebuild: only the pace legend changes.

**C races** are tune-ups inside the training. A C race up to 10 km takes the quality run's place. A longer C race takes the long run's place, and that week has no quality run. Either way its km count, and the progressions continue the next week as if nothing happened.

### Maintenance plan

For the times with nothing to train for. `maintenance = true` in `[load]` and no `[[race]]`:

```toml
[paces]
race_result = { distance_km = 10, time = "48:00" }

[load]
maintenance = true
easy_run_km = 10
long_run_km = 15
```

- 12 weeks unless `weeks` says otherwise, in cycles of three weeks and a lighter one. No taper, no race week.
- The first four weeks are what you run now. Each later four add 1 km to the long run and 1 km to one easy run, until a run is a quarter longer than at the start (the long run never past 21 km).
- One run a week is a little faster: hills, intervals and threshold in turn, each growing only every second time. A beginner gets strides, fartlek and hills inside a run.
- 2 to 6 runs a week, beginner or not. With 2 these are the faster run and the long run (a beginner's faster work goes inside the shorter one).
- The sheet says it is a maintenance plan, to be taken lightly, and that anything else you would rather do comes first.

## Warnings

Warnings never stop the build; they go to the terminal, not on the sheet. When W-4 or W-10 hits a third or more of the weeks, one more warning about the whole plan says what to change, e.g. one more run a week.

| Code | Warns when |
|---|---|
| W-1 | Races are too close: a block was shortened because of the previous race, two races fall in one week, or a C race falls in a recovery block. |
| W-2 | The plan is too short: a block before the first A or B race was shortened. |
| W-3 | Easy runs + long run grow by more than 10 % from one loading week to the next. |
| W-4 | The long run is more than half of the week's planned km. Outside taper and recovery weeks it advises growing the easy runs (`grow_easy_runs = true`), or, with easy runs of 10 km or more, one more run a week. |
| W-5 | The long run is above the race's cap: an override, or a starting `long_run_km` above it. |
| W-6 | More than 40′ at threshold pace in one session. |
| W-7 | More than 10 km, or 8 % of the week, at interval pace in one session. |
| W-8 | An overridden threshold pace is more than 10 s/km off the one derived from the race result. |
| W-9 | Hill reps longer than 2′, or more than 20′ of hill effort in one session. |
| W-10 | A quality run (with warm-up and cool-down) longer than the long run in a building week. |
| W-11 | A first long run shorter than plans for the race usually start from: try `beginner = true`. |
| W-12 | A beginner's marathon plan whose biggest week stays under 30 km (the only warning a beginner gets). |
| W-13 | Fewer than 3 easy runs a week, each longer than 10 km: consider one more run a week (`runs_per_week`) rather than longer easy runs. |
| W-14 | The longest run before an ultra is short: under 25 km for 50 km or more, under 30 km for 80 km or more. The plan is not stretched to fix it. |
| W-15 | Intervals (added by an override) within three weeks after an ultra of 50 km or more. |
| W-16 | The goal time needs more than one VDOT point every 6 weeks or is no faster than your result, or your own `mp` is more than 10 s/km faster than the result suggests. |
| W-17 | A goal time differs from the current paces but `progress = false`. |

## How it works inside

```
season.toml ──spec──▶ Season ──layout──▶ phases ──expand + checks──▶ Plan ──export──▶ plan.json ──render (Typst)──▶ plan.pdf
```

All logic is in Python. The Typst template only lays out `plan.json`, which already contains every printed string. Everything except reading the file, the command line and rendering is pure functions on immutable data: no file access, no clock ("today" is passed in). That makes every rule easy to test.

| Module (`src/ttg/`) | Responsibility |
|---|---|
| `spec` | Read and validate the season file; errors name the field. |
| `model` | Immutable data classes: season, races, phases, weeks, plan. |
| `paces` | The `Pace` type and the VDOT derivation. |
| `calendar` | Monday-based weeks, dates and months. |
| `layout` | Phases placed backward from the races, shortened when needed (W-1, W-2). |
| `sessions` | Session catalogue, progressions and km estimates. |
| `long_run` | Long-run growth, caps, deload, taper and restart. |
| `expand` | Season → plan: picks the expander for the kind of plan, collects all warnings. |
| `race_plan` | A trained runner's weeks towards races: phases → weeks. |
| `beginner_plan` | A beginner's weeks: the race plan with the beginner's rules. |
| `easy_runs` | A trained runner's easy runs from week to week: their growth and lighter weeks. |
| `checks` | Warnings W-3 to W-13. |
| `beginner` | The beginner's rules (`docs/TRAINING_MODEL.md` §11). |
| `maintenance` | The maintenance plan's weeks (`docs/TRAINING_MODEL.md` §12). |
| `overrides` | `[overrides]` applied to the expanded weeks. |
| `export` | Plan → `plan.json`, including the display strings. |
| `render`, `plan.typ` | Write `plan.json`, compile the template to `plan.pdf`. |
| `cli` | `ttg build`. |
| `web` | The online form's entry point: the form's texts → plan, in the browser (Pyodide). |

`plan.json` (`schema_version` 6) is the contract between the Python side and the template. Its fields are documented in [`docs/PLAN.md`](docs/PLAN.md) §4.

## Development

Work in the activated virtual environment. Before committing, run what CI (GitHub Actions, Python 3.11 and 3.12) runs:

```sh
ruff check && ruff format --check && mypy && pytest   # once: playwright install chromium, for tests/test_page.py
```

`ruff format` fixes the formatting. CI also builds both reference seasons and keeps their PDFs as a build artefact.

The tests include two acceptance tests on the reference seasons:

- **Golden test** (`tests/test_golden_2026.py`): `seasons/2026.toml` reproduces the reference sheet week by week. Every intentional difference is listed with its reason.
- **Snapshots** (`tests/fixtures/plan-*.json`): the complete `plan.json` of both seasons. After an intended rule change, regenerate them with `TTG_UPDATE_SNAPSHOTS=1 pytest tests/test_snapshots.py` and review the diff.

After a change to the template or to the plan's content, look at a rendered page, not only at the tests.

**The online form** (`site/generator/`, Czech in `site/cs/generator/`) runs `ttg.web` in the browser under [Pyodide](https://pyodide.org), loaded from a CDN (several MB, so it needs a connection), and draws the sheet with `site/sheet-render.js`. A season file saved from an earlier sheet can be pasted into the box under the form (or chosen as a file): it is checked like `ttg build` checks it and the form is left alone (D-089). The Pages workflow builds the package as `site/ttg.whl`; to try the page on your machine:

```sh
pip wheel . --no-deps -w wheel && cp wheel/ttg-*.whl site/ttg.whl   # git-ignored
python3 -m http.server --directory site                              # then open http://localhost:8000/generator/
```

It is printed by the browser (A4 landscape, 100 %), so it differs slightly from the PDF; see D-052 for how. Unlike the command-line tool, the page makes plans of up to 104 weeks only, builds in a Web Worker that is stopped after 10 s, and sets a Content-Security-Policy (D-053).

**Ways of working.** Work is organised in tickets, one branch per ticket (`t-NN-short-name`) and one pull request each. Every training-rule number is a named constant citing its source. A new season-file field needs a recorded decision. The documents in `docs/` are updated in the same change as the code:

- [`docs/PLAN.md`](docs/PLAN.md): goals, requirements, architecture, the `season.toml` and `plan.json` contracts
- [`docs/TRAINING_MODEL.md`](docs/TRAINING_MODEL.md): every training rule with its source, and the coach's review of the 2026 plan
- [`docs/DECISIONS.md`](docs/DECISIONS.md): decisions (D-nnn) with their reasons, and open questions
- [`docs/TICKETS.md`](docs/TICKETS.md): work items and their status
- [`docs/SESSIONS.md`](docs/SESSIONS.md): how tickets were grouped into working sessions
- [`CLAUDE.md`](CLAUDE.md): engineering principles and instructions for the AI assistant that works on the code
