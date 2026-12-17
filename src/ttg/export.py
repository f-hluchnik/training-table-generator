"""`Plan` → the plan.json document (docs/PLAN.md §4, D-012, D-027).

Every value the sheet prints is computed here, display strings included; the
Typst template only lays them out. Pure (D-013).
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from types import MappingProxyType
from typing import Any

from ttg import beginner
from ttg.model import (
    Load,
    LongRun,
    Phase,
    PhaseKind,
    Plan,
    Race,
    RaceType,
    Session,
    SessionType,
    Week,
    WeekKind,
    round_km,
)
from ttg.paces import SECONDS_PER_MINUTE
from ttg.sessions import RECOVERY_JOG_MINUTES, STRIDES_COUNT, STRIDES_SECONDS, half_easy_run_km

# 2: `weeks[].phase` added, `gauge.km_per_box` dropped (D-037).
# 3: `weeks[].phase_short` added (D-044).
# 4: `weeks[].box_80pct` dropped: the gauge has no 80 % marker (D-045).
# 5: `footer.races` entries are `{dates, name, details}`, so the sheet can set the dates apart (D-047).
# 6: `weeks[].kind` can be `bridge`, the first week after a recovery block (D-050).
# 7: `footer.pace_stages`, the paces by week when they move towards a goal time (D-083).
SCHEMA_VERSION = 7

# D-019: one box per km (not configurable), labels every 10 km; the gauge covers the highest planned week.
GAUGE_LABEL_EVERY_KM = 10
# D-006: a week counts at ≥ 80 % of its planned km; printed in the footer only (D-045).
SUCCESS_SHARE = 0.8
SUCCESS_TEXT = f"A week counts as fully done at {round(SUCCESS_SHARE * 100)} % of its planned km."
MAINTENANCE_SUCCESS_TEXT = "Any week with some running in it counts."  # no target to hit (D-078)

# [owner, S14] A build block longer than two 3:1 cycles is labelled `base` but for its last 8 weeks
# (D-073). A label only: the training is the same.
BASE_LABEL = "base"
LABELLED_BUILD_WEEKS = 8

# D-044: the phase column's short forms, for a band too short to show the word at a readable size
# (a one-week recovery). Race types by distance, not `mar.`, which would read as March.
PHASE_SHORT_LABELS: Mapping[str, str] = MappingProxyType(
    {
        BASE_LABEL: "base",
        PhaseKind.BUILD: "bld.",
        PhaseKind.SPECIFIC: "spec.",
        PhaseKind.TAPER: "tap.",
        PhaseKind.RECOVERY: "rec.",
        PhaseKind.MAINTAIN: "mnt.",
        RaceType.TEN_K: "10k",
        RaceType.HALF: "half",
        RaceType.MARATHON: "42k",
        RaceType.ULTRA: "ult.",
    }
)

MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

# The pace legend, in print order, labelled as in the reference.
EASY_LABEL, INTERVAL_LABEL, THRESHOLD_LABEL = "easy", "hard", "comfortably hard"
STRIDES_LABEL = "fast, relaxed strides"
HILLS_LABEL = "hard uphill effort, jog down"
# A beginner's legend (D-054): without a race result no pace, the talk test [source 46]; strides
# in a full easy run; hills strong, not hard, walking down allowed [source 40]. I, T and MP only
# when an override puts them on the sheet.
CONVERSATIONAL_TEXT = "conversational"
# [owner, S13] An easy pace slower than 7:00/km is not printed: run by the talk test instead (D-066).
SLOWEST_PRINTED_EASY_SECONDS = 7 * SECONDS_PER_MINUTE
BEGINNER_STRIDES_TEXT = "easy run"
BEGINNER_HILLS_LABEL = "strong uphill effort, walk or jog down"
FARTLEK_LABEL = "comfortably hard, then walk or jog as long"
BEGINNER_LONG_RUN_LABEL = "easy, walk breaks fine"
BEGINNER_LEGEND_CODES = frozenset({"ER", "S", "F", "H", "LR"})
# Codes printed only when the plan uses them: fartlek, in a regular plan only by an override; marathon
# pace, which only a marathon's specific block uses (MP repeats or MP km in a long run), so that a
# 10 km or trail sheet does not print a pace it never asks for (owner, S12).
ONLY_WHEN_USED_CODES = frozenset({"F", "MP"})

# D-018 notation.
NO_SESSION = "–"
# Typographic signs, in the table and the legend alike: `H: 6×1′`, `6×20″` (D-048).
TIMES, MINUTES, SECONDS = "×", "′", "″"
RACE_TEXT = "RACE"
GOAL_TEXT = "GOAL"  # a distance by a date, not an event (D-054)
STRIDES_TEXT = "S"
HILLY_TEXT = "hilly"  # in the footer's race list, so the hill repeats of its block make sense (D-041)

# The last column shows a word instead of the planned km in these weeks, as in the reference.
NOTE_WORDS = {WeekKind.TAPER: "taper", WeekKind.RACE: "race", WeekKind.RECOVERY: "recovery"}


def export(plan: Plan) -> dict[str, Any]:
    """The plan.json document of `plan`, warnings included (they are not printed on the sheet)."""
    sheet = plan.season.sheet
    phase_numbers = _phase_numbers(plan.weeks)
    return {
        "schema_version": SCHEMA_VERSION,
        "title": sheet.title,
        "paces": _pace_legend(plan),
        "gauge": {
            "boxes": _gauge_boxes(week.planned_km for week in plan.weeks),
            "label_every_km": GAUGE_LABEL_EVERY_KM,
        },
        "weeks": [_week(week, phase_numbers, plan.season.races) for week in plan.weeks],
        "footer": {
            "races": [race_entry(race) for race in plan.season.races],
            "pace_stages": _pace_stages(plan),
            "rules": list(sheet.rules),
            "success": MAINTENANCE_SUCCESS_TEXT if plan.season.load.maintenance else SUCCESS_TEXT,
        },
        "warnings": [{"code": str(w.code), "week": w.week, "message": w.message} for w in plan.warnings],
    }


def _pace_stages(plan: Plan) -> list[dict[str, str]]:
    """The footer's paces by week, `wk 1–10`: `MP 4:59, T 4:40, I 4:18`; only the codes on the sheet."""
    used = _codes_used(plan)
    return [
        {
            "weeks": f"wk {stage.first_week}–{stage.last_week}",
            "text": ", ".join(
                f"{code} {pace.format()}"
                for code, pace in (
                    (SessionType.MARATHON_PACE, stage.paces.mp),
                    (SessionType.THRESHOLD, stage.paces.threshold),
                    (SessionType.INTERVALS, stage.paces.interval),
                )
                if code in used
            ),
        }
        for stage in plan.pace_stages
    ]


def _moving_pace(plan: Plan, name: str) -> str:
    """`4:45`, or `4:59 → 4:45` for a pace that moves over the season."""
    first = getattr(plan.paces, name).format()
    last = getattr(plan.pace_stages[-1].paces, name).format() if plan.pace_stages else first
    return first if first == last else f"{first} → {last}"


def phase_label(phase: Phase, week: int) -> str:
    """D-026: build, taper, recovery, and the race type for a specific block; base early in a long build.

    A specific block names its race type only when the race is that distance; otherwise it is
    `specific`, so a 30 km race, which trains as a marathon, is not labelled `marathon` (D-042).
    """
    if phase.kind is PhaseKind.SPECIFIC:
        assert phase.race is not None  # a specific block belongs to its race
        if phase.race.is_its_types_distance:
            return str(phase.race.type)
    if phase.kind is PhaseKind.BUILD and week <= phase.last_week - LABELLED_BUILD_WEEKS:
        return BASE_LABEL
    return str(phase.kind)


def race_cell_text(race: Race) -> str:
    """`RACE 21 km`, or `GOAL 10 km`: which race it is, the footer's race list says (owner, S5)."""
    return f"{GOAL_TEXT if race.goal else RACE_TEXT} {round_km(race.distance_km)} km"


def race_entry(race: Race) -> dict[str, str]:
    """The footer's entry, printed `28–29 aug: Beskydská sedmička (B, hilly)` (D-047), or `(goal)`."""
    hilly = f", {HILLY_TEXT}" if race.hilly else ""
    return {
        "dates": _date_range(race.date, race.last_day),
        "name": race.name,
        "details": f"{GOAL_TEXT.lower() if race.goal else race.priority}{hilly}",
    }


def quality_text(quality: Session | Race) -> str:
    if isinstance(quality, Race):
        return race_cell_text(quality)
    match quality.type:
        case SessionType.NONE:
            return NO_SESSION
        case SessionType.STRIDES:
            return STRIDES_TEXT
    if quality.km is not None:
        return f"{quality.type}: {quality.reps}{TIMES}{_number(quality.km)} km"
    if quality.minutes is not None:
        return f"{quality.type}: {quality.reps}{TIMES}{duration_text(quality.minutes)}"
    raise ValueError(f"a {quality.type} session needs minutes or km")


def duration_text(minutes: float) -> str:
    """1 → `1′`, 0.5 → `30″`, 1.5 → `1′30″`: a rep's duration in the sheet's signs (D-048)."""
    whole, seconds = divmod(round(minutes * SECONDS_PER_MINUTE), SECONDS_PER_MINUTE)
    if not seconds:
        return f"{whole}{MINUTES}"
    return f"{whole}{MINUTES}{seconds:02d}{SECONDS}" if whole else f"{seconds}{SECONDS}"


def long_run_text(long_run: LongRun | Race | None) -> str:
    if long_run is None:
        return NO_SESSION
    if isinstance(long_run, Race):
        return race_cell_text(long_run)
    if long_run.mp_km:
        return f"{long_run.km} km ({long_run.mp_km} MP)"
    return f"{long_run.km} km"


def _phase_numbers(weeks: Iterable[Week]) -> dict[tuple[Phase, str], int]:
    """Each band's number on the sheet, from 1: a phase, or its base or build part.

    Two adjacent phases can share a label (two tapers).
    """
    bands = dict.fromkeys((week.phase, phase_label(week.phase, week.number)) for week in weeks)
    return {band: number for number, band in enumerate(bands, start=1)}


def _week(week: Week, phase_numbers: Mapping[tuple[Phase, str], int], races: Sequence[Race]) -> dict[str, Any]:
    label = phase_label(week.phase, week.number)
    return {
        "number": week.number,
        "days": [_day(day, races) for day in week.days],
        "month": MONTHS[week.month - 1],
        "kind": str(week.kind),
        "phase": phase_numbers[week.phase, label],
        "phase_label": label,
        "phase_short": PHASE_SHORT_LABELS[label],
        "easy": {"km": list(week.easy), "text": "+".join(str(km) for km in week.easy) or NO_SESSION},
        "quality": {
            "type": "race" if isinstance(week.quality, Race) else str(week.quality.type),
            "km": week.quality_km,
            "text": quality_text(week.quality),
        },
        "long": {
            "km": week.long_run_km,
            "mp_km": week.long_run.mp_km if isinstance(week.long_run, LongRun) else 0,
            "text": long_run_text(week.long_run),
        },
        "planned_km": week.planned_km,
        "note": _note(week),
    }


def _day(day: date, races: Sequence[Race]) -> dict[str, Any]:
    is_race_day = any(race.date <= day <= race.last_day for race in races)
    return {"date": day.isoformat(), "text": str(day.day), "race": is_race_day}


def _note(week: Week) -> str:
    if week.note is not None:
        return week.note
    return NOTE_WORDS.get(week.kind, str(week.planned_km))


def _pace_legend(plan: Plan) -> list[dict[str, str]]:
    used = _codes_used(plan)
    if plan.season.load.beginner:
        shown = BEGINNER_LEGEND_CODES | used
        return [entry for entry in _legend(plan) if entry["code"] in shown]
    return [entry for entry in _legend(plan) if entry["code"] not in ONLY_WHEN_USED_CODES - used]


def _codes_used(plan: Plan) -> set[str]:
    """The session codes on the sheet; MP also when only a long run has MP km."""
    used = {str(week.quality.type) for week in plan.weeks if isinstance(week.quality, Session)}
    if any(isinstance(week.long_run, LongRun) and week.long_run.mp_km for week in plan.weeks):
        used.add(str(SessionType.MARATHON_PACE))
    return used


def _legend(plan: Plan) -> list[dict[str, str]]:
    load = plan.season.load
    recovery = f" + {RECOVERY_JOG_MINUTES}{MINUTES} jog"
    easy = _easy_pace_text(plan)
    return [
        {"code": "ER", "pace": easy, "label": EASY_LABEL},
        {"code": "S", "pace": _strides_text(load), "label": STRIDES_LABEL},
        # Effort-based, no pace (D-015, D-054).
        {"code": "F", "pace": "", "label": FARTLEK_LABEL},
        {"code": "H", "pace": "", "label": BEGINNER_HILLS_LABEL if load.beginner else HILLS_LABEL},
        {"code": "I", "pace": _moving_pace(plan, "interval") + recovery, "label": INTERVAL_LABEL},
        {"code": "T", "pace": _moving_pace(plan, "threshold") + recovery, "label": THRESHOLD_LABEL},
        {"code": "MP", "pace": _moving_pace(plan, "mp"), "label": ""},
        {"code": "LR", "pace": easy, "label": BEGINNER_LONG_RUN_LABEL if load.beginner else EASY_LABEL},
    ]


def _strides_text(load: Load) -> str:
    """The strides run: its length and how many strides, fewer for a total beginner (D-065)."""
    run = BEGINNER_STRIDES_TEXT if load.beginner else f"{half_easy_run_km(load.easy_run_km)} km"
    total_beginner = load.beginner and beginner.is_total_beginner(load)
    count = beginner.TOTAL_BEGINNER_STRIDES_COUNT if total_beginner else STRIDES_COUNT
    return f"{run} + {count}{TIMES}{STRIDES_SECONDS}{SECONDS}"


def _easy_pace_text(plan: Plan) -> str:
    """The easy pace, or the talk test: without a race result or an easy pace given (D-054), and for
    a pace slower than 7:00/km as printed (D-066)."""
    season_paces = plan.season.paces
    unknown = season_paces.race_result is None and season_paces.easy is None
    if unknown or round(plan.paces.easy.seconds_per_km) > SLOWEST_PRINTED_EASY_SECONDS:
        return CONVERSATIONAL_TEXT
    return plan.paces.easy.format()


def _gauge_boxes(planned_kms: Iterable[int]) -> int:
    """The highest planned week rounded up to the next label (D-019); at least one label."""
    highest = max(planned_kms, default=0)
    return max(1, math.ceil(highest / GAUGE_LABEL_EVERY_KM)) * GAUGE_LABEL_EVERY_KM


def _date_range(first: date, last: date) -> str:
    """`10 oct`, `28–29 aug`, `31 aug – 1 sep`."""
    if first == last:
        return _day_and_month(first)
    if first.month == last.month:
        return f"{first.day}–{_day_and_month(last)}"
    return f"{_day_and_month(first)} – {_day_and_month(last)}"


def _day_and_month(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]}"


def _number(value: float) -> str:
    """1.0 → "1", 1.5 → "1.5"."""
    return f"{value:g}"
