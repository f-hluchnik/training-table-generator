# Training model

The training rules the compiler applies, with sources. Each rule is marked:

- **[source]**: established coaching guidance, with a reference (§10).
- **[2026]**: taken from the owner's 2026 plan.
- **[default]**: our own choice, to be checked in the ticket that implements it.

Every number here becomes a named constant in code, with the same tag (CLAUDE.md §3).

## 1. Vocabulary

| Code | Session | Notes |
|---|---|---|
| ER | easy run | easy pace |
| S | easy run with strides | *e*/2 km with e.g. 6 × 20″ fast, relaxed (4 × 20″ for a total beginner, §11); replaces the quality run in deload weeks |
| H | hill repeats | effort-based, no pace; recovery = jog down (≈ effort duration) [2026] |
| F | fartlek | effort-based, *comfortably hard*, then walk or jog as long; a beginner's intervals (§11, D-054) |
| I | intervals (VO₂max) | I pace, 2′ jog recovery [2026] |
| T | threshold intervals | T pace, 2′ jog recovery [2026] |
| MP | marathon-pace repeats | e.g. 3 × 3 km at MP [2026] |
| LR | long run | easy pace; optionally the last *n* km at MP, printed `28 km (10 MP)` (D-018) |
| RACE | the race | replaces the long run of its week |

## 2. Paces (D-005, D-015)

- **Input:** one recent race result. Defaults are derived with Daniels' VDOT model **[source 1, 2]**; any pace can be overridden.
- **MP:** defaults to the race-equivalent marathon pace; a goal pace overrides it.

- **Goal time** (D-083): `[[race]] goal_time` moves MP, T and I from the current VDOT to the goal's in at most 3 equal steps of at least 4 weeks **[default]**; the last starts with the race's specific block. Easy pace stays at the current fitness, and a pace given in `[paces]` is the current fitness for that pace: it moves in seconds per km from the given value to the goal's pace (a value already faster stays), D-090. `[paces] progress = false` keeps all paces and W-17 warns when a goal differs. More than one VDOT point per 6 weeks warns (W-16) **[default]**. A marathon goal is taken over 42.195 km.

Implemented in `ttg.paces` (T-03). The fractions of VDOT are named constants:

| Pace | Rule | Basis |
|---|---|---|
| Threshold | pace at 88 % of VDOT | **[source 1, 2]** |
| Interval | pace at 97.5 % of VDOT | **[default]**, fitted to the book (Daniels gives 95–100 %) |
| Easy | pace at 70 % of VDOT | **[default]**; Daniels' range is 59–74 % **[source 2]**, the book's range at VDOT 51 is 63–73 % |
| MP | pace of the race-equivalent marathon time | **[source 1, 2]**, D-015 |

**Verification against Daniels' tables (T-03).** I did not have the book. The values below are transcribed from secondary sources (sources 1 and 12); tests in `tests/test_paces.py`. Table values are whole seconds (per mile in the 2nd edition, per 400 m for I), so the comparison allows for rounding.

| Check | Table | Computed | Deviation |
|---|---|---|---|
| VDOT of the 5 km, 10 km and marathon times for VDOT 50, 55, 58 (2nd ed. table 3.1) | 50 / 55 / 58 | within 0.1 | none beyond the rounding of the times |
| M, VDOT 50 / 55 / 57 (2nd ed. table 3.2) | 4:31 / 4:10 / 4:03 per km | ≤ 1 s/km | none |
| T, VDOT 50 / 55 / 57 (2nd ed.) | 4:15 / 3:56 / 3:49 per km | ≤ 0.3 s/km | none |
| I, VDOT 50 / 55 / 57 (2nd ed., 93 / 87 / 85 s per 400 m) | 3:52.5 / 3:37.5 / 3:32.5 | +2.4 / −0.1 / −1.3 s/km | up to 2.4 s/km, the table's resolution (1 s per 400 m = 2.5 s/km) |
| M / T / I, VDOT 51 (4th ed. table 5.2, per km) | 4:27 / 4:11 / 3:51 | −0.4 / +0.1 / +0.1 s | none |
| E, VDOT 51 | 4:52–5:29 per km | default 5:02 | inside the range |

Not verified: the E pace beyond VDOT 51, the R pace (not used), and VDOT values outside 50–58. The formulas are the published Daniels–Gilbert equations, so the values should hold elsewhere in the usual range, but I have not checked them there.

Result for the owner's marathon, 3:30:02 → VDOT 44.5:

| Pace | Derived | 2026 plan | Comment |
|---|---|---|---|
| Easy | 5:37 (range 5:22–6:26) | 5:30 | inside the range |
| MP | 4:59 | 4:58 | spot on (raced 4:59) |
| Threshold | 4:40 | 4:30 | ≈ 10 s/km fast; it implies VDOT ≈ 46.6 |
| Interval | 4:18 | 4:15 | consistent; the first estimate here (≈ 4:17) used 98 % |

For comparison, Daniels' table for VDOT 51 gives M 4:27, T 4:11, I 3:51 per km **[source 1]**: T ≈ M − 16 s, I ≈ T − 20 s.

McMillan names the same intensities Endurance, Stamina and Speed, and also starts from a race result **[source 3, 4]**. His exact formula is not published, hence Daniels (D-015).

## 3. Week structure (D-016)

3–6 runs, default 4: one quality run, one LR, the rest easy runs (D-016). Easy runs are *e* each; in reduced weeks the last one is *e*/2. They do not grow (D-022), except towards a marathon (§4, D-059) and while the long run is more than half the week (§4, D-068). The weekly planned km is the sum of all runs (D-006). Quality-run km are estimated as follows **[2026, prototype]**: 10′ warm-up + reps × work + (reps − 1) × recovery + 10′ cool-down, everything at easy pace except the work itself (hill efforts also counted at easy pace). Reps given in km (MP repeats, T 6 × 1 km) count the km themselves, with 2′ easy recoveries. A strides run (S) counts as half an easy run, rounded up. A C race in place of the quality run counts its distance; an A or B race in place of the long run is not counted (D-030). All km are rounded to whole km, halves up. Implemented in `ttg.sessions` (T-05) and `ttg.race_plan` (T-06; in `ttg.expand` until T-39).

**Against the 2026 reference.** The sessions (type, reps, minutes) are reproduced exactly for weeks 1–3, 5–7, 9–11 and 14–15; week 13 is the override (rule: 9 × 1′, owner: 10 × 1′). The owner's quality km (second page of the reference) are hand estimates and deviate from the estimate:

| Session | Owner | Estimate |
|---|---|---|
| H 6–9 × 1′ | 8, 8, 9, 9 | 5.6, 6.0, 6.4, 6.7 (2.0–2.6 less) |
| I 5×3′, 6×3′, 5×4′, 6×4′ | 8, 9, 9, 10 | 8.6, 9.7, 9.8, 11.1 (−0.6 to +1.1) |
| T 3×8′, 3×10′, 4×8′, 4×10′ | 10, 11, 11, 11 | 9.7, 11.0, 11.8, 13.6 (−0.3 to +2.6) |

The test allows 3 km and pins the estimate itself. The hill km are low because the estimate counts the effort at easy pace and cannot know the route to the hill; no rule is added to reproduce the owner's numbers (D-020).

## 4. Phase kinds

### build (general preparation)
- **3:1 cycle:** three loading weeks (build or specific), then one deload week **[2026, source 6]**. Any taper, race or recovery week restarts the count, so the cycle runs on from the build into the specific block and starts afresh after a race (D-030).
- **Quality rotation:** H → I → T **[2026]**. Each type progresses each time it occurs **[2026]**:
  - H: 6×1′ → +1 rep each time; at 10 reps, halve the reps and double the duration; held at 9×2′: reps of at most **2′** **[owner, S8]** and at most **20′ of effort** in one session **[source 31, 32]** (D-043). In 2026 the owner wrote 10×1′ for the 4th occurrence, where this rule gives 9×1′; that week is an override in the reference season.
  - I: 5×3′ → 6×3′ → 5×4′ → 6×4′ → 5×5′ …, held at the last step within Daniels' limit for the week: the lesser of 10 km and 8 % of the week at I pace, in whole km **[source 11]** (D-030). A week too small even for the first step (3 runs of 5 km easy: 5 × 3′ is about 3 km at I in a 29 km week, past 8 %) gets fewer reps of it, down to 3 × 3′, still a VO₂max session **[default, coach S12; source 31]** (D-057); below that, W-7 warns.
  - T: 3×8′ → 3×10′ → 4×8′ → 4×10′ → 5×8′, held there by the cap of **40′ total at T** (tempo work is 15–40 min) **[source 5]**.
- **LR:** +2 km per loading week **[2026: +2–3 km]**, up to the build cap (§6); the cap stops growth but never cuts a longer starting long run. Coaches usually add 1–2 miles a week to the long run **[source 22]**; the "10 % rule" is about weekly volume and has weak evidence **[source 21]**, so it is only a warning (W-3). After a race the LR restarts at 75 % of the previous peak, at most the next race's build cap **[default, owner S5]**. A reduced LR (deload, taper, restart) is never shorter than an easy run **[default]**.
- **Easy runs:** regular (D-022).
- **Easy runs towards a marathon** **[owner, S13]** (D-059): for an A race of 42 km or more with 4 or more runs a week, two easy runs grow by 2 km, one after each deload, up to 10 km (8+8 → 10+8 → 10+10), only with `grow_easy_runs = true` (D-079). Steps are taken in build, specific and deload weeks only; taper and race weeks keep what was reached (D-074).
- **Easy runs while the long run dominates** **[owner, S14]** (D-068): in a loading week after week 1 whose long run is more than half the planned km, one km is added to the shortest easy run, up to 10 km a run, and kept from then on. A deload cuts its easy runs only as far as that share allows, never above a loading week's. Recovery weeks start from the season file again. Taper and race weeks keep the runs reached, grown towards a marathon (D-059) or here, and halve the last one **[owner, S14]** (D-074). The number of runs is the runner's; where it is too few, W-4 stays.
- **Easy runs do not grow by default** **[owner]** (D-079): growing the easy runs is only a mitigation of a long run that takes too much of the week, so it is opt-in with `grow_easy_runs = true`. Only then do the easy runs grow towards a marathon, while the long run dominates, in a beginner's plan (§11) and in a maintenance plan (§12). The long run grows as usual, so W-4 fires more often; a beginner's cap that depends on the easy runs (D-063) stays lower. Lighter weeks still shorten the runs, and W-13 suggests one more run a week once each easy run is longer than 10 km. No easy run grows past 10 km: an easy run has to be easy, and one more run is the remedy for more mileage.
- **Label:** *build*, for deloads too (D-026); a build block longer than 8 weeks is *base* but for its last 8 (D-073).

### deload (every 4th build week)
- Defined by its purpose: **no intensity** (the quality run becomes S) and a **shorter long run, 75 % of the last build LR** **[default]**. The easy runs are reduced (D-022).
- The weekly total is a consequence, not a target. With 2026's numbers it lands at about 70–80 % of the previous week, depending on the easy runs, which is inside the usual 10–30 % cut **[source 6, 7]**. No check polices it.
- The week still feels like rest: no intensity and a clearly shorter long run.
- 2026 cut to about 50–55 % (61 → 33 km). That is deeper than standard, which is acceptable but not the default; the golden test lists it as a difference (D-030).

### specific (race-specific preparation; content depends on race distance)

| Race | Quality run | Long run |
|---|---|---|
| ≤ 10 km | I and T alternating | capped lower (§6) |
| half marathon | T | — |
| marathon | MP repeats: 3×3 km, +1 rep a week **[2026]**, up to 4 × 3 km **[default, S13]** | every LR but a deload's ends with MP km, 6, 6, 8, 8 … **[owner, S13]** (D-060); Pfitzinger alternates instead **[source 23, 24]** |
| ultra | build rotation H → I → T (D-023) | toward the ultra cap |

The long run grows to the full cap (§6) only here. Marathon-pace work is capped at 90 minutes per session, for the repeats and for the MP km of a long run: Daniels' limit is the lesser of 90 min and 16 miles **[source 20]**. With 2026's MP (4:58) that is 6 × 3 km, past the repeats' own limit of 4, and 18 km. Deloads inside the block are as in build.

A flat race narrows to its own intensity here; the build weeks before it run H → I → T for every race. That is the principle of specificity: the final phase is the race-specific one **[source 16, 30]**.

**Label:** the race type when the race is that distance (*10 km*, *half*, *marathon*, within 0.1 km) or longer than a marathon (*ultra*); *specific* otherwise, e.g. for a 30 km race, which trains as a marathon (D-042).

**Hilly races (D-041).** A race marked `hilly` (a course where climbs, not a steady pace, decide the effort) keeps its type, phase lengths and caps, but its specific block leans into hills **[default, coach S7]**:

| Race | Quality run, in rotation | Long run |
|---|---|---|
| ≤ 10 km, ultra | H → I → H → T | as for the type |
| half, marathon | H → T | no MP km |

- Hill repeats every other week: the course's own demand. Koop runs most interval work uphill **[source 27]**; coaches make hills a staple of the last 12 weeks before a hilly marathon **[source 29]**.
- No MP work: a hilly course has no steady pace to rehearse (Q-8). Threshold keeps the aerobic work: uphill running is mainly an aerobic challenge, so that fitness carries over even when trained on the flat **[source 26]**.
- The hill session itself is unchanged: its progression already lengthens the efforts (1′ → 2′), and in the block it advances twice as fast, up to its limit of 9 × 2′ (D-043). Its jog down is a small downhill dose; downhill running is mainly a muscular challenge, and a little of it goes a long way **[source 26, 28]**.
- **Without hills nearby** (runner's advice, not a rule): the uphill effort works on an incline treadmill or any short rise. The descents are what flat training cannot give. Koop's options, best first: a 2–3 day camp in hilly terrain 4–6 weeks before the race; circuits of a short hill (about 15–90 m) 2–3 times a week for 4–6 weeks; a decline treadmill. He rates stairs and parking garages as weak substitutes **[source 26]**.

Elevation (vertical metres) is out of scope in v1 (Q-5); it stays parked (Q-7).

**Ultra rules (D-082)** **[default]**, for trained runners:
- An ultra of 80 km or more gets 4 weeks of recovery instead of 3 **[source 19]**.
- No intervals in the 3 weeks after an ultra of 50 km or more: threshold instead.
- In the last 4 weeks of a hilly ultra's specific block, hill repeats replace intervals.
- The long run grows as usual. A peak that stays short only warns (W-14); it is never forced up.

**Advanced (D-084, D-094)** **[default]:** with `advanced = true`:
- the MP finishes of marathon-specific long runs are 8, 10, 12 … up to 16 km **[source 23, 24]**, within the 90 min limit, instead of 6, 6, 8, 8 …;
- **second quality run** with `runs_per_week` 5 or more **[source 23: two quality runs a week besides the long run]**: T in every build, specific and bridge week (bridge at half the reps), I instead when the week's first run is T (in the specific block of a marathon the first is MP, so the second is T); each type progresses on its own count, within the same caps. Deload, taper and race weeks have strides (S), a recovery has none. The runs a week stay as given, so there is one easy run fewer;
- easy runs grow up to 12 km, not 10 (the cap keeps an easy run to about an hour);
- the safety limits (weekly ramp, long-run caps, T, I and hill limits) are the same as intermediate's. W-18 says when none of this applies (no marathon, fewer than 5 runs).

### taper (ends with the race week)
- **Marathon (2 weeks including race week):** about 70–75 % of peak volume, then 40–50 % in race week **[source 8]**. Intensity is kept short (e.g. T 6×1 km **[2026]**), and the last LR is about 60 % of the peak LR. 2026 did 69 % and 35 %: close to the guidance.
- **Rule for every distance (D-030):** each taper week before the race week has T 6 × 1 km **[2026]**, 4 × 1 km before a race under 42 km **[default, S13]** (D-062), and a LR of 75 % of the peak since the last race **[default]**, 60 % in the week just before the race week **[source 8]**, without MP km. The race week keeps strides (S) **[source 23]** (D-033).
- Lengths: see §5.

Taper, race and recovery weeks all use the reduced easy pair (D-022); the bridge week uses the regular pair (D-050).

### race week
The race replaces the LR and prints its distance, `RACE 42 km`; the footer lists the races by name (D-030). The quality run is strides (S) (D-033). The race day prints bold in the calendar, and the week's row ends on race day.

### C races (D-017, D-030)
A C race up to 10 km replaces the week's quality run. From the half marathon up it replaces the long run, and the week has no quality run: one long, hard effort a week **[default, coach S5]**. Either way the replaced progression continues the next week as if nothing happened, and the race counts in the planned km. A short C race's week has a plain long run, without MP km (D-033).

### recovery (after a race)
- **Week 1:** easy runs only, no LR.
- **Week 2 and later:** easy runs plus a LR of one easy run's length ("flush" in 2026, 12 km) **[2026]**.
- After that, the next phase starts with a bridge week (below).
- Pfitzinger uses a 5-week return-to-running schedule after a marathon **[source 9]**. Our recovery block is shorter because the next phase starts gently anyway. The rules put no quality run into a recovery block; a C race inside it warns (W-1). An override that adds quality is taken as is (D-030).

### bridge (the first week after a recovery block, D-050)
Going from recovery straight to full load (2027 test plan: 30 km → 54 km with T 5 × 8′, the top of the threshold progression) asks a lot of legs still recovering from the race, above all after a trail race's downhills. The first week of the next phase, build or specific, is a bridge **[default, owner and coach S9]**:
- **Easy runs** halfway from the recovery's to the full ones (10 + 5 → 10 + 8) **[owner, S14]** (D-070).
- **Quality run:** the session the progression gives that week, at **half its reps, rounded down** (T 5 × 8′ → 2 × 8′, MP 3 × 3 km → 1 × 3 km). The rotation and progressions advance as in any week of the phase. A gradual return after a race is standard (Pfitzinger's post-marathon schedule takes 5 weeks **[source 9]**); the bridge week itself and its 50 % are our default (owner's choice over strides).
- **Long run:** halfway from the recovery's long run to the restart (75 % of the previous peak, §4 build), without MP km; the next loading week runs the restart, and the MP finishes start after the bridge (D-070).
- **Not a loading week:** the 3:1 count starts after it, and W-3 does not compare it.
- With `recovery_weeks = 0` there is no bridge. A bridge between two close races takes a week of the next race's specific block (owner, S9: kept over the specific week; 2026 week 20).

## 5. Phase layout (D-009, D-029)

The compiler works **backward from each race** (A and B; C races only replace one quality run, D-017).

Default lengths in weeks, calibrated in T-04. A "2-week taper" in the sources is about 14 days before race day; here it is the race week plus the week before.

| Race type | Distance | Taper incl. race week | Specific | Recovery after |
|---|---|---|---|---|
| 10 km | ≤ 10 km | 1 **[source 14]** | 3 **[default]** | 1 **[source 15]** |
| half | ≤ half marathon | 2 **[source 14]** | 4 **[default]** | 2 **[source 15]** |
| marathon | ≤ marathon | 2 **[source 13, 8; 2026]** | 6 **[source 16]** | 2 **[2026; source 9 is longer, see §4 recovery]** |
| ultra | longer | 3 **[source 17, 18; 2026]** | 6 **[source 18]** | 3, from 80 km 4 **[source 19; D-082]** |

- **Race type** from the distance, with 0.1 km slack so that 21.1 or 42.2 count as a half or a full marathon **[default]**.
- **Taper:** the meta-analysis of Bosquet et al. found a two-week taper optimal **[source 13]**; coaching guides give 7–10 days for 10 km and 10–14 days for a half **[source 14]**. For ultras, coach-written 100 km plans use two taper weeks plus the race week **[source 17]**; Koop places the biggest training block 6–9 weeks before the race **[source 18]**, which leaves 3 weeks.
- **Specific:** Daniels' phases are 6 weeks each, at least 3 when time is short **[source 16]**. For 10 km and the half no source gives a separate length: our default.
- **Recovery:** Pfitzinger plans one recovery week after a key race and notes that 15 km or longer may need another week **[source 15]**. After a 100-mile race, at least 3–4 weeks **[source 19]**. After a marathon Pfitzinger uses 5 weeks **[source 9]**; ours is 2 because the following build starts gently (§4 recovery).
- **B races:** the default taper is one week shorter, never below the race week (D-017). An explicit `taper_weeks` is taken as is.

Placing the phases:

1. Each A or B race has a race week: the week of its first day. It is the last week of the taper.
2. Before the taper comes the race's specific block; after the race week, its recovery.
3. Between two races: recovery → build (if room) → specific → taper. Before the first race: build → specific → taper.
4. After the last A or B race (only when C races or a multi-day race extend the plan): recovery, then build.
5. Two A or B races in the same week share one race week: the later race's taper and specific block apply, the earlier race gets no recovery, and W-1 warns.

**When the weeks are too few**, blocks give way in this order (owner, S3). Each block is shortened only as far as needed, and each shortened block gives one warning: W-1 when the cause is the previous race, W-2 when the plan starts too late.

Between two races:
1. Build weeks (filler; no warning).
2. The later race's specific block, down to 0.
3. The earlier race's recovery, down to 1 week.
4. The later race's taper, down to the race week.
5. The earlier race's recovery, down to 0: the races are too close.

Before the first race: build weeks, then the specific block down to 0, then the taper down to the race week.

The taper stays ahead of the specific block: a week or two of race-specific work between two races builds little (Daniels wants at least 3 weeks per phase, **[source 16]**), while a taper week clearly pays **[source 13]**. When time is short, Daniels likewise keeps the final, race-specific phase ahead of the middle ones **[source 16]**.

2026 check: ultra (week 17) → marathon (week 23) leaves 5 weeks in between.
- **Defaults:** ultra B taper 2, recovery 4 (101 km); the marathon gets no specific block (step 2), with a warning.
- **2026 plan:** recovery 2 + specific 2, and a 3-week ultra taper although the ultra was the B race. The reference season overrides these two lengths; the specific block then shrinks to 2 weeks with a warning. The phase blocks match the reference sheet (base 1–4, strength 5–8, volume 9–14, ultra 15–17, pivot 18–21, race 22–23): build 1–8, ultra specific 9–14, taper 15–17, recovery 18–19, marathon specific 20–21, taper 22–23. Only the labels differ (D-026).

## 6. Long-run caps [default]

| Race | Cap | Basis |
|---|---|---|
| ≤ 10 km | 16 km | default |
| half | 21 km | default |
| marathon | 32 km | Daniels' long-run cap **[source 10]** |
| ultra | 40 km | **[2026]** |

The cap is reached in the race-specific block. Build weeks stop at 75 % of it (marathon: 24 km), so long plans peak near the race instead of holding the full cap for months **[default, owner S5]**. A build cap held for 4 loading weeks rises by one step (2 km), up to 87.5 % of the cap (marathon: 24, 26, 28 km) **[default, D-087]**. The cap of a week is that of the next A or B race (after the last one: the last one).

A long plan no longer holds one build cap for months: each four loading weeks at the cap add a step (test-2027: 24, 26, 28 km before the race-specific block). That fits Daniels' advice to hold a load for about four weeks before raising it, and 24 km at easy pace (2 h 15 at 5:37) stays inside his 150-minute long-run limit **[source 25]**. With 4 runs a week the long run is 40–45 % of the week, above Daniels' 25–30 % **[source 25]**; W-4 warns above 50 %, and `runs_per_week = 5` brings it near a third (D-016). The marathon's 32 km peak (3 h at 5:37) is at the upper end of the 2.5–3 h that summaries of Daniels give **[source 25]**.

Overrides above the cap are allowed and produce a warning.

## 7. Checks (warnings only, D-001)

| Code | Check | Threshold | Basis |
|---|---|---|---|
| W-1 | races too close | a block shortened because of the previous race, or two races in one week (§5); emitted by the layout | default |
| W-2 | plan too short | a block of the first A or B race shortened because the plan starts too late (§5); emitted by the layout | default |
| W-3 | weekly ramp | easy runs + long run +10 % over the previous week, both loading weeks (so not after a deload, taper, race or recovery). The quality km are left out: they are an estimate that swings with the session type (D-031) | common heuristic, weak evidence **[source 21]** |
| W-4 | long-run share | LR > 50 % of the planned week; on a third or more of the weeks, also one plan-wide advice (D-072); outside taper and recovery weeks it suggests letting the easy runs grow, `grow_easy_runs = true`, or with it set easy runs 1–2 km longer (D-067), and, once the easy runs are 10 km or longer, one more run a week instead, up to 3 easy runs (D-079) (40–50 % is normal with 4 runs a week; 2026 peaked at 54 %); not for a race in the LR's place (D-039) | default |
| W-5 | LR above cap | §6; not for a race in the LR's place (D-039) | §6 |
| W-6 | threshold volume | > 40′ at T in one session | **[source 5]** |
| W-7 | interval volume | > 10 km or > 8 % of the week at I in one session, compared in whole km (D-031) | **[source 11]** |
| W-8 | pace consistency | overridden T more than 10 s/km off the derived T | default |
| W-9 | hill volume | hill reps longer than 2′, or more than 20′ of hill effort in one session (D-043) | owner; **[source 31, 32]** |
| W-10 | quality run longer than the long run | in a build, specific or bridge week, the quality run's estimate (warm-up and cool-down included) above the long run; not in a taper, whose short threshold run may be longer (D-054); plan-wide advice as for W-4 (D-072) | default, coach S11 |
| W-11 | below a starting level | the first long run below what novice plans start from for the first week's target race: 10 km 5 km, half 6 km, marathon and ultra 10 km; suggests the beginner mode (D-054) | **[source 35, 36, 39]** |
| W-12 | a beginner's marathon base | a beginner's plan for a marathon or longer whose biggest week stays under 30 km; the beginner's only warning, worded to encourage (D-054) | **[source 43]** |
| W-13 | long easy runs | the easy runs of a week, fewer than 3 of them, each longer than 10 km; one warning from the first such week, suggesting one more run a week, `runs_per_week` + 1 (D-079) | **[owner]** |
| W-14 | short long run before an ultra | longest run since the previous A or B race under 25 km (race of 50 km or more) or 30 km (80 km or more) (D-082) | default |
| W-15 | intervals after an ultra | I within 3 weeks after a race of 50 km or more; only an override can do it (D-082) | default |
| W-18 | advanced unused | `advanced = true` with no marathon and fewer than 5 runs a week: the plan is the intermediate one (D-094) | **[default]** |
| W-17 | goal paces unused | a goal time differs from the current paces and `[paces] progress = false` (D-090) | default |
| W-16 | goal pace | a goal time needing more than 1 VDOT point per 6 weeks, or no faster than the current fitness; or a given `mp` more than 10 s/km faster than derived (D-083) | default |

A beginner's plan has only W-12 (§11). Warnings go to the command line, not on the sheet. Implemented in `ttg.checks` (T-07; W-9 since S8; W-10 to W-12 since S11, W-13 since S15); `ttg.expand` merges them with W-1 and W-2 from the layout, so `Plan.warnings` holds them all. The progressions stay within W-6 and W-7 (T at 40′, I within Daniels' limit, D-030), so those two fire only for overrides, and W-7 also for a week too small even for I 3 × 3′ (D-057); W-9 fires only for overrides, as the hill progression holds within its limits.

## 8. "Life happens" rules (D-008)

The owner's 2026 order was intensity first, then an easy run, then the long run. That order is right when the cause is fatigue or illness. When the cause is lack of time, the standard is to drop an easy run first and keep the quality run and the long run. The long run goes last either way. The owner agreed to the standard (D-008).

Default footer (configurable):
> Short on time: drop an easy run → intensity → long run. Tired or ill: drop intensity first. Easy runs are the base: split them as you like, or run a little more if it stays truly easy (not in the taper). Consistency counts most. Re-check paces after A races and every 2–3 months: easy by heart rate, T and MP by a race or test. A week counts as fully done at 80 % of its planned km.

The two notes are advice, not numbers on the sheet (owner, S9; D-050):
- **Easy runs:** the sheet prints them equal (D-022), as a base, not a prescription. Varying them (e.g. 14 + 10 instead of 12 + 12) spreads the stress and keeps them fresh **[coach, S9]**; the split is the runner's (5 + 5, 7 + 3), and so is a little more (7 + 7) when it stays truly easy for them. What builds the aerobic base is running them week after week: consistency is worth more than any one week's split **[owner, S12]** (D-058). The note is not in a beginner's rules, whose easy runs grow by rule (§11).
- **Paces:** they derive from one race result (§2), so they are re-checked at anchor points: after each A race and every 2–3 months in a long block **[coach, S9]**. The easy pace may drift faster at the same heart rate; threshold and marathon pace move only after a race or a test, because heart-rate drift alone is not evidence that the threshold moved. Updating `race_result` and rebuilding changes only the pace legend.

## 9. Coach review of the 2026 plan

| Topic | 2026 | Verdict | Default from now on |
|---|---|---|---|
| MP | 4:58 | correct (raced 4:59) | derived or goal |
| Threshold pace | 4:30 | about 10 s/km fast | derived ≈ 4:40 |
| Threshold volume | up to 4×10′ | within McMillan's 15–40′ | cap 40′ |
| Interval volume | up to 6×4′ | within guidance | W-7 |
| Deload depth | 50–55 % | deeper than standard | no intensity, LR 75 % (≈ 70–80 % of the week) |
| Long-run share | up to 54 % | high, a result of 4 runs a week | warning > 50 % |
| Long run peak | 40 km (ultra) | fine for an ultra | cap per race (§6) |
| Marathon block | 2 weeks of MP work | thin, forced by the race dates | compression + warning |
| Marathon taper | 69 % / 35 % | close to 70–75 / 40–50 % | §4 taper |

The owner finished the season uninjured and ran the planned marathon pace. That is evidence the plan suited him, but one runner and one season, so it doesn't override the guidance (D-010).

## 10. Sources

1. J. Daniels, *Daniels' Running Formula*, Human Kinetics. VDOT tables (VDOT 51 example as summarised at <https://test.knowt.com/note/a382dd53-8a7c-4d42-9c7a-b0ccb6e6aa80/part-2-Jack-Daniels-Running-Formula--->). T-03 verifies against the book's tables.
2. Daniels–Gilbert oxygen-cost equation and zone percentages: <https://fitmetriclab-com.pages.dev/en/tools/running/training-paces-vdot/>
3. McMillan training zones: <https://www.mcmillanrunning.com/zones-workouts-a-runners-guide-to-training-smarter/>
4. McMillan calculator uses a race result: <https://www.mcmillanrunning.com/wp-content/uploads/2016/08/UsingMcMillanCalculatorResults.pdf>
5. McMillan, tempo runs 15–40 min: <https://www.mcmillanrunning.com/?p=445900>
6. Down weeks (reduce volume, ease off the hardest sessions): <https://runnersconnect.net/why-planned-down-weeks-are-important/>
7. Deload 10–30 %: <https://runtothefinish.com/recovery-week-running/>
8. Marathon taper 70–75 % then 40–50 % of peak: <https://runnersconnect.net/running-training-articles/how-to-taper-for-a-marathon/>
9. Pfitzinger 5-week post-marathon recovery: <https://runningwithrock.com/pfitzinger-marathon-plan/>
10. Daniels long-run cap 32 km: <https://ctyeh.com/running/vdot?lang=en>
11. Interval session ≤ 10 km or 8 % of weekly mileage: <https://ctyeh.com/running/interval?lang=en>
12. Daniels, *Daniels' Running Formula*, 2nd ed., tables 3.1 and 3.2 (VDOT 50, 55–58), transcribed at <https://www.runningahead.com/groups/the_league/forum/0a085839fcc9423887c0bae90092e299>
13. Bosquet, Montpetit, Arvisais, Mujika (2007), *Effects of tapering on performance: a meta-analysis*, Med Sci Sports Exerc 39(8): 1358–1365; summary: <https://coachsci.sdsu.edu/csa/vol131/bosquet.htm>
14. Taper length by distance (10 km 7–10 days, half 10–14 days): <https://www.runnersblueprint.com/the-tapering-manual-2-weeks-3-weeks-or-none-at-all-how-to-taper-like-a-pro-from-5k-to-100k/>
15. Pfitzinger & Latter, *Faster Road Racing*, "After the race" (one recovery week; 15 km or longer may need another): <https://canada.humankinetics.com/blogs/excerpt/after-the-race-hellip>
16. Daniels, *Daniels' Running Formula*, ch. 10: four 6-week phases; with less time at least 3 weeks per phase, Phase IV (final quality) prioritised over II and III. Summaries: <https://voicetest.knowt.com/note/facf31df-2dca-4c4a-b8fc-4b7bfcd54266/part-3-Jack-Daniels-Running-Formula--->, <https://cdbaca.github.io/ssg/reading-daniels-running-formula-chapter-10.html>
17. Coach-written 100 km plan: race-specific weeks 13–17, taper weeks 18–19, race week 20: <https://www.trainingpeaks.com/training-plans/running/trail/tp-680386/20-week-100k-ultramarathon-training-plan-intermediate-4-days-per-week>
18. J. Koop, highest-volume block 6–9 weeks before an ultra: <https://trainright.com/how-much-time-do-you-really-need-to-train-for-an-ultramarathon/>
19. At least 3–4 weeks of recovery after a 100-mile race: <https://vert.run/100-miles-training-guide/>
20. Daniels, *Daniels' Running Formula*, table of training intensities: M-pace running up to the lesser of 90 min and 16 miles per session; quoted at <https://www.runningahead.com/forums/post/8acf6a4b0f634d4ebfb25f87b1304a6e> and <https://www.runningahead.com/forums/post/e989f57406784efdabd375505274c770>.
21. Buist et al. (2008), *No effect of a graded training program on the number of running-related injuries in novice runners: a randomized controlled trial*, Am J Sports Med 36(1): 33–39 (10 % rule vs a faster programme: 20.8 % vs 20.3 % injured): <https://research.rug.nl/en/publications/no-effect-of-a-graded-training-program-on-the-number-of-running-r/>
22. Long run extended by 1–2 miles a week in marathon preparation: <https://www.ajc.com/news/health-news/marathon-training-increase-the-miles-and-find-your-pace/ZRGCER7QV5HK3F4SSATF5MMKQ4/>

23. Pfitzinger & Douglas, *Advanced Marathoning*, 12/55 schedule as transcribed at <https://fetcheveryone.com/training-plan-view.php?id=152>: MP long runs (16 mi with 10 at MP, 15 mi with 12 at MP) alternate with plain long runs; runs with 6–10 × 100 m strides.
24. Alternate marathon-pace long runs with easier long runs to limit injury and overtraining risk: <https://blog.finalsurge.com/?p=293>
25. Daniels' long-run limits (≤ 30 % of the week under 64 km, else ≤ 25 % or 150 min; hold the weekly load about four weeks before raising it), as summarised at <https://runningmagazine.ca/?p=99607> and <https://shuichi-running.com/en/long-run-training/>; 2.5–3 h cap: <https://www.snackinginsneakers.com/long-run-3-hours/>

26. J. Koop (CTS), *Ultrarunners: How to Train for Mountains When You Live in a Flat Area*: uphill mainly aerobic, downhill mainly muscular, a little downhill goes a long way; camp, short-hill circuits, decline treadmill: <https://trainright.com/train-for-mountainous-ultramarathon-live-in-flat-area/>
27. CTS, *Training to Run Uphill Faster*: Koop prescribes about 80 % of interval workouts on uphill grades: <https://trainright.com/training-to-run-uphill-faster/>
28. G. McMillan, *Racing a Better Boston Marathon*: a little downhill training protects the quads: <https://www.mcmillanrunning.com/racing-a-better-boston-marathon/>
29. Canadian Running, *Downhill training: how to prepare for Boston's descents*: hills a staple within 12 weeks of the race: <https://runningmagazine.ca/?p=58517>
30. UltraRunning Magazine, *Spring Forward: Applying the Principle of Specificity*: the final weeks prioritise race-specific work: <https://ultrarunning.com/featured/spring-forward-applying-the-principle-of-specificity/>
31. J. Koop (CTS), *Decoding Interval Workouts*: 2–4′ intervals reach and hold VO₂max intensity; cumulative time at it in one session tops out around 15–20′: <https://trainright.com/decoding-interval-workouts-for-ultramarathon-training/>, <https://trainright.com/?p=27142>
32. Long hill repeats of 2–4′, 4–6 reps, about 15–20′ of climbing in total: <https://www.trainingplan.dev/blog/posts/hill-workout-long-hills>, <https://www.trainingplan.dev/blog/posts/hill-repeats-guide>

Sources 33–49 were found and checked by the two coach reviews of S11 (§11).

33. NHS, *Couch to 5K running plan*: 9 weeks, 3 runs a week, from run 1′ / walk 1½′ to 30′ continuous: <https://www.nhs.uk/better-health/get-active/get-running-with-couch-to-5k/couch-to-5k-running-plan>
34. H. Higdon, *Novice 5K*: <https://www.halhigdon.com/training-programs/5k-training/novice-5k/>
35. H. Higdon, *Novice 10K*: 3 runs a week, long run 3 → 5.5 mi, weekday runs 2.5–3 mi, no speed work, race week 3 + 2 mi: <https://www.halhigdon.com/training-programs/10k-training/novice-10k/>
36. H. Higdon, *Novice 1 Half Marathon*: long run 4, 4, 5, 5, 6 mi, then (between a 5 km and a 10 km race) 7, 8, 9, 10 mi; weekday runs 3–5 mi (checked S12): <https://www.halhigdon.com/training-programs/half-marathon-training/novice-1-half-marathon/>
37. H. Higdon, *Novice 1 Marathon*: long run 6, 7, 5, 9, 10, 7, 12, (a half), 10, 15, 16, 12, 18, 14, 20, 12, 8 mi: up to 20 mi, a step back every third week, 3-week taper (checked S12): <https://www.halhigdon.com/training-programs/marathon-training/novice-1-marathon/>
38. H. Higdon, *Novice Base Training*: <https://www.halhigdon.com/training-programs/base-training/novice-base-training/>
39. TrainingPeaks, *Weekly mileage before starting a marathon training program* (Higdon: 6 mi comfortably, 15–25 mi a week): <https://www.trainingpeaks.com/blog/weekly-mileage-before-starting-a-marathon-training-program/>
40. J. & B. Galloway, run-walk-run ratios (interview): <https://runnersconnect.net/running-interviews/run-walk-run-with-jeff-and-barbara-galloway/>
41. Nielsen et al. (2014), excessive weekly progression and injury in novice runners: <https://vbn.aau.dk/da/publications/excessive-progression-in-weekly-running-distance-and-risk-of-runn>
42. Damsted et al. (2018), review: limited evidence on changes in training load and running injury: <https://runsafe.au.dk/display/artikel/limited-evidence-on-changes-in-training-load-and-running-related-injury>
43. Rasmussen et al. (2013), weekly volume and marathon injuries (under 30 km a week, about twice the risk; retrospective): <https://pmc.ncbi.nlm.nih.gov/articles/PMC3625790>
44. Canadian Running, *The three stages of speed work* (strides first, 4 × 80–100 m): <https://runningmagazine.ca/?p=83805>
45. Canadian Running, *When should beginners start speed work* (short hills; full interval workouts a bad idea at first): <https://runningmagazine.ca/?p=82759>
46. G. McMillan, *The talk test*: <https://www.mcmillanrunning.com/the-talk-test-the-worlds-easiest-training-tool/>
47. Nybo et al. (2010), *High-intensity training versus traditional exercise interventions for promoting health*, Med Sci Sports Exerc 42(10): in untrained men 5 × 2′ hard three times a week gave about twice the VO₂max gain of continuous running (+14 % vs +7 %), with 5 of 9 injured vs 2 of 9; summarised by A. Hutchinson: <https://runningmagazine.ca/?p=4372> (abstract not reached)
48. *Run Clever* randomised trial (2018): progression of intensity or of volume, no difference in injuries (36 vs 44, confidence intervals crossing zero), recreational runners after 8 weeks of common base training: <https://bmjopensem.bmj.com/content/4/1/e000333.abstract>
49. Muñoz et al. (2014), polarised training in recreational 10 km runners (about 77 % easy, 20 % hard): <https://abacus.universidadeuropea.com/entities/publication/e453045b-50fb-4586-89a8-a3d550db3ce1>
50. Spiering et al. (2021), *Maintaining physical performance: the minimal dose of exercise needed to preserve endurance and strength over time*, J Strength Cond Res (review): endurance held for up to 15 weeks with as few as 2 sessions a week, or 33–66 % less volume, when intensity is kept; general populations, not trained runners specifically: <https://pubmed.ncbi.nlm.nih.gov/33629972>

Sources 1, 10, 11, 12, 16, 20 and 25 are secondary summaries of Daniels; prefer the book when implementing. Source 22 is a newspaper interview, weak; the +2 km step itself is from 2026.

## 11. Beginner mode (D-054)

For someone new to running or to the distance: `[load] beginner = true`. A first coach review (S11) proposed a cautious mode; the owner reviewed it (more intensity, a slower start, goals instead of races) and a second, independent coach review gave the rules below, agreed by the owner. Implemented in `ttg.beginner` and `ttg.beginner_plan` (`BeginnerExpander`); everything not listed here (the phase layout §5, the 3:1 cycle, the long run's taper and restart §4) is the standard rule.

**Evidence.** Studies give novices no progression numbers. A programme graded by the 10 % rule did not reduce injuries **[source 21]**; Nielsen's cohort only suggests that weekly km rising more than 30 % in two weeks may matter (not significant) **[source 41]**; a review calls the evidence on load changes very limited **[source 42]**. On intensity: in untrained men, short hard efforts three times a week roughly doubled the fitness gain of continuous running, but with more injuries in a tiny group **[source 47]**; progressing intensity was no riskier than progressing volume in recreational runners **[source 48]**; polarised training means mostly easy volume with about 20 % hard **[source 49]**. So: a little intensity early, by effort, inside a run, and the long run kept, because what stops a novice finishing 10 km is endurance, not top speed **[coach S11]**.

**Inputs.** The race result is optional, and so is `[paces]`: without one, or when it would be slower than 7:00/km (any level, D-066), the sheet prints the easy pace as *conversational*, the talk test **[source 46]**; estimates use about 8:00/km (a 5 km in 32:00) **[default]**. `easy_run_km` is optional: ¾ of the first long run **[default, fitted to source 35, 36]**. Inputs are taken as entered, even below 2 km (D-001).

**Goals.** A race may be a goal of the runner's own (`goal = true`, *10 km by a date*): the same plan, printed `GOAL 10 km`. With no race at all the plan works towards 5 km in 9 weeks (or in `weeks`), the length and the end of Couch to 5K **[source 33]**, printed `GOAL 5 km` **[default, coach S11]**.

**Runs a week.** 2–4, default 3: Couch to 5K and Higdon's novice plans run 3 days **[source 33, 35]**. The quality run is done *inside* a run, the longest of the short ones, where its efforts and walk breaks fit (T-29), and counts that run's km. With 2 runs: the short run with the week's intensity, and the long run (owner and coach, S11: the long run stays for a distance goal).

**Growth** **[default, coach S11, fitted to source 33, 35]**. One step of 1 km a loading week, from week 2 (2 km for the long run in the race-specific block, see below), to:
1. the shortest easy run, while even the longest easy run is shorter than half the long run (a 1 km run is too short to be useful). Only one easy run has to catch up, so that more runs a week do not hold the long run back (owner, T-29: before, 4 runs from 1 km easy runs peaked at a 7 km long run instead of 9);
2. else the long run, once it has held its distance for 2 loading weeks or is 5 km or more (a step of at most 20 %);
3. else the shortest easy run; when nothing may grow, the week holds.

The race-specific block gives every step to the long run, and from a 10 km long run the step is 2 km, still at most 20 % **[default, coach S12]** (D-057): with 1 km steps a half's block, with a deload inside, reached only 15 km of its 16 km cap. Higdon's novice half adds about 1 mi (1.6 km) a week in its last weeks, 7 → 10 mi **[source 36]**; his novice marathon adds 1–3 mi from one loading long run to the next, 2 mi most often **[source 37]**, so 2 km steps are no faster than his. Easy runs stop at 5 km for races up to 10 km, 8 km for longer ones, and 1 km below the long run **[default; Higdon's weekday runs top out at 3 mi and 5 mi, source 35, 36]**. Owner's case (3 km long run, 1 km easy runs, 10 km in 15 weeks): long run 3, 3, 4, 3, 4, 5, 5, 4, 6, 7, 7, 5, 8, 9 (weeks 4, 8 and 12 are deloads), then the goal, with 2 runs a week; with 3 or 4, week 10 holds at 6 km while an easy run takes the step (D-068), and the peak is 9 km all the same.

With 3 or more runs, in build weeks an easy run takes the step while the long run is more than half the week **[owner, S14]** (D-068).

A total beginner towards at most 5 km **[default, owner S14]** (D-069) instead takes a 1 km step in every loading week from week 2, to the long run and an easy run in turn, the easy runs up to 3 km. These steps are more than 20 % of such short runs; whole km allow nothing smaller.

**Lighter weeks.** A deload, taper, race or recovery week takes 1 km off each easy run, not below 2 km **[default; source 33]**. A beginner's deload has no step, strides instead of fartlek or hills, and the standard deload long run, 75 % of the last one, never shorter than an easy run (§4) **[default, coach S12]** (D-057). At the smallest distances it hardly differs from the week before (2 km stays 2 km); from a 12 km long run it is 9 km, and the week a real rest. Until S12 a beginner's deload only held, so a half's deload weeks were as long as the weeks before them (coach review S12).

**Long-run caps**, reached in the race-specific block; build weeks stop at 75 % as for anyone (§6):

| Race | Cap | Basis |
|---|---|---|
| ≤ 10 km | 90 % of the race distance (5 km → 5, 10 km → 9) | Higdon's novice peaks 4.8 km and 8.9 km **[source 34, 35]** |
| half | 16 km | novice half peak 10 mi **[source 36]** |
| half marathon itself, specific block | 18 km, with 3+ runs a week and an 8 km short run; those of 8 km grow to 9 km | **[owner, S13]** (D-063) |
| marathon, ultra | 32 km or 3 h at easy pace, whichever is less | 20 mi **[source 37]**; the 3 h is our default, looser than Daniels' 150 min for trained runners **[source 25]** |

**Quality runs**, by effort, never at a pace; full interval workouts are not for the start **[source 45]**. **[default, coach S11]**:
- weeks 1–2: none (the run is an easy run);
- from week 3: strides, *S*, 6 × 20″ in an easy run **[source 44]**;
- from week 5, in the loading weeks: fartlek *F* and hills *H* in turn, fartlek first; each climbs its steps one at a time and stays at the last:
  - F: 6 × 1′ → 8 × 1′ → 6 × 1′30″ → 5 × 2′, *comfortably hard*, then walk or jog as long;
  - H: 6 × 30″ → 8 × 30″ → 6 × 45″ → 6 × 1′, strong uphill, walk or jog down;
- hard time at most 10 % of the week's running time and at most 10′, about half the polarised hard share **[source 49]**: a step that would pass it waits, and a week too small for any step has strides;
- only in a run of at least 2 km, about 15–20′ at a beginner's pace like a Couch to 5K session **[default, coach S12; source 33]** (D-057): room for the efforts, their walk or jog back and some easy running. A shorter run has strides, and the rotation waits (a 1 km run carried H 6 × 30″ before);
- deload, taper and bridge weeks: strides; race or goal week: none, one easy run fewer but always one run besides the race **[source 35, 36]**;
- 2 runs a week **[owner, S13]** (D-064): in build weeks F and H take every other week they could, and a build deload has no strides, so at least half of the base is all easy;
- a total beginner (easy run ≤ 1 km, long run ≤ 2 km) **[owner, S13]** (D-065): nothing for 4 weeks, strides 4 × 20″ from week 5, F and H from week 7;
- never I, T or MP. The footer says to start F and H once the run can be run without walking; until then the walk breaks are the intervals, as in Couch to 5K **[source 33, 40]**.

**No warnings** (owner, S11: "the plan should be rather motivating"). The only one is W-12 for a marathon on a small base, worded to encourage **[source 43]**. The sheet's default rules say what a warning would: run and walk, and cover the distance (run/walk, **[source 40]**); F and H once the run needs no walking; easy by the talk test **[source 46]**; keep the long run when short on time. Nothing points to another site (owner).

**Footer.** A hilly race adds a cue to the default rules, here and in a regular plan (D-061).

**Choices left open:** no automatic move to the standard mode; Higdon's 3-week beginner marathon taper is not used (§5's 2 weeks).

## 12. Maintenance plan (D-075–D-078)

For a runner with nothing to train for (`maintenance = true`). The evidence is about keeping fitness: endurance holds for up to 15 weeks on 2 sessions a week or much less volume, **if intensity is kept** **[source 50]**. It gives no progression, so the numbers below are our own.

**Weeks.** One phase, *maintain*, of 3:1 cycles (three loading weeks, a deload), 12 weeks unless `weeks` is given **[default]**. No taper, race week or bridge. A longer plan is built all the same (D-001).

**Volume** **[default, owner S15]** (D-076). The first cycle is the starting load. Each later cycle adds 1 km to the long run and 1 km to the shortest easy run, until a run is a quarter longer than at the start (at least 1 km). The long run does not grow past 21 km; a longer starting one stays. An easy run stays at least 1 km shorter than the long run.

**The faster run** **[default; intensity kept, source 50]** (D-077).
- Trained: hills, intervals, threshold in turn (the build rotation), from 6 × 1′, 5 × 3′ and 3 × 8′. A type takes its next step every second time it comes round and stays at its third. The I limit of §3 applies.
- Beginner: strides, fartlek, hills in turn, inside the longest of the shorter runs, with §11's steps, hard-minutes limit and minimum run length. A total beginner runs everything easy.

**Deload.** Strides, the long run at 75 %, a trained runner's last easy run halved, a beginner's runs each 1 km shorter.

**Runs a week** **[owner, S15]**: 2 to 6 at either level; default 4, a beginner 3. With 2, a trained runner has the faster run and the long run.

**Checks:** those about races do not apply; W-3, W-4 and W-6 to W-10 do. A beginner gets no warnings.

**The sheet** **[owner, S15]** (D-078): titled *maintenance plan*; the first rule says it is one, to be taken lightly, with other things coming first; the success line is "any week with some running in it counts" instead of 80 %. No race list.
