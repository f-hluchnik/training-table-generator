# Decisions

Status values: **Agreed** (confirmed by the owner), **Proposed** (architect's recommendation, waiting for the owner's yes/no), **Superseded**.
Record new decisions at the end. Never renumber.

Origin of D-001 to D-024: architecture review session, 13 Nov 2026. The owner reviewed D-011 to D-020 in this file the same day; his comments are recorded in the decisions.

---

## Agreed

### D-001 A plan compiler, not a training coach
The tool turns a few inputs into a plan *outline* and automates the tedious, error-prone parts: dates, session progressions, km arithmetic, totals, checks, layout. It does not try to find the optimal plan for a goal, and it never refuses a plan: unrealistic or risky plans get **warnings**.
*Why:* training algorithms prescribe plans that stop fitting life. The owner adapts the outline during the season with his own rules (D-008).

### D-002 Personal tool first, command line first
The owner is the only known user. A website was nice-to-have, later (D-013 kept the option open). No web framework now.
*Amended S6 (D-036):* the website is dropped; the tool stays command-line only. *Amended S10 (D-052):* the generator also runs in the browser.

### D-003 Renderer: Typst
The PDF is rendered by a Typst template from `plan.json`.
*Verified 13 Nov 2026:* `typst` 0.15.2 from PyPI compiled a table from a TOML file with rows spanning several weeks, rotated month/phase labels, 35 gauge columns and bold race days.
*Rejected:* LaTeX (string templating and escaping from Python, TeX installation, slow); HTML + print CSS (the prototype; output depends on the browser, no direct PDF).

### D-004 Any races, any dates; plan length from start date or week count
Any number of races on any dates. The plan ends on the last race day. Its start is given either as a start date or as a number of weeks; with neither, it starts next Monday. Races too close together, or a plan too short for its race, give a warning, not an error.

### D-005 Paces: defaults plus overrides
Every pace has a computed default (D-015) and can be overridden in the season file.

### D-006 Weekly km is derived, not an input
The planned km of a week is the sum of its planned sessions (quality sessions estimated from warm-up, reps, recoveries, cool-down). It is printed in grey as an approximation. Success rule printed on the sheet: a week counts as done at **≥ 80 %** of the planned km. *Amended by D-045:* printed in the footer only, worded "A week counts as fully done at 80 % of its planned km."

### D-007 The sheet is coloured by hand
- **Calendar cells:** one per day, coloured after each run: green easy, yellow quality, blue long, red triangle in a corner for an unexpected event (illness, trip, ...).
- **Gauge:** narrow boxes of 2 km, coloured at the end of the week by the km actually run.

The tool tracks nothing; it only prints the empty sheet. *Amended by D-032:* no colour legend on the sheet.

### D-008 "Life happens" rules printed on the sheet
The order in which sessions are dropped is printed in the footer. The text is configurable.
*Amended 13 Nov 2026:* the default follows the standard order. Short on time: an easy run first, then intensity, then the long run. Tired or ill: intensity first. The owner's original order was intensity first in both cases (`TRAINING_MODEL.md` §8).

### D-009 Phases are laid out automatically, backward from the races
The owner gives races and the start; the compiler places race weeks, tapers, race-specific blocks, recovery and general build weeks (`TRAINING_MODEL.md` §5). Phase lengths can be overridden.
*Supersedes* the first proposal of this session (an explicit phase list written by the owner), which conflicts with D-004.

### D-010 Coach defaults decide the training rules
Where the owner has no opinion (deload depth, long-run share, taper shape, ...), the defaults follow established coaching guidance, with sources, documented in `TRAINING_MODEL.md`. The 2026 plan worked for the owner (no injury, marathon 3:30:02 at the planned pace), but it is one runner and one season: it is a reference to reproduce, not a source of defaults.

---

## Agreed (proposed by the architect, confirmed by the owner in this file)

### D-011 Season file in TOML
One `season.toml` per plan. Python reads it with stdlib `tomllib` (Python ≥ 3.11), so there is no parser dependency. Alternative: YAML (needs PyYAML, and has implicit-typing pitfalls).
Python ≥ 3.11 (the owner has 3.11 and 3.12), always in a virtual environment (`.venv`, git-ignored).

### D-012 Three-stage pipeline with `plan.json` as a build artefact
`season.toml` → **expand** → `plan.json` → **render** → `plan.pdf`.
- `plan.json` contains everything the sheet shows: numbers and the pre-formatted display strings. Typst only lays it out; there is no logic in the template.
- Manual changes go into `[overrides]` in `season.toml`, keyed by week number, never into `plan.json`, so regenerating is always safe.

*Why:* there is one place for logic (Python, testable). The JSON is a stable contract between the two stages (a web renderer is no longer planned, D-036).

### D-013 Pure core
Everything except loading (`spec`), the command line (`cli`) and rendering (`render`) is pure functions on immutable dataclasses: no I/O, no clock.
*Why:* trivial tests, and the website routes (Q-6) stay open, because Python can run in the browser (Pyodide).
*Amended S6 (D-036):* the website is dropped, so only the first reason remains.

### D-014 Replace the prototype
- New package `ttg`.
- Salvage, with tests: the `Pace` type, the H/I/T progressions, and the quality-session km estimate. They reproduce the 2026 numbers.
- Delete `config.py`, `generator.py`, `build.py`, `my_plan.py`, `plan_table.py`, `app.py`, `templates/` and Flask once the new pipeline reproduces the reference season.

*Why:* the prototype's interlocking clamps (about 30 tunables), its forward 4-week cycle that ignores races, and its unsolved multi-race handling are structural. They are not bugs to fix one by one.

### D-015 Default paces from one race result (Daniels VDOT formula)
- **Input:** one recent race result (distance, time).
- **Defaults:** easy, threshold and interval paces derived with Jack Daniels' VDOT equations (Daniels–Gilbert oxygen-cost model). Marathon pace defaults to the race-equivalent pace; a goal pace overrides it.
- **Hills:** effort-based, no pace.

*Why Daniels and not McMillan:* the owner prefers McMillan or Galloway. McMillan's calculator, however, is not published as a formula as far as we know, so it cannot be reproduced exactly; Daniels' equations are published. Zone names on the sheet stay neutral (easy, threshold, interval, MP).
*Check:* 3:30:02 marathon → VDOT 44.5, threshold ≈ 4:40/km, interval ≈ 4:18/km, MP 4:59/km (T-03: interval changed from the first estimate of 4:17 after fitting it to the book, `TRAINING_MODEL.md` §2). The owner's 2026 values were T 4:30 and I 4:15, so threshold was about 10 s/km fast (see `TRAINING_MODEL.md` §2).

### D-016 Weekly structure: 3–6 runs, always one quality run and one long run
- `runs_per_week` = 3–6, default 4. Every week has exactly one quality run and one long run; the rest are easy runs (1–4).
- Sessions are not assigned to days: the runner fills the calendar by hand (D-007).

*Owner's question:* would 3, 5 or 6 days be an unnecessary complication? *Answer:* no, as long as only the number of easy runs changes. That touches only the easy-run list (D-022) and the width of the ER column. A second quality session or a mid-week medium-long run (Pfitzinger style) would change the training model, so it would need a new decision.

*Coach:* extra days as easy runs is the standard, safe way to add frequency. Most of a runner's volume should be easy, and spreading it over more runs lowers the long run's share of the week (with 6 runs, 2026's peak week would be 4 × 12 + 10 + 40 = 98 km, so the 40 km long run is 41 % of the week instead of 54 %). Fewer runs (3) keep the quality run and the long run and drop easy runs, consistent with D-008.

### D-017 Race priority A / B / C
- **A:** full taper and recovery.
- **B:** taper shortened by one week.
- **C:** tune-up race. No taper or recovery block; it replaces that week's quality session.

Default: A.
*Why:* without C, any tune-up 10 km in a marathon build would get a full taper and recovery.

*Owner:* agreed.

### D-018 Unambiguous notation (typographic signs since D-048: `6×1′`)
- `–` means no session.
- `RACE` means the race.
- `R` is no longer used (in 2026 it meant both "rest" and "race").
- A long run with marathon-pace km prints as `28 km (10 MP)`.
- Strides print as `S`.

### D-019 Gauge geometry
- **1 km per box** (owner, 13 Nov 2026: more boxes to colour, but the coloured area is the same). Not configurable.
- The width covers the plan's highest planned week, rounded up to the next 10 km, with labels every 10 km.
- Box width shrinks if the gauge would not fit the page.
- *Removed by D-045 (owner, S8).* The 80 % rule is shown minimally (Q-4): in each row, the border after the box where 80 % of that week's planned km is reached is one step heavier in the line hierarchy (D-024). No other marks.

*History:* a 1 km and a 2 km mock-up were compared on 13 Nov 2026 (140 mm gauge, 80 boxes of 1.75 mm). The owner chose 1 km. In the mock-up the 80 % line was too heavy, which led to D-024.

### D-020 Reference seasons as acceptance tests
- `seasons/2026.toml` must reproduce the reference table, using overrides where 2026 differs from the new defaults. This tests expressiveness.
- `seasons/test-2027.toml` is an arbitrary season (the owner has no 2027 races yet) whose output the owner reviews once and which is then frozen. This tests the defaults. Proposal: half marathon (C) in April, 10 km (C) in early September, marathon (A) in October.

*Amended 13 Nov 2026 (owner):* the 2026 plan has known flaws and is not a perfect example. No input field or rule is added only to reproduce it. `seasons/2026.toml` uses the general features; every remaining difference is listed in the golden test as intentional. Known so far: the grey weekly km in the reference are not the sums of the sessions (its second page subtracts a correction, e.g. 38 printed for a 41 km week), whereas D-006 prints the sum; and the phase labels follow D-026.

---

## Session S9 (15 Nov 2026): the 2027 coach review

### D-050 Bridge week after a recovery block; two notes in the footer — Agreed (owner, S9)
*Owner, S9:* an external coach's review of the 2027 plan found the jump from recovery straight into full load (30 → 54 km with T 5 × 8′ after an 18 km trail race), and the rigid 12 + 12 easy runs, and proposed pace re-tests. The owner wanted only the first in the plan's numbers; the others as notes.
- **Bridge week.** The first week of a build or specific phase after a recovery block is `kind = "bridge"`: regular easy runs, the progression's session at half its reps (rounded down), the restart long run without MP km. Not a loading week: the 3:1 count starts after it, W-3 skips it. *Owner:* half the session rather than strides; the bridge is kept even when it takes a week of a short specific block (2026 week 20). No bridge without a recovery block. Rules and sources: TRAINING_MODEL.md §4. *Amends* D-022 (the bridge has the regular easy runs) and D-030 (the cycle restarts after the bridge).
- **Footer notes** (default rules, still configurable with `[sheet] rules`): vary the easy runs' length, same total (*reworded by D-058:* the easy runs are a base to split as you like, or a little more if truly easy); re-check paces after A races and every 2–3 months, easy by heart rate, T and MP by a race or test (coach: heart rate alone doesn't justify a faster threshold). The footer's rules now wrap between entries, never inside one.
- `plan.json` 6: `weeks[].kind` can be `bridge`. No new season-file field.
- *Not taken:* fixed easy-run variations in the plan's numbers (owner: notes are enough; D-022 stands).

## Session S9 (15 Nov 2026): landing page (T-23)

### D-051 A landing page, not a web app — Agreed (owner, S9)
*Owner, S9:* a small GitHub Pages page in this repository, in Czech and English, for people who just want to use the generator: purpose, philosophy, usage, less technical than the README.
- **Not a reversal of D-036.** D-036 dropped running the generator in the browser (Pyodide, a server). This page only explains the command-line tool; the tool stays command-line only. *Amends* D-002 and D-036 in that sense. *Reversed by D-052 (S10): the generator now runs in the browser, on its own page.*
- **Where:** `site/`, plain HTML and CSS with a small script, no build step, no dependency. Kept apart from `docs/`, which holds the development documents and should not be published. `site/index.html` (English) and `site/cs/index.html` (Czech), each linking to the other.
- **The example sheet is real:** the workflow `.github/workflows/pages.yml` builds `seasons/test-2027.toml` into `site/sample/` (git-ignored) on every push to `main`, and the page draws it from that `plan.json`: the first 8 weeks, the whole season on request, with the sheet's footer. The page cannot show a sheet the generator would not print. Visitors can colour days and log km, as on paper; the km are coloured as the author does: green from 80 % of the plan, yellow from 50 %, red below. No PDF download (owner, S9: no point once the whole season shows on the page).
- **Design:** the sheet's own typefaces (Libertinus Serif, DejaVu Sans Mono, self-hosted under their licences in `site/fonts/`; the mono's Czech letters are a latin-ext subset of DejaVu Sans Mono 2.37, made with fontTools, as Fontsource ships only its latin subset), white paper and black ink, colour only for the runner's markers (green, yellow, blue, red, as on the 2026 sheet).
- **Complete for users, quick to orient (owner, S9; web-designer review):** a newcomer sees what to bring (hero line), the four steps with the minimal season file, then *Common changes* (more races and priorities, hilly, goal pace, runs per week, one week different). Everything else sits in *Reference*, three folds by moment of need: every field, phase lengths, warnings (each warning has an anchor, `#w-1`–`#w-9`). The user never needs the README. To keep it from drifting, `tests/test_site.py` reads the field names from `ttg.spec` and fails if either language misses one. The README stays the reference for developers.
- **Honest about sources (owner, S9):** the rules come from the author's own practice, checked against published coaching guidance; the page says so, gives a real example (the author's threshold pace, about 10 s/km too fast for his race result) and links `docs/TRAINING_MODEL.md`.
- **Czech terms (owner, S9):** lehký běh (easy run), trénink intenzity (quality run), trénink prahové hodnoty (threshold).
- **Publishing** needs the owner: Settings → Pages → Source: GitHub Actions (CLAUDE.md §9).

## Session S10 (20 Nov 2026): the generator in the browser (T-24)

### D-052 The generator runs in the browser, under Pyodide — Agreed (owner, S10)
*Owner, S10:* asked what it would take to generate the table on the website, then chose: the existing Python in the browser (Pyodide), a form in Czech and English with every season-file field, and a printout that may differ slightly from the PDF if that makes it simpler.
- **A reversal, in part.** D-036 dropped the website and D-051 kept the landing page from running the generator. This brings back the generator in the browser, as route (a) of Q-6 without the Typst WebAssembly part. *Amends* D-002, D-036, D-051 and R-6. The command line stays the tool the sheet is designed for and the only source of the PDF (Typst, D-003).
- **One copy of the rules.** The page runs the same `ttg` core under Pyodide (Python 3.14 in the pinned Pyodide). A TypeScript port (route b) would keep two copies of the training rules; a server (c) cannot run on GitHub Pages. No new season-file field (CLAUDE.md §3).
- **`ttg.web` is the entry point** and the only new Python: the form sends the season file's tree with every value as the text typed, `web.generate` types the values (a blank is a missing field; a Czech decimal comma is accepted), hands the tree to `parse_season`, so the same validation and the same messages as for a file, then `expand` and `export`. It returns the plan and the season file written from the tree, which the page offers as a download, so what builds the sheet is exactly what the visitor can take to `ttg build`. It imports no Typst (a test guards that). Tested: the form of `2026.toml` builds `plan-2026.json`, and the file written from it reads back as the 2026 season.
- **The form** has a control for every season-file field, in `site/generator/` and `site/cs/generator/`; `tests/test_site.py` fails if a field has no control, if the page and `generator.js` disagree on the controls, or if the two languages differ. A message names the field as the season file does (`race[2].date`), and the page marks that field and shows the message at it. Phase lengths and `hilly` are disabled for a C race, repetitions for a session without them: the parser would reject them anyway.
- **Loading.** The Pages workflow builds the package as a wheel into `site/ttg.whl` (git-ignored). The page unpacks it into Pyodide with `unpackArchive`, with no micropip and no dependency, so only Pyodide's own files come from a CDN. Pyodide is pinned (314.0.8, jsDelivr) and is about 10 MB the first time, cached after. The page starts loading at once. *Amended D-053: it runs in a Web Worker, not on the page's thread.*
- **Privacy.** Nothing the visitor types is sent anywhere. The last form that built is kept in `localStorage`, only to be there next time; the colours tried on the sheet are not kept.
- **The sheet** is drawn by `site/sheet-render.js`, shared with the landing page's example (D-051), from the same `plan.json` as the PDF.
- **Print is the browser's:** the sheet's HTML with a print stylesheet, A4 landscape, 8 mm margins, rows sized from the number of weeks like the PDF's (D-028, D-049; the constants are repeated in `generator.js`, adjusted for what the browser's borders add). Differences from the PDF: the type and spacing are the web page's; 40 weeks still fit one page, but a longer plan continues on a second page **without the header and the title** (the PDF repeats the header, D-037), and a printed sheet is always blank. Typst in the browser (WebAssembly) was not tried: a second large download, unverified (Q-6), and the owner accepted a differing printout.
- **Language.** The errors, the warnings and the sheet's own labels (months, phases, the legend, the rules) come from Python and are English on both pages, as the landing page's example already was. The Czech page leads in Czech, marks the English with `lang="en"` and links each warning code to the Czech reference. Localising the sheet is PLAN §7's open item.
- **Not verified (S10):** the exact jsDelivr path for this Pyodide version, which the build sandbox cannot reach (the same files from npm were served in its place); the Pages workflow itself; printing on a real printer; Safari and Firefox (checked only in Chrome).

### D-053 The web generator is bounded and runs in a Web Worker — Agreed (owner, S10)
*Owner, S10:* "the tool should not refuse a plan, but the website could. [...] If not, then we should probably use the Web Worker. But I want the app to be safe since it's online." Found first: a mistyped start date (1900) froze the tab, because the plan's length is unbounded and building it is slower than linearly in the weeks (about 0.5 s for 1,450 weeks, 33 s for 6,667). Both were done: the page refuses a plan that is too long, and a build that still runs away can be stopped.
- **The tool never refuses (D-001, D-004); the page does.** `ttg.web.MAX_WEEKS = 104` (two years; our own default, not a training rule, so it is not in `TRAINING_MODEL.md`). `web.generate` checks `plan_calendar(season, today).weeks` after `parse_season` and before `expand`, and raises a `SeasonError` naming `weeks` (or `start` when the length comes from the dates) and saying that the command-line tool has no limit. The core is untouched: the limit lives only in the page's entry point.
- **A Web Worker with a timeout.** Pyodide and the build run in `site/generator-worker.js`; `generator.js` posts the form to it and, if a build takes over 10 s (`GENERATE_TIMEOUT_MS`), terminates the worker and starts a fresh one on the next submit. The page stays responsive while it builds (the submit button is disabled), and shows its own message for a timeout. The cap makes the timeout a backstop, not the normal case.
- **A Content-Security-Policy** (`<meta>`, as GitHub Pages sets no headers) on both generator pages: nothing is allowed by default; scripts only from the site and the Pyodide CDN, plus `'wasm-unsafe-eval'` for WebAssembly; connections only to those two; workers only from the site; no inline script, no `eval`, no inline style attributes, no forms posting out, no base URL. `tests/test_site.py` pins it. `frame-ancestors` cannot be set by a `<meta>`, so framing is not prevented.
- **Not done:** Pyodide still comes from jsDelivr with no subresource integrity (a worker's dynamic `import()` cannot carry it). Serving Pyodide from the site (an npm tarball with its sha512 pinned in the workflow) would remove the third party and allow a stricter policy, at the cost of about 10 MB in the deployed site; it is the owner's call, offered as a follow-up.
- **Verified (S10, headless Chrome with the Pyodide files from npm):** the 1900 typo is refused in 0.09 s; a forced runaway build was stopped at 10.5 s, the page stayed responsive and the next build succeeded; both pages build, take a click and download the season file under the policy with no console violations. **Not verified:** the same on the live page (jsDelivr and Pages are unreachable from the sandbox), Safari, Firefox.

## Session S11 (20 Nov 2026): beginners (T-26, T-27)

### D-054 A beginner mode — Agreed (owner, S11)
*Owner, S11:* "the generator doesn't work very well for small numbers or beginners." From easy runs of 1 km, a 3 km long run and a 10 km race 15 weeks away it planned hill repeats 6 × 1′ in week 1, a long run of 3 → 5 → 7 km and a 16 km peak. (A 22 km long run before a 10 km, reported too, could not be reproduced: from 3 km a 10 km plan peaks at 16 km at most.) The aim of the website: very easy setup for beginners, easy but customisable setup for the others.

*How it was decided.* A first coach review proposed a cautious mode (no intensity for a month, then strides and hills only, never with 2 runs; +1 km a week from week 2). The owner disagreed: he had meant to drop the long run rather than the intensity with 2 runs, he values intervals over long runs, +1 km on a 3 km long run is too much, and a race should not be needed. A second, independent coach review, briefed with his positions, found him right on the progression and the goals and partly right on intensity (more and earlier, but by effort, inside a run, and not instead of the long run when the goal is a distance). The owner took all four of its recommendations. The rules and sources: `TRAINING_MODEL.md` §11.
- **An explicit switch:** `[load] beginner = true`, default `false`, so every existing season file is unchanged. In the standard mode W-11 suggests it; the form asks it first (D-055).
- **Inputs for a beginner:** `race_result` (and `[paces]`) optional, the easy pace then *conversational*; `easy_run_km` optional, ¾ of the long run; `runs_per_week` 2–4, default 3; no race needed. *Amends* D-015 (no race result needed), D-016 (2 runs; the quality run inside a run), D-004 (no race: 5 km in 9 weeks).
- **Goals:** `[[race]] goal = true`, for anyone: a distance by a date, printed `GOAL 10 km`; the plan is the same. Without a race a beginner's plan works towards a goal of 5 km in 9 weeks, or in `weeks`.
- **Growth:** 1 km a loading week, from week 2: easy runs under half the long run first, then the long run once it has held its distance two weeks or is 5 km or more; the specific block gives every step to the long run. Easy runs grow (*amends* D-022 for a beginner). A deload holds (no step, strides); *amended by D-057 (S12):* a deload now has the standard 75 % long run and shorter easy runs. *Amended by T-29 (owner, S11):* only one easy run has to catch up (the longest under half the long run), and the quality run is done in the longest of the short runs, so 4 runs a week reach the same long run as 2 or 3.
- **Intensity, by effort:** none in weeks 1–2, strides from week 3, fartlek (new session type **F**, effort-based) and hills in turn from week 5, at most 10 % of the week's running time and 10′ hard; never I, T or MP. With 2 runs, the short run carries it and the long run stays.
- **No warnings for a beginner** (owner: "the plan should be rather motivating"): only W-12, a marathon on a small base, worded to encourage (owner: a beginner marathon is allowed, with a warning). A runner who cannot yet run the distances gets the footer's rule, *run and walk, and cover the distance*, not a warning and not a link to another plan (owner). The footer's default rules for a beginner are their own (`BEGINNER_RULES`); the 80 % line stays.
- **Inputs are kept as entered** (D-001): a 1 km easy run stays 1 km and grows from there.
- **For the standard mode, two checks:** W-10, a quality run longer than the long run in a loading or bridge week (the owner's case in week 1); W-11, a first long run below what novice plans start from. Neither fires for the reference seasons.
- **The sheet:** a beginner's legend lists ER, S, F, H and LR (and I, T or MP only where an override puts one on the sheet); F appears in a regular legend only when an override uses it. Reps under a minute print in seconds, `H: 6×30″`, `F: 6×1′30″`. `plan.json` keeps its schema (6).
- *Not taken:* minutes instead of km on a beginner's sheet (a new unit through the whole tool; the walk breaks are the safety valve instead); a time trial in week 1; dropping the long run for intensity when there is a distance goal; no automatic move to the standard mode.

### D-055 A short form, the level first — Agreed (owner, S11)
*Owner, S11:* the form is overwhelming at first sight; paginate it or hide what is not required. The owner chose the short form with one fold over pages (pages would add steps to every edit for the runners who customise most).
- **First sight:** the level ("new to running" / "I train regularly", D-054), the race's date and distance and whether it is a goal of one's own, the long run, the easy run and the runs a week, the recent race.
- **No race needed** (owner, S11): the section is *Your race or goal*; every race can be removed, and the hint says that a beginner without one gets 5 km in 9 weeks. A form saved without races is restored without them. The hints say what a beginner may leave empty, and what to do without a race (run 5 km alone and enter the time).
- **One fold, *More options*:** start date or length, single-week changes, the sheet's title and rules. A race's name, priority and the rest are in the race's own fold. A race without a name is named as its row ("Race 1", "Závod 1"), a goal by its distance ("10 km"); the parser still requires a name, the page fills it.
- **A level left open is decided by the generator** (`ttg.web`), so the rule stays in Python: the beginner's when there is no race, no race time, or when the regular plan would give W-11; otherwise the regular one. The page then shows the level chosen. *Owner, S11:* the choice on the form, pre-selected by the inputs; it is set when the sheet is made, not while typing, so the radio buttons never change under the visitor's hand. The race result and the easy run are required in the browser only when "I train regularly" is chosen.
- `generate_json` returns `beginner` beside the plan and the season file.

## Session S12 (2 Dec 2026)

### D-056 The web sheet's band labels fit their bands as the PDF's do — Agreed (owner, S12)
*Owner, S12:* "when the word describing the phase is longer than the row height, the row gets stretched. We should rather decrease the font size." The PDF already fitted its labels (D-044, D-048); the web sheet (`site/sheet-render.js`, D-052) set every month and phase word vertically at the table's size, so a one-week *taper* stretched its row from 31 to 42 px, and a two-week *recovery* both of its rows.
- **The same rule as the PDF:** the label sits over its cell, out of the rows' flow, at the largest size up to the table's text at which it fits; set along the band or across it, whichever is larger; a phase band whose word would be below the readable size shows `phase_short` (an `<abbr>` with the full word). The PDF's 0.6 mm clearance and 5 pt minimum are taken relative to its 8 pt text, so they scale with the screen's and the printout's text (`tests/test_site.py` ties them to `plan.typ`).
- **Measured, then computed.** On screen the rows and the band's width are measured (the labels no longer affect them); the text's width comes from the canvas, in the sheet's typeface once loaded. The browser's printout has shorter rows than the screen, and layout cannot be measured for print, so the generator page computes the printed geometry from the numbers it already sets for print (`fitToPage`) and sets the labels again in `beforeprint`, back in `afterprint`.
- `plan.json` and the PDF are unchanged.

## Session S12 (2 Dec 2026): coach review of five generated plans

### D-057 Rules from the S12 coach review — Agreed (owner, S12)
*Owner, S12:* an experienced running coach reviewed five plans the generator built (an advanced marathon season with a hilly B race, an intermediate 18 km hilly trail, a beginner half, a beginner 10 km with 2 runs a week, and a total beginner without a race). Each finding was checked against the code and the plans; the owner agreed to every proposal below. Rules and sources: TRAINING_MODEL.md §4, §11.
- **Intervals within Daniels' limit in small weeks.** The I progression held at the last step within the limit (D-030) but used its first step, 5 × 3′, even where that passed it: the intermediate plan (3 runs, 5 km easy runs) had W-7 in weeks 2, 6 and 10 without an override. Such a week now gets fewer reps of the first step, down to 3 × 3′ (`MIN_INTERVAL_REPS`); below that, W-7 warns. *Amends* D-030.
- **The taper: no change (proposed, implemented, then dropped).** The proposal was a ceiling of 75 % of the peak week on the week before the race week, reached by taking reps off T 6 × 1 km. Two things came out while implementing it. First, the review measured the intermediate plan's week 18 (27 km) against week 17 (33 km), and so did the proposal to the owner; its peak week is week 15 (37 km), so week 18 is 73 % and already within source 8's 70–75 %. Second, the independent review of the change found that the ceiling binds mainly in big weeks whose reduced easy runs stay large (5–6 runs before a half), and there cuts the intensity while the easy volume stays, the opposite of the taper guidance (keep intensity, cut volume; Bosquet 2007, source 13). It changed neither reference season nor any of the five plans. A taper that cuts volume where the volume is (the easy runs) is a possible later rule, not needed now.
- **A beginner's deload is lighter.** It held (D-054), which at a 12 km long run was no rest: the beginner half's deload weeks were as long as the weeks before. It now has the standard deload long run (75 %, never shorter than an easy run) and 1 km off each easy run, as the taper weeks have. The smallest plans barely change (2 km stays 2 km). *Amends* D-054.
- **A beginner's long run reaches its cap.** In the race-specific block the long run steps 2 km once it is 10 km or more (still a step of at most 20 %); 1 km steps left the beginner half at 15 km for a 16 km cap. Our default: Higdon's novice half adds about 1 mi a week in its last weeks and his novice marathon 2 mi most often between loading long runs (sources 36, 37, both schedules checked in S12; the description of source 36 in TRAINING_MODEL was corrected). The step stops at the cap (a 22 km cap from 21 km: 1 km). 10 km plans are unchanged (their long run stays under 10 km).
- **No fartlek or hills in a run under 2 km** (found by the engineer, not the review): the total beginner had H 6 × 30″ inside a 1 km run in week 6. Such a week has strides, and the effort rotation waits. T-29 had claimed this only for the owner's case.
- **MP in the legend only when the plan uses it** (found by the engineer): an 18 km trail sheet printed `MP: 5:26`. MP joins F among the codes printed only when used (an MP session, or MP km in a long run). The form's wording of the same pace is T-34.
- **Kept as a warning (owner):** the long run is more than half the week in 16 of the intermediate plan's 19 weeks (W-4). It comes from the inputs (3 runs, 5 km easy runs) and from easy runs that do not grow (D-022); letting them grow would reverse D-022.
- **Not taken, with the reason:** an easy run in every week of the 2-run beginner (the runner chose 2 runs; D-054 keeps the long run and one gentle intensity run); no goal without a race (the designed default, D-054); the `null` last day (the plan's last row ends on race day, D-030); MP km in every late long run (the alternation is Pfitzinger's, D-033); quality km without warm-up and cool-down (they are not printed; TRAINING_MODEL §3); starting long runs at 12–13 km (it would change the runner's input, D-001); more hills for hilly races (the plans have them, D-041); a fixed deload percentage (a deload is defined by what it removes, TRAINING_MODEL §4).
- Both reference seasons: `plan.json` unchanged by these rules (their footer changes by D-058).
- **Open, found by the independent review (S12), not changed here:** Daniels' share-of-week limit is applied to I only; T keeps growing to 40′ in a small week (a 35 km week with 5 × 8′ has about a quarter of it at T) while I stays at 3 × 3′. Daniels is said to limit a T session to about 10 % of the week too; to be checked in the book before it becomes a rule. A deload can fall in the week before a taper, which is then no lighter than the deload (a 5-run half: 52 then 53 km). Both are in TICKETS as follow-ups.

### D-058 Easy runs are a base; consistency counts most — Agreed (owner, S12)
*Owner, S12:* "we should mention somewhere that the easy runs can be adjusted to each person's will: 5+5, 7+3, but even 7+7 if it's truly easy for that person. They are meant as a base, therefore consistency is the most valuable metric." The sheet still prints the easy runs equal (D-022); the footer's note (D-050, *amended*) now reads "Easy runs are the base: split them as you like, or run a little more if it stays truly easy (not in the taper). Consistency counts most." *(not in the taper)*: extra volume before a race undoes the taper (independent review, S12). The examples are on the landing pages and in the README rather than on the sheet, where 5 + 5 would read oddly next to 12 + 12. Not added to a beginner's rules, whose easy runs grow by rule (D-054). Both snapshots change only in this sentence.

## Session S13 (3 Dec 2026): coaching refinements (T-36)

The owner's refinements to five generated plans (the profiles in `tests/fixtures/profiles/`). *Owner* marks what the request asked for; *assumed* marks a choice made while building it, which the owner reviews in the PR.

### D-059 Easy runs grow towards a marathon — Agreed (owner, S13)
Towards an A race of 42 km or more, with 4 or more runs a week, two easy runs grow by 2 km each in build, specific and deload weeks: the first after the first deload, the second after the next (10+10 → 12+10 → 12+12). Not past 12 km (*assumed*, the owner's example), so an easy run of 12 km or more stays. *Amended by D-079 (owner, S15):* the cap is 10 km, and the growth only happens with `grow_easy_runs = true`. Not in bridge, taper, race or recovery weeks; a race starts it afresh. *Amends* D-022. The strides run stays half of `easy_run_km`.

### D-060 MP in every marathon-specific long run, repeats up to 4 × 3 km — Agreed, with open concern
*Owner:* every non-deload long run of the specific block ends at MP; the MP session must not reach 23 km. *Replaces* the alternation of D-033 and reverses S12's "not taken". The tune-up race's week still has no MP km, bridge and taper neither. *Assumed:* repeats stop at 4 × 3 km (about 17 km with warm-up, jogs and cool-down; the 23 km estimate for 6 × 3 km was correct, so only fewer reps lower it), and the MP finish grows 6, 6, 8, 8, … instead of 6, 8, 10, so that the weekly finish does not double the MP volume. *Concern:* two MP efforts in one week, where Pfitzinger alternates [source 23].

*Not reached:* the owner expected a peak week of 80–85 km. With 12 + 12 easy runs, 4 × 3 km and a 32 km long run it is 73 km (75 before). 6 × 3 km would give about 79.

### D-061 A hilly season says so in the footer — Agreed (owner, S13)
A season with a hilly race adds one rule to the default footer, of either level. Own `[sheet] rules` are left as written.

### D-062 A shorter race tapers on T 4 × 1 km — Agreed (owner, S13)
*Assumed:* the code has no "intermediate" level, so this is every regular plan whose target is shorter than 42 km; a marathon or ultra keeps T 6 × 1 km. *Amends* D-030.

### D-063 A beginner's half marathon peaks at 18 km — Agreed (owner, S13)
For the half marathon itself (21.1 km), in the specific block only, with 3 or more runs a week whose longest short run has reached 8 km: the cap is 18 km, and the runs of 8 km grow to 9 km as the long run passes 16 km. Build weeks still stop at 12 km. Otherwise 16 km. *Amends* D-057.

### D-064 Two runs a week: half the base weeks are all easy — Agreed (owner, S13)
A beginner with 2 runs: in build weeks fartlek and hills take every other week they could, and a build deload has no strides (without that, less than half the weeks would be all easy). The specific block is unchanged, though its F/H steps are now lower, since fewer came before.

### D-065 A total beginner starts strides in week 5 — Agreed (owner, S13)
An easy run of at most 1 km and a long run of at most 2 km: 4 weeks all easy, then 4 × 20″ strides; fartlek and hills from week 7 (*assumed*, keeping the two weeks of strides first). The legend prints 4 × 20″ for the whole plan.

### D-066 No easy pace slower than 7:00/km — Agreed (owner, S13)
ER and LR print *conversational*, an overridden pace too. 7:00 itself is printed. The km estimates still use the pace.

### D-067 W-4 suggests longer easy runs — Agreed (owner, S13)
Not in taper or recovery weeks (*assumed*): their easy runs are short on purpose.

## Session S14 (3 Dec 2026): load distribution (T-37)

The owner's second review of the five profiles. The owner approved the proposal and added: the season file's settings are always respected; where they cause frequent warnings, the plan says what the runner could change.

### D-068 Easy runs grow while the long run is more than half the week — Agreed (owner, S14)
Trained runners: one km a loading week from week 2, to the shortest easy run, up to 10 km, kept from then on; deloads cut less. Beginners with 3 or more runs: an easy run takes a build step instead of the long run (not in the specific block, so the long run still reaches its cap). The number of runs never changes. *Amends* D-022, D-054 (T-29: 3 and 4 runs can hold the long run a week longer than 2). *Not taken:* a 45 % target (several km more every week for a ratio); adding a run (overrides the input, D-001).

### D-069 A total beginner steps every loading week — Agreed (owner, S14)
Towards at most 5 km: the long run and an easy run in turn, easy runs up to 3 km. With 2 runs the peak week is 7 km (was 5).

### D-070 The bridge is halfway in volume too — Agreed (owner, S14)
Easy runs halfway from the recovery's to the full ones; the long run halfway from the recovery's to the restart, which moves to the next week. *Amends* D-050. *Consequences:* the long-run progression after a race is one week later; in a short specific block after a recovery it peaks 2 km lower (2026: 24 km, was 26). A beginner's bridge is unchanged.

### D-071 Every week has 7 days — Agreed (owner, S14)
The last week no longer ends on race day. *Amends* D-030. `plan.json` stays at 6: `days` entries are just never `null`.

### D-072 Frequent warnings get one piece of advice — Agreed (owner, S14)
W-4 or W-10 on a third or more of the plan's weeks adds one warning with the same code and `week: null`: for W-4, one more run a week (at 6 runs, longer easy runs); for W-10, a higher starting load. Each code is counted on its own, as each has its own remedy. Not for beginners, who get no warnings (D-054). Not printed on the sheet.

### D-073 `base` early in a long build block — Agreed (owner, S14)
A build block longer than 8 weeks is labelled *base* but for its last 8. Labels only. *Amends* D-026.

### D-074 A taper halves the grown easy run — Agreed (owner, S14)
Taper and race weeks keep the easy runs reached in the last loading week and halve the last one: intermediate 10 → 5 (was 3), advanced 12 + 12 → 12 + 6 (was 10 + 5). Recovery weeks still start from the season file. *Amends* D-059 and D-068.

*Not changed:* quality km (T 4 × 10′ is correctly 12 km: warm-up, jogs and cool-down are included); the gauge (owner: 1 km per box, labels every 10 km).

## Session S15: maintenance plan (T-38)

### D-075 A maintenance plan is asked for, not inferred — Agreed (owner, S15)
New field `[load] maintenance` (default `false`). With it there is no `[[race]]` (an error if given), `weeks` is the length (default 12) and may go with `start`, and `runs_per_week` is 2–6 at either level. A missing race alone still means what it meant: an error, or a beginner's 5 km goal (D-054). *Not in the first version:* tune-up races inside a maintenance plan. *Amends* D-016 and D-054 for this mode. `plan.json` stays at 6: `phase_label` gains *maintain*, `footer.races` may be empty.

### D-076 Maintenance volume grows gently — Agreed (owner, S15: "not flat"); numbers ours
+1 km on the long run and on one easy run per four-week cycle after the first, to +25 % of the start (at least 1 km), the long run not past 21 km. D-068's balancing growth does not apply; W-4 says when the long run dominates.

### D-077 One faster run a week, repeated gently — Agreed (owner, S15); numbers ours
Keeping intensity is what keeps endurance [source 50]. Rotations and steps in TRAINING_MODEL §12.

### D-078 A maintenance sheet says so and asks for nothing — Agreed (owner, S15)
Title *maintenance plan*; footer rules open with the note to take it lightly and prefer other things; the 80 % success line is replaced by "any week with some running in it counts". Custom `[sheet] rules` replace the rules, note included; the title stays unless set.

### D-079 The easy runs do not grow unless asked — Agreed (owner)
Growing the easy mileage is only a mitigation of a long run that takes too much of the week (owner, S15), so no easy run grows by default, in any plan. New field `[load] grow_easy_runs` (default `false`): with `true`, the growth of D-054 (a beginner's slots, D-063 with the half's peak), D-059, D-068 and D-076 is back. The long run grows as it did either way, whatever W-4 then says; where it stays below a cap that depends on the easy runs (D-063), the cap is simply lower. A lighter week still shortens the easy runs (D-022), and a deload cuts them only as far as the long run's share allows (D-068). No easy run grows past 10 km in any plan, one cap for D-059, D-068 and D-076 (an easy run has to be easy; one more run a week is the remedy for more mileage, not longer runs). The web form has the checkbox for every plan. New check W-13: with fewer than 3 easy runs, each longer than 10 km, one warning from the first such week suggests one more run a week (`runs_per_week` + 1, the wording of D-072's plan-wide advice). *Not taken:* the name `easy_runs_stay` with growth as the default (the owner found it unclear); a switch for the long run; W-13 for a beginner, whose plan has only W-12 (D-054).

### D-080 Warning codes are W-1 to W-13 — Agreed (owner, S15)
The warnings were numbered C1 to C13, which read like the C race (priority "C", a tune-up). They are now `W-1` to `W-13`, in the style of `D-`, `T-` and `Q-`. The numbers are unchanged, so every reference follows by replacing the letter. The codes appear in the command line's output and in `plan.json` (`"code": "W-4"`). W-4's advice follows D-079: with the easy runs below 10 km it names `grow_easy_runs = true` (or, with it set, longer easy runs); with the easy runs 10 km or longer and fewer than 3 of them, it suggests one more run a week. In a deload or other lighter week the easy runs are judged by the loading week before it.

## Open questions (need the owner)

- **Q-1** *Answered:* Python 3.11 and 3.12 available; work in a virtual environment → D-011.
- **Q-2** *Answered:* only labels → D-021, later replaced by D-026.
- **Q-3** *Answered:* easy runs don't grow → D-022.
- **Q-4** *Answered:* a thicker line, minimal → D-019.
- **Q-5** *Answered:* km only in v1; elevation is a later ticket. The ultra quality sessions are not limited to hills → D-023.
- **Q-7** *Answered (owner, S7):* elevation stays parked; T-12 is not scheduled.
- **Q-8** *Answered (owner, S7):* (b), keep the race type by distance. The owner asked for a `hilly` marker that leans into hill repeats, designed by the coach: T-15.
- **Q-9** *Answered (owner, S7):* an override must not replace a race → D-038.
- **Q-10** *Answered (owner, S7):* W-4 and W-5 skip a race in the long run's place → D-039.
- **Q-6** *Closed by D-036: no website. Taken up again in S10: route (a), without the Typst part → D-052.* Website route, later: (a) the Python core in the browser via Pyodide plus a Typst WebAssembly build, which works as a static site on GitHub Pages; (b) port the core to TypeScript; (c) a small server, which cannot run on GitHub Pages. No decision needed now; D-013 keeps (a) and (b) open. Typst-in-browser is not yet verified.

---

## Agreed later in the session

### D-021 Phase names are display labels only
*Superseded by D-026 (13 Nov 2026): the position-based labels were arbitrary.*

All general-preparation weeks are one phase kind, *build*, with the same rules. The rotated phase label on the sheet is a mental map for the runner. Build blocks are labelled by position, one label per 4-week cycle: *base*, *strength*, *volume*, then *volume* again. The labels are configurable in `[sheet]`. Specific, taper, race and recovery phases have their own default labels.

### D-022 Easy runs: predictable background, no growth
The input gives one easy-run length *e* (2026: 12 km).
- **Regular weeks:** all easy runs are *e* (2026: 12+12).
- **Reduced weeks** (deload, taper, race and recovery): the last easy run is *e*/2, rounded to whole km (2026: 12+6).

Easy runs never grow; volume growth comes from the long run and the quality session. Any week can be overridden (2026 weeks 1–3 used the reduced pair).

*Owner:* 12+6 is not a hard rule. Easy runs should be predictable, but they aren't the main thing. So **no other rule is calibrated against them**. The deload rule is defined by its purpose (no intensity, a shorter long run), and the weekly total falls wherever it falls (`TRAINING_MODEL.md` §4).

### D-023 Ultra quality sessions keep the full rotation
The ultra's race-specific block keeps the build rotation H → I → T; it is not limited to hills. What changes for an ultra is the long-run cap (`TRAINING_MODEL.md` §6). Elevation stays out of v1 (Q-5).

### D-024 Line hierarchy: the sheet must look good (weights and fills revised by D-048)
The sheet is printed and kept on the wall for months, so it must look aesthetically pleasing, not just correct. All rules come from a small set of named line weights, used consistently across the whole table:

1. **Outline:** the table border, the header separator, and the boundaries between column groups (week | calendar | gauge | phase | prescriptions).
2. **Group:** month boundaries, the 10 km marks in the gauge, and the 80 % marker (D-019; removed by D-045).
3. **Hairline:** everything else (day cells, 1 km boxes, rows).

No other weights. The exact values (e.g. 1.5 / 0.75 / 0.25 pt) and greys are chosen in T-08 and approved by the owner on a printed page.

---

## Agreed in session S1 (13 Nov 2026)

### D-025 season.toml schema
The fields and their validation are documented in PLAN §4. Choices beyond PLAN's first draft:
- **Phase lengths live on the race:** optional `taper_weeks`, `specific_weeks`, `recovery_weeks` on `[[race]]`, instead of a separate `[phases]` section keyed by race name. A length belongs to one race, and a mistyped race name cannot silently miss. Not allowed on C races (D-017).
- **A quality override is a table,** `{ type = "H", reps = 10, minutes = 1 }`, not a notation string like `"H 10x1'"`. *Owner:* prefer the explicit form, so the file is clear when coming back to it after months.
- **Display-only settings are in `[sheet]`:** `title` and `rules` (D-008). No phase labels (D-026).
- **`race_result` is always required,** even when every pace is overridden: check W-8 compares an overridden threshold pace with the derived one.
- **Overrides per week:** `easy`, `quality`, `long_run_km`, `note`. *Owner:* notes for special weeks are wanted (e.g. *holiday*). There is no label override (D-026).
- Km in the load and in overrides are whole numbers, as printed on the sheet.

### D-026 Phase labels are derived, never typed
*Owner:* labels should not be arbitrary; rather none than random ones. The phase column shows only labels the compiler derives from the phase:
- general build weeks, deloads included → *build*;
- the race-specific block → the race type: *10 km*, *half*, *marathon*, *ultra*; *specific* when the race is not that distance (amended by D-042);
- the taper including the race week → *taper*;
- recovery after a race → *recovery*.

Not configurable. *Supersedes* D-021 (base / strength / volume by position).

### D-027 plan.json contract
The fields are documented in PLAN §4. Every value the sheet prints is computed in Python, including each day's printed date and whether it is a race day (D-012); the template does no date arithmetic. Days are always 7 per week, `null` after the plan ends. `schema_version` marks the version of the contract. Warnings are structured (`code`, `week`, `message`) and not printed on the sheet.

---

## Proposed in session S4, agreed in S5 (13 Nov 2026)

### D-028 Sheet fonts and drawing values (T-08) — Agreed
- **Fonts:** *Libertinus Serif* for the calendar, titles and footer; *DejaVu Sans Mono* for the prescriptions (ER, QR, LR). *Changed by D-048:* the whole table in the mono, the serif for words. Both ship inside the `typst` package, so the sheet looks the same on every machine. The reference was made in Excel with a Garamond-like serif; its font is not redistributable and not present on every machine.
- **Line weights (D-024):** outline 1.5 pt black; group 0.75 pt black (*D-048:* 1.2 and 0.6 pt); hairline 0.25 pt, 55 % grey. They are named constants at the top of `src/ttg/plan.typ` (moved there in T-09, D-035). The 10 km marks, the month boundaries and the 80 % marker (removed by D-045) share the group weight; the phase boundaries use the group weight in the phase column only.
- **Geometry:** the gauge box is at most 1.2 mm wide (96 mm for 80 boxes; owner's request, 13 Nov 2026: smaller gauge, wider calendar) and shrinks further until the table fits the page width (A4 landscape, 8 mm margins). Day cells are 10 mm wide. Rows are 6.4 mm and shrink so that long plans stay on one page.

*Owner, S5:* agrees with the printed look, the greys and the weights, and with this decision as written. Phase boundaries keep the group weight (an addition to D-024's list).
- **Long plans (owner, S5):** rows never shrink below 3.7 mm, so the text clears the lines and the cells can still be coloured by hand. Up to about 40 weeks the sheet stays on one page; longer plans continue on a second page with the header repeated (amends R-1 for those plans). At 52 weeks the rows would otherwise be 2.9 mm.

---

## Agreed in session S3 (13 Nov 2026)

### D-029 Phase layout: what gives way, calibrated lengths, calendar edge cases
Proposed by the architect, agreed by the owner. Details and sources in `TRAINING_MODEL.md` §5.
- **Compression order between two races:** build weeks → the later race's specific block, down to 0 → the earlier race's recovery, down to 1 week → the later race's taper, down to the race week → the earlier race's recovery, down to 0. Each block is shortened only as far as needed. *Changed from the first draft*, which stopped the specific block at 1 week and cut the taper first: a single week of race-specific work between two races builds little, a taper week clearly pays.
- **Short plan before the first race:** the same priority. The taper is kept first, then the specific block; build weeks get what is left.
- **Warnings:** one per shortened block, emitted by the layout: W-1 when the previous race is the cause, W-2 when the plan starts too late. T-07 does not recompute them.
- **Default lengths calibrated:** unchanged except the recovery after a half marathon, 1 → 2 weeks.
- **Calendar:** a week belongs to the month of its Thursday (ISO 8601). A race's week is the week of its first day; the plan ends on the last race's last day, so a multi-day race running from Sunday into Monday adds a short last week. Without `start` or `weeks`, the plan starts next Monday, or today if today is a Monday. Two A or B races in the same week share one race week, the earlier race gets no recovery, and W-1 warns.
- `weeks = N` gives a plan of exactly N weeks, ending with the week of the last race day.

---

## Session S5 (13 Nov 2026)

### D-030 Week expansion rules (T-06)
How `ttg.expand` turns phases into weeks. The numbers are named constants in `ttg.race_plan` (`ttg.expand` until T-39), `ttg.long_run` and `ttg.sessions`; sources in `TRAINING_MODEL.md` §4 and §6.

*Agreed with the owner in S5:*
- **No overrides only to copy the reference.** `seasons/2026.toml` keeps the overrides of S1; every other difference from the reference sheet is listed in `tests/test_golden_2026.py` with its reason (amends the plan in D-020 and `TRAINING_MODEL.md` §4 to override the 2026 deload depth).
- **Build cap:** build weeks grow the long run only up to 75 % of the race's cap; the race-specific block grows it to the full cap. Without it, a 32-week marathon plan would hold 32 km for 17 weeks.
- **Restart after a race:** the first loading week after a race starts the long run at 75 % of the previous peak, but never above the next race's build cap. That is how a big race is accounted for: after the 40 km ultra peak the marathon block restarts at 24 km, not 30. *Owner:* asked whether this could be configurable; a week override already covers a one-off, so no new field.
- **Races in planned km:** a C race counts its distance (it is training load); an A or B race does not (as in the reference; a 101 km ultra would also swamp the gauge). In plan.json a C race up to 10 km is a quality run of type `race`; an A or B race, or a longer C race, is the long run (`km` 0 for A or B).
- **A C race from the half marathon up replaces the long run**, and that week has no quality run: the race is the week's long, hard effort. A C race up to 10 km replaces the quality run (D-017). Neither advances the progression it replaces. *Coach, S5:* a half marathon plus a 21 km long run in one week (test-2027 week 5) is two long efforts; tune-up races of that length take the long run's place.
- **The I progression holds within Daniels' limit**: at most the lesser of 10 km and 8 % of the week at I pace (source 11), in whole km, like T at 40′. Without it, test-2027 reached 6 × 5′ (7 km in a 60 km week).
- **Which race:** a race cell prints its distance, `RACE 21 km` (amends D-018's bare `RACE`); the footer lists the races: `races: Half marathon 4 apr (C); …`. The note column is too narrow for names.
- **A C race inside a recovery block warns** (W-1): racing returns sooner than the recovery allows. Overrides that bring back quality are taken as is.
- **The long run may plateau at the build cap** in long plans (test-2027: 24 km in weeks 9–24). *Coach, S5:* that is a maintenance long run in a long base period; the deloads give the variation, and the growth resumes in the race-specific block. No change. *Checked against sources afterwards (owner's question):* holding a load for weeks before raising it is Daniels' own advice (about four weeks per step, source 25); 24 km at 5:37 is 2 h 15, inside his 150-minute long-run limit (source 25). As a share of the week (41–44 % of 55–59 km) it is above Daniels' 25–30 %, which is a property of 4 runs a week (D-016) and is policed by W-4 at 50 %, not of the plateau.
- **Overrides change only their own week.** Later weeks, the deload and the taper are computed from the rules, not from the overridden values (2026: the taper reduces from the computed 35 km peak, not from week 14's 40 km override). *Owner:* "if I want it to affect the other weeks, I should override them too."
- **Long-run growth stays +2 km per loading week.** *Owner:* "the growth should be around 10 %?" The 10 % rule is about weekly volume, and its only randomised trial found no fewer injuries (Buist et al. 2008, source 21); long-run guidance is usually an absolute 1–2 miles a week (source 22). A percentage would put the biggest steps near the peak. The weekly 10 % stays a warning (W-3). *Open:* the owner may still prefer 10 %; it is one function (`long_run.grow`).

*Proposed in the T-06 pull request; agreed by the owner when merging (S5):*
- **3:1 cycle:** a deload after every three consecutive loading weeks (build or specific); any taper, race or recovery week restarts the count. This places 2026's deloads in weeks 4, 8 and 12, and none in the two marathon weeks after the recovery. "Counted from the plan start" (`TRAINING_MODEL.md` §4) would have put one in week 20.
- **Quality rotation:** each type keeps its own progression for the whole plan; a rotation (build H → I → T, which the ultra block continues; I/T for 10 km) continues where it stopped. A C race takes the quality run's place without advancing the rotation.
- **Taper:** in the weeks before the race week, the quality run is T 6 × 1 km and the long run is 60 % of the peak since the last race in the week just before the race week, 75 % earlier. No MP km in the taper's long run. Race week: strides (D-033); the race replaces the long run.
- **Recovery:** easy runs only in the first week; later recovery weeks add a long run of one easy-run length (2026's 12 km "flush").
- **MP cap:** at most 90 minutes at marathon pace in one session (Daniels), for both the MP repeats and the MP km of a long run. A 6-week marathon block would otherwise reach 8 × 3 km.
- **A long run is never shorter than an easy run** when it is reduced (deload, taper, restart).
- **Last column:** the planned km in build, deload and specific weeks; the words *taper*, *race*, *recovery* otherwise, as on the reference sheet. A `note` override replaces either.
- **Notation:** `MP: 3x3 km` with a colon, like every other session (the reference printed `MP 3x3 km`).

### D-031 Checks W-3 and W-7 (T-07)
- **W-3 compares easy runs + long run**, not the total planned km. *Owner, S5:* agreed. On the total, 2026 warned in weeks 2, 6 and 10 only because the rotation moves from hills (estimated 6 km) to intervals (10 km); now it warns only for week 14, the 40 km long-run override.
- **W-7 is compared in whole km**, the sheet's precision (D-025). *Agreed (owner, merging #14).* 2026 week 2 (I 5 × 3′ = 3.53 km against 8 % of 44 km = 3.52 km) no longer warns over 0.01 km. The I progression holds within the same limit (D-030), so W-7 fires only for overrides; test-2027 has no warnings.
- 2026 warns W-8, W-4 (weeks 13, 14), W-3 (week 14) and W-1 (week 23). The ticket expected W-4, W-8 and the shortened specific block; W-3 for week 14 is the override's jump and is kept.
### D-032 No colour legend on the sheet
*Owner, S5:* the sheet is otherwise black and white, so a legend of coloured swatches is out of place. The colour scheme of D-007 stays the runner's own; the sheet and plan.json no longer carry it (`footer.colours` removed from the contract).
*Dropped (S6, D-036):* the optional coloured print (ER, QR and LR columns tinted in the colours of their runs, ticket T-13) will not be built.

### D-033 Coach review of test-2027 (T-06)
*Owner, S5:* agrees with test-2027 on condition that an experienced coach would approve it. The coach approves the structure (periodisation, 3:1 deloads, capped T, I and MP work, a 10 km tune-up five weeks out, two-week taper) and changes three rules, agreed by the owner:
- **MP long runs alternate with plain long runs** in the marathon-specific block: MP km (6 → 8 → 10 …) in every other long run; deloads don't count in the alternation. The MP long run is one of the hardest sessions of a marathon plan, and the block also has a weekly midweek MP session; without the alternation test-2027 weeks 29–30 held 27–32 km at MP in 76–79 km weeks (35–40 %). Pfitzinger's schedules alternate MP long runs with plain ones (source 23), and coaches advise alternating them to limit injury and overtraining risk (source 24). The MP stimulus stays weekly through the midweek session.
- **No MP km in a tune-up race's week:** the C race is that week's hard effort. The alternation goes on after it.
- **Race week keeps strides (S)** instead of no quality run: the legs stay sharp, and the race week holds 24 km instead of 18 (about 30 % of the peak; guidance 40–50 %, source 8). Pfitzinger's final weeks keep short runs with strides (source 23).
- Not changed: in a long plan the weekly volume stays flat during the build (test-2027: 55–60 km for about 20 weeks). That is a maintenance base, a consequence of the plan's length and of fixed easy runs (D-022), not of the rules.

test-2027 is frozen as the snapshot `tests/fixtures/plan-test-2027.json` with these rules.

### D-034 Pace legend lists S and H (typography and two wordings changed by D-047)
*Owner, S5:* the legend missed the strides run. The legend now lists every session code printed in the table: `ER`, `S` (e/2 km easy with 6 × 20″ fast, relaxed strides, TRAINING_MODEL §1), `H` (hard uphill effort, jog down; effort-based, no pace, D-015), `I`, `T`, `MP`, `LR`.

---

## Session S6 (13 Nov 2026)

### D-035 Command line output and template location (T-09) — Agreed
*Owner, 13 Nov 2026 (S6): agreed in the T-09 pull request.*
- **Output folder:** `ttg build SEASON.toml` writes `plan.json` and `plan.pdf` into `out/<season file name>/` (git-ignored); `-o DIR` writes them straight into `DIR`. *Why:* a fixed `out/` would let a second season silently overwrite the first. *Amended by D-046:* `out/` is next to the season file, not in the folder `ttg` is run from.
- **Exit codes:** 0 when built, with or without warnings; 1 for an input error (invalid season file or an unreadable one), with nothing written; 2 for a command-line usage error (argparse). Warnings and errors go to stderr, the written paths to stdout.
- **The Typst template lives in the package:** `templates/plan.typ` became `src/ttg/plan.typ`, declared as package data, so a wheel or a non-editable install renders as well. The `templates/` folder held only the prototype's page afterwards (removed in T-10).

### D-036 No website and no coloured print — Agreed
*Owner, 13 Nov 2026 (S6):* both optional goals are dropped, not just postponed.
- **No website.** The tool stays a command-line tool. The README describes clearly how to set it up on one's own computer instead. Dropped: ticket T-11 (website spike) and question Q-6; D-002 and R-6 no longer mention a website.
- **No coloured print.** Dropped: ticket T-13 (D-032's optional tinted columns). The sheet stays black and white; the colouring is the runner's own, by hand (D-007).
- **What stays:** the pure core (D-013) is kept for its own reason, easy testing. `schema_version` in `plan.json` (D-027) stays as the contract's version marker between expand and render. The fonts of D-028 still ship inside the `typst` package, so the sheet looks the same on every machine.
- Ticket numbers T-11 and T-13 are retired, not reused.

---

## Session S7 (13 Nov 2026): review (T-14)

### D-037 plan.json version 2; bands per phase and per page — Agreed
*Owner, S7: asked for the review's findings to be fixed.*
- **`weeks[].phase`:** the phase's number on the sheet, from 1. The template groups the phase column by it instead of by `phase_label`, so two adjacent phases with one label (two back-to-back tapers) keep their own bands and the boundary between them.
- **`gauge.km_per_box` is dropped:** D-019 fixes one box per km and the template never read it.
- `schema_version` is 2 (D-027).
- **A band continued on the next page is cut at the page break,** so both pages show its label. The template reads the page of each week row from Typst's previous layout pass; cutting moves no row, so the layout converges. Since T-14 the bands are also breakable: before, a band longer than a page pushed the table onto page 2 and cut off its last weeks.

### D-038 An override cannot replace a race — Agreed
*Owner, S7 (Q-9).* `long_run_km` in a week whose long run is a race (the race week, a C race from the half marathon up) and `quality` in a week whose quality run is a race (a C race up to 10 km) are input errors naming the override, e.g. `overrides.23.long_run_km: the long run of week 23 is the race "Marathon", which cannot be overridden`. Before, the race vanished from its cell while its day stayed bold. The week's other cells can still be overridden.

### D-039 W-4 and W-5 skip a race in the long run's place — Agreed
*Owner, S7 (Q-10).* A race is not a long run: a 50 km C race in a marathon plan warned "long run of 50 km above the 32 km cap". W-1 still warns about a race in the wrong place (a recovery block, the same week as another race).

### D-040 Lint and type checks in CI — Agreed
*Owner, S7: asked for the review's findings to be fixed.* `ruff check`, `ruff format --check` (120 columns) and `mypy --strict` on `src` run in CI before the tests. `ruff` and `mypy` are pinned development dependencies, like `typst`: a new release can add rules and break CI unannounced. The checks found no bugs, but required fields in `spec` and the optional repetitions of `Session` were typed as optional; both are now narrowed explicitly.

---

## Session S7: hilly races (T-15)

### D-041 Hilly races lean their specific block into hills — Agreed (owner merged PR #20)
*Owner, S7 (Q-8):* keep the race type by distance; add a "hilly" marker that leans into hill repeats, adjusted as an experienced coach would.
- **Input:** `[[race]] hilly = true`, default `false`, not on C races (they have no specific block). *Hilly* means climbs, not a steady pace, decide the effort, as on a trail or mountain course; a rolling road marathon is not hilly. A boolean and not an elevation in metres: elevation stays parked (Q-7), and a threshold in m/km would be a number without a source.
- **Rule:** the race keeps its type, phase lengths, caps and taper. In its race-specific block every other quality run is hill repeats (H); the others are the race's own intensity with threshold instead of marathon pace: H → I → H → T for 10 km and ultra, H → T for half and marathon. No MP km in its long runs. Details and sources in `TRAINING_MODEL.md` §4.
- **The hill session itself is unchanged** (limited later to 2′ reps, D-043). Its progression lengthens the efforts (1′ → 2′ → 4′) and runs twice as fast in the block; its jog down gives the small downhill dose that is enough (source 26).
- **The footer marks the race:** `Trail 10 oct (A, hilly)`, so the block's hills are explained on the sheet.

*Owner's question: should every race have the H → I → T progression?* *Coach:* every plan already runs it through its build weeks. In the race-specific block a flat race narrows to its own intensity: specificity, the final phase is the race-specific one (sources 16, 30). Hills there would take the place of the flat race's most specific session, marathon pace above all. So no; `hilly` is the switch for races where hills are the specific demand.

*Owner's question: how wrong is it to train for a hilly race without hills?* *Coach:* less wrong than it looks for the climbs: uphill running is mainly aerobic, and Koop's last word is that fitness matters most (source 26). The descents are the gap: they are muscular, so the quads need some downhill running, but a little goes a long way. A 30 km long run with 1,600 m of climbing is not needed; see `TRAINING_MODEL.md` §4 for what to do without hills.


### D-042 A specific block names a distance only when the race is that distance — Agreed (owner, S8)
*Owner, S8:* "nothing that isn't a marathon should be labeled marathon. It could say something like *specific*." The race type still comes from the distance (D-041 keeps that): a 30 km race trains as a marathon. Only the label changes. The race-specific block is labelled *10 km*, *half* or *marathon* when the race is within 0.1 km of that distance (the classification's slack, `TRAINING_MODEL.md` §5), *ultra* for any race beyond a marathon (an ultra is any distance beyond a marathon), and *specific* otherwise: a 5 km, 15 km or 30 km race. *Amends* D-026. Both reference seasons keep their labels.

### D-043 Hill repeats: reps of at most 2′, at most 20′ of effort; warning W-9 — Agreed (owner, S8)
*Owner, S8:* add a cap (the T-15 check found 9 × 4′, 36′ of hard climbing, in a 52-week hilly plan, and the rule would go on to 5 × 8′); "we should never get past 2 minutes of uphill running"; an override past the limits warns.
- **Rep length, at most 2′ [owner].** The progression stops lengthening the reps at 2′ and holds at its last step within the limits: 6–9 × 1′ → 5–9 × 2′, held at 9 × 2′. *Coach:* a sound choice. Hill repeats stay short, hard strength efforts. 2–4′ reps would be VO₂max work (source 31), which the I session already covers, and longer climbs belong to the long run's route (D-041).
- **Total, at most 20′ of effort [source 31, 32]**: time at hard effort in one session tops out around 15–20′ (Koop), and long-hill sessions total 15–20′ of climbing. The progression stays below it (9 × 2′ = 18′); it bounds overrides such as 12 × 2′.
- **W-9:** an H session past either limit warns, naming the limit: `hill repeats: reps of 4′ (at most 2′) and 24′ in all (at most 20′)`. Only an override can pass them, as with W-6 and W-7. Reps given in km are timed at easy pace, as the km estimate counts hill efforts.
- Both reference seasons are unchanged (2026 peaks at 10 × 1′, test-2027 at 6 × 2′).

### D-044 Band labels fit their bands; short forms for short phase bands — Agreed (owner, S8)
*Owner, S8:* "*recovery* is too long of a word and it overlaps." The labels were printed at 8 pt whatever the band's length: *recovery* is 10.1 mm, a two-week band in a plan longer than about 26 weeks is shorter, and a one-week band (the recovery after a 10 km race, a B half's taper) is 2.5–5.2 mm.
- **Every band label shrinks to fit its band**, with 0.6 mm clear of the lines at each end; one that fits keeps 8 pt. On the reference sheets only test-2027's one-week *oct* changes, 8 → 7.7 pt (it ran over its lines before); every other label stays at 8 pt.
- **Below 5 pt, a phase band shows its short form** (owner's choice over an empty band or tiny text): *bld.*, *spec.*, *tap.*, *rec.*, *10k*, *half*, *42k*, *ult.*, shrunk to fit as well (about 5 pt in a one-week band at the smallest rows). Race types by distance, not *mar.*, which would read as March next to the month column. Months have no short form; three letters shrink at most to about 4 pt.
- **Where the logic lives:** the short forms are printed text, so Python computes them (D-012): `plan.json` gains `weeks[].phase_short` and is `schema_version` 3. Which of the two the band shows depends on the band's printed length, which only the template knows, so the template chooses, like it groups the bands (PLAN §4).

### D-045 No 80 % marker on the gauge; the success rule reworded — Agreed (owner, S8)
*Owner, S8:* "I don't like the 80 % marks"; the sentence should be different, "something like *Week counts as fully done when completed at least on 80 %*".
- **The gauge has no 80 % marker.** Each row keeps its 1 km boxes and the 10 km marks. `weeks[].box_80pct`, which only placed the marker, is dropped: `plan.json` 4. *Amends* D-019 and D-024 (the group weight no longer draws the marker).
- **The success rule stays (D-006), in the footer only:** "A week counts as fully done at 80 % of its planned km." The 80 % comes from the same constant as before, `SUCCESS_SHARE`.

### D-046 The default output folder is next to the season file — Agreed (owner, S8)
*Owner, S8:* the place where the PDF is generated depended on the folder `ttg` was run from; it should always be the same. `ttg build SEASON.toml` now writes into `out/<season file name>/` in the season file's own folder: `seasons/2026.toml` → `seasons/out/2026/`, from any working folder. Next to the season file and not in the repository's `out/`, because the tool also runs installed outside a checkout (D-035), where there is no repository folder to find. `-o DIR` keeps meaning `DIR`, relative to the working folder as usual. `out/` at any depth is git-ignored. *Amends* D-035.

### D-047 A quiet footer — Agreed in principle (owner, S8); revised after the owner's review
*Owner, S8:* the legend should look minimalistic, and it wasn't pleasing. It read `ER=5:30 [easy]; S=6 km + 6×20″ [easy, with fast relaxed strides]; … I=4:15+2' [hard]; …` in one dense line.
- **Hierarchy by type, no grey** (owner: grey separators blended with grey descriptions; the designer's rule: let weight and style carry the order, and make separators a different kind of mark from text). The key bold with a colon, its value roman, its description italic.
- **Pace legend:** **ER**: 5:30 *easy* | **S**: 6 km + 6×20″ *fast, relaxed strides* | … Same entries and order as D-034; no `=`, brackets or semicolons.
- **Races:** the dates first, bold, like the codes (owner: "do something about the dates"), the name roman, the priority italic: **28–29 aug**: Beskydská sedmička *(B)*. The dates make the line self-explanatory, so it has no *races* label. `footer.races` entries are `{dates, name, details}`: `plan.json` 5.
- **Separators:** a thin black vertical rule (0.4 pt, 2 mm each side) between the entries of every footer line. Tried and dropped on the way: wide spaces (too roomy), grey dots (invisible), a grey `|` (blended with the grey text), a map-like key with a column per session (owner: messy).
- **Two texts in `plan.json`:** the recovery is written `4:15 + 2′ jog` (it was `4:15+2'`, a straight quote next to the strides' `″`), and the strides' description is *fast, relaxed strides*: the S code and *6 km* already say it is an easy run. The snapshots change only in these values and in the race entries.

### D-048 Sheet redesign: the table in the mono, lighter structure — Agreed (owner, S8)
*Owner, S8:* asked what an experienced designer would change; chose among rendered variants (a light all-white "designer pass" was too subtle; a black header bar lost to light fills).
- **Data in the mono, words in the serif.** The whole table is *DejaVu Sans Mono* (the only bundled mono): calendar, week numbers, bands, prescriptions, the note column (7 pt, in a column 1 mm wider, so `recovery` fits). Every character has one width, so `H`, `I`, `T`, `S` line up like the figures (owner: the serif aligned the figures, not the letters). The title and the footer's words stay in *Libertinus Serif*; the footer's codes, paces and race dates are in the mono at 88 % of the text size, matching the serif's x-height, so they read as the table's. *Amends* D-028.
- **Notation:** `H: 6×1′`, `MP: 3×3 km`, `6×20″`, `+ 2′ jog`: the multiplication sign and primes, in the table and the legend alike (named constants in `ttg.export`). The golden test reads the reference's `6x1'` in this typography. *Amends* D-018.
- **Lighter structure:** the outline 1.2 pt (was 1.5) for the frame and the header separator only; the group weight 0.6 pt (was 0.75) for the boundaries between column groups, months, phases and the 10 km marks. Paler fills: the header row 90 % grey (was 85 %), the bands 94 % (was 88 %). Day names and the column codes regular, no longer bold. *Amends* D-024 and D-028.
- **Quieter week numbers:** 40 % grey, regular; the dates are what is coloured.
- **The title** is 14 pt (was 20 pt) and starts at the table's left edge.
- **Band labels in the direction that fits best:** a label is set rotated along its band, or horizontally across it, whichever gives the larger size. In the mono a short form rotated in a one-week band would be about 3 pt; horizontal it is 5.6 pt (owner's suggestion). Longer bands stay rotated. *Amends* D-044.
- 40 weeks still fit one page, 60 weeks two. The snapshots change only in the session notation.

### D-049 The table's text shrinks with its rows — Agreed (owner, S8)
*Owner, S8:* the font should be a bit smaller for long plans, a 40-week plan as the example. Rows shrink from 6.4 mm (up to about 22 weeks) to 3.7 mm (about 40 weeks, D-028); at 3.7 mm the 8 pt mono's descenders touched the lines. The table's text now shrinks in proportion to the row height: 8 pt at full rows, 7 pt at the smallest (a 30-week plan: about 7.4 pt). Compared on the 40-week plan at 8, 7, 6.5 and 6 pt: 7 pt clears the lines and still reads easily. The note column, the gauge labels and the band labels' largest size follow it; the title and the footer keep their sizes. `plan.json` is unchanged.

---

## Goal times, ultra rules, advanced (T-42) — Agreed in chat (owner, 17 Dec 2026); numbers ours, to be reviewed

### D-081 The site and README say what the tool is not
The tool computes a plan; it promises no result and its warnings are not complete. Said on all four pages and in the README.

### D-082 Ultra rules
Longer recovery from 80 km, no intervals just after a big ultra (50 km or more) or just before a hilly one, and W-14/W-15. *Owner:* every training helps every race, so only intervals are limited; a short long run warns and never overrides the safe increase.

### D-083 Paces move towards `[[race]] goal_time`
New input, optional. *Owner:* paces should progress from the current ones to the goal ones, and be written under the plan, since a printed sheet can't be updated. Without it nothing changes. Manual paces stay fixed. Details in `TRAINING_MODEL.md` §2. `plan.json` 7.

### D-084 `[load] advanced`
A flag beside `beginner`, not a `level` field, so existing season files stay valid. It changes only the MP km of marathon long runs.

### D-085 `hilly` is allowed on a C race
*Owner:* for simplification. A C race has no phases, so the flag changes nothing in the training: it labels the race on the sheet (`C, hilly`) and adds the hilly rule line. Supersedes the "not on C races" part of D-041.

### D-086 A long C race takes its week in the long-run build, which then continues from it
Checked 18 Dec 2026 on the 2027 season: a C race of half marathon or more in a loading week leaves the build one step (2 km) behind; one up to 10 km, or one in a deload week, changes nothing. *Owner, after the coach's view:* keep it. A hard race is not an easy long run, so the progression continues from the last long run actually run, not from the calendar. A short peak before an ultra is for W-14 to flag. Explained on the site.

### D-087 A build cap held for four loading weeks rises by a step
Checked 18 Dec 2026 on the owner's 2027 season: the long run sat at 24 km for 12 weeks before the marathon block. *Coach's view:* a long run held for about four weeks is absorbed and should rise (Daniels, source 25). **Rule:** every 4 loading weeks at the build cap add one growth step (2 km), up to 87.5 % of the race cap (marathon 28 km); the specific block still reaches the full cap. Constants `BUILD_CAP_HOLD_WEEKS`, `MAX_BUILD_CAP_SHARE` in `long_run.py`. The 2026 reference plan is unchanged; the test-2027 and intermediate/advanced profile snapshots changed. No new input.

### D-088 The printed page has no browser header or footer
*Owner, 18 Dec 2026:* the browser's print adds its own date, address and page number around the sheet. Chrome and Edge print them only in the page margin, so `@page` has margin 0 and the 8 mm margin is the body's padding in print (`generator.css`); the sheet sits where it did. Safari ignores this, so the hint under the sheet tells the reader to switch "Headers and footers" off. Not provable from a headless run (it never prints them); checked there that the sheet sits where it did, on every page (`box-decoration-break: clone` repeats the padding on a second page). `ttg build` already gives a clean PDF.

### D-089 The generator page takes a pasted season file
*Owner's idea, 18 Dec 2026, after the engineer's view:* the page saves the season file but could not read it back. A collapsed "I already have a season file" box with a text area and a file chooser builds the sheet from the text: `spec.parse_season_text` (the command line's own parser, so the same checks and line-quoted TOML errors), then `web.generate_from_text`; the file is shown back as pasted. It does **not** fill the form (a second reader of the file, with the form's texts and defaults, would be a large piece of code to keep in step with the parser) and does not touch the saved form; its errors appear in the page's message box without marking a form field. No new season-file field. Checked in headless Chromium with the page's JavaScript and the real Python behind a stand-in for Pyodide (the CDN is not reachable from the session), not in a real Pyodide.
### D-090 Given paces are the current fitness; `[paces] progress` switches the rise on or off
*Owner, 18 Dec 2026:* the model is: the race result sets the current fitness; a goal time sets the fitness to reach; a pace given in `[paces]` replaces the result's for that pace, so it is the current fitness for it; the paces rise by default; with no goal time nothing rises. *Replaces* the D-083 rule that a given pace stays fixed (`goal_time` was one day old; a file without it is unchanged, the 2026 reference plan is identical).
- **Moves:** a derived pace moves in VDOT as before; a given pace moves in seconds per km from its value to the goal's pace for it, in the same steps and weeks. A given pace already faster than the goal's stays (W-16 names it).
- **`[paces] progress = true|false`**, default true, the one new input; on the form a ticked box, ticked also in a form saved before it existed. False: no stages, the paces stay for the whole plan.
- **Warnings:** W-16 (goal no faster than the current paces, or more than one VDOT point per 6 weeks; a given pace's gap is counted in the seconds a point is worth), W-17 new (a goal that differs from the current paces while progress is off). W-16's old case, a given `mp` more than 10 s/km ahead of the result, stays.
- **Not done:** per pace different goal races for the given paces beyond the chain (each goal race moves them on from where the last left them).

### D-091 A goal time is allowed on hilly races, not on ultras
*Owner, 18 Dec 2026.* **Coach's view:** training paces come from fitness, not from the course, so a hilly marathon needs the same paces as a flat one; what a hill changes is the finishing time. A goal time given for a hilly course therefore points at *less* fitness than it needs (3:20 on hills is a fitter runner than 3:20 flat). We have no source for a conversion, so none is made: the file says to give the time you would run on a flat course, and the site says the same. Ultras stay out: no pace model reaches them. The earlier check `hilly → error` is removed; C races and beginners are still refused.

### D-092 The generator page is tested in a real browser
*Owner agreed, 18 Dec 2026.* The page's JavaScript had no tests beyond "every field has a control". `tests/test_page.py` drives both language pages in headless Chromium (Playwright, pinned in the dev extras; CI runs `playwright install --with-deps chromium`): the form, the pasted file and its errors, the file chooser, the `progress` box. **Boundary:** Pyodide is replaced by a stand-in whose two functions call the real `ttg.web` over local HTTP, because its CDN is not something CI should depend on; so the page's JavaScript and the Python are both real, and Pyodide loading the wheel is not tested. Without Playwright installed the file is skipped. It does not test print headers (a real print dialog is not scriptable).

### D-093 The sheet can be printed in Czech: `[sheet] language`
*Owner, 21 Dec 2026: Czech readers are a real audience, so everything is translated; the glossary below was accepted.* New field `[sheet] language = "en" | "cs"`, default `"en"` (the form preselects the page's own language). All sheet texts live in `src/ttg/texts.py`, one `Texts` record per `Language`, so `export` picks a record and the renderers (Typst, `sheet-render.js`) only print what `plan.json` carries (D-012): `plan.language`, `plan.labels` (weekdays, note header), month names, phase labels and legend words. The English record is the former constants unchanged; the 2026 reference plan differs only by the additive `schema_version` 8, `language` and `labels`.
- **Glossary (owner-approved):** lehký běh, trénink intenzity, trénink prahové hodnoty, vyladění, zotavení, blok zaměřený na závod; short phase labels zák./stav./spec./vyl./zot./udr.
- **Three steps:** (1) sheet labels, default rules, footer (T-54); (2) warnings as message templates with a catalogue test that both languages have every key and the same placeholders; (3) errors likewise. Until then warnings and errors stay English and the pages say so.
- **Caveat:** the Czech strings were drafted by the engineer, not by a native proofreader; the owner has not read each one.

*Part 2 (T-55):* a warning is a `Message` (catalogue key plus values), built by the checks and rendered by `messages.render` in the sheet's language; `messages_en.py` and `messages_cs.py` are the catalogues, and `tests/test_messages.py` requires the same keys and placeholders in both, every key used, and the Czech plural forms (1, 2–4, 5+). Czech decimals use a comma. `PlanWarning.message` stays as the English text. The CLI prints warnings in the sheet's language; `plan.json` carries them in it too. Errors (part 3) are still English.

### D-094 Three levels; the advanced level is more than marathon pace
*Owner, 22 Dec 2026:* the form hid `advanced` behind "Experienced marathoner" and the levels were not one idea. **Form:** one choice, Beginner / Intermediate / Advanced (`load.level`), which sets the season file's existing flags `beginner` and `advanced`; the file format is unchanged (D-093's rule). A form saved with the old flags is read back as a level. **Advanced now:** (1) a second quality run when `runs_per_week >= 5`, shown in an extra column QR2 (plan.json schema 9: `second_quality`, `weeks[].quality2`); (2) easy-run cap 12 km; (3) the marathon-pace long runs of D-084. Same safety limits as intermediate. **Rules chosen (own defaults, source 23):** T beside the first run, I beside a T; strides in deload, taper and race weeks; total runs a week unchanged, so one easy run fewer. No warning when advanced changes nothing (a W-18 was written and removed at the owner's request). **Not done:** a medium-long run, a three-week marathon taper (not checked against a source), more than two quality runs.

*Part 3 (T-57):* `SeasonError` carries a `Message` (`path: problem`, the path being the field), so every error in `spec`, `calendar`, `overrides` and `web` is in both catalogues; `str(error)` stays English, `error.in_language(language)` renders. The language is the file's or the form's `[sheet] language`, read with `spec.peek_language` before validation (English if it cannot be read, e.g. for a broken TOML file). The TOML parser's own detail and operating-system file errors are not translated. Pace and time parsers raise typed errors (`PaceFormatError`, `PaceZeroError`) so spec can choose the message.
