"""`Plan` → the plan.json document (docs/PLAN.md §4, D-012, D-027).

Every value the sheet prints is computed here, display strings included; the
Typst template only lays them out. Pure (D-013).
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from typing import Any

from ttg import beginner
from ttg.messages import render
from ttg.model import (
    Load,
    LongRun,
    Phase,
    PhaseKind,
    Plan,
    Race,
    Session,
    SessionType,
    Week,
    WeekKind,
    round_km,
)
from ttg.paces import SECONDS_PER_MINUTE
from ttg.sessions import RECOVERY_JOG_MINUTES, STRIDES_COUNT, STRIDES_SECONDS, half_easy_run_km
from ttg.texts import TEXTS, Texts

# 2: `weeks[].phase` added, `gauge.km_per_box` dropped (D-037).
# 3: `weeks[].phase_short` added (D-044).
# 4: `weeks[].box_80pct` dropped: the gauge has no 80 % marker (D-045).
# 5: `footer.races` entries are `{dates, name, details}`, so the sheet can set the dates apart (D-047).
# 6: `weeks[].kind` can be `bridge`, the first week after a recovery block (D-050).
# 8: `language` and `labels` (D-093); the sheet's words come in the language of `[sheet]`.
# 7: `footer.pace_stages`, the paces by week when they move towards a goal time (D-083).
# 9: `second_quality`, and `weeks[].quality2` in such a plan (D-094).
SCHEMA_VERSION = 9

# D-019: one box per km (not configurable), labels every 10 km; the gauge covers the highest planned week.
GAUGE_LABEL_EVERY_KM = 10
# D-006: a week counts at ≥ 80 % of its planned km; printed in the footer only (D-045).
SUCCESS_SHARE = 0.8

# [owner, S14] A build block longer than two 3:1 cycles is labelled `base` but for its last 8 weeks
# (D-073). A label only: the training is the same.
BASE_LABEL = "base"
LABELLED_BUILD_WEEKS = 8

# A beginner's legend (D-054): I, T and MP only when an override puts them on the sheet.
# [owner, S13] An easy pace slower than 7:00/km is not printed: run by the talk test instead (D-066).
SLOWEST_PRINTED_EASY_SECONDS = 7 * SECONDS_PER_MINUTE
BEGINNER_LEGEND_CODES = frozenset({"ER", "S", "F", "H", "LR"})
# Codes printed only when the plan uses them: fartlek, in a regular plan only by an override; marathon
# pace, which only a marathon's specific block uses (MP repeats or MP km in a long run), so that a
# 10 km or trail sheet does not print a pace it never asks for (owner, S12).
ONLY_WHEN_USED_CODES = frozenset({"F", "MP"})

# D-018 notation.
NO_SESSION = "–"
# Typographic signs, in the table and the legend alike: `H: 6×1′`, `6×20″` (D-048).
TIMES, MINUTES, SECONDS = "×", "′", "″"
STRIDES_TEXT = "S"


def export(plan: Plan) -> dict[str, Any]:
    """The plan.json document of `plan`, warnings included (they are not printed on the sheet)."""
    sheet = plan.season.sheet
    texts = TEXTS[sheet.language]
    phase_numbers = _phase_numbers(plan.weeks)
    return {
        "schema_version": SCHEMA_VERSION,
        "language": str(sheet.language),
        "second_quality": plan.season.load.second_quality,
        "labels": {"weekdays": list(texts.weekdays), "note": texts.note_header},
        "title": sheet.title,
        "paces": _pace_legend(plan, texts),
        "gauge": {
            "boxes": _gauge_boxes(week.planned_km for week in plan.weeks),
            "label_every_km": GAUGE_LABEL_EVERY_KM,
        },
        "weeks": [_week(week, phase_numbers, plan.season.races, texts) for week in plan.weeks],
        "footer": {
            "races": [race_entry(race, texts) for race in plan.season.races],
            "pace_stages": _pace_stages(plan, texts),
            "rules": list(sheet.rules),
            "success": _success_text(plan, texts),
        },
        "warnings": [
            {"code": str(w.code), "week": w.week, "message": render(w.text, sheet.language)} for w in plan.warnings
        ],
    }


def _success_text(plan: Plan, texts: Texts) -> str:
    if plan.season.load.maintenance:
        return texts.maintenance_success
    return texts.success.format(share=round(SUCCESS_SHARE * 100))


def _pace_stages(plan: Plan, texts: Texts) -> list[dict[str, str]]:
    """The footer's paces by week, `wk 1–10`: `MP 4:59, T 4:40, I 4:18`; only the codes on the sheet."""
    used = _codes_used(plan)
    return [
        {
            "weeks": f"{texts.weeks_prefix} {stage.first_week}–{stage.last_week}",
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


def race_cell_text(race: Race, texts: Texts) -> str:
    """`RACE 21 km`, or `GOAL 10 km`: which race it is, the footer's race list says (owner, S5)."""
    return f"{texts.goal if race.goal else texts.race} {round_km(race.distance_km)} km"


def race_entry(race: Race, texts: Texts) -> dict[str, str]:
    """The footer's entry, printed `28–29 aug: Beskydská sedmička (B, hilly)` (D-047), or `(goal)`."""
    hilly = f", {texts.hilly}" if race.hilly else ""
    return {
        "dates": _date_range(race.date, race.last_day, texts),
        "name": race.name,
        "details": f"{texts.goal.lower() if race.goal else race.priority}{hilly}",
    }


def quality_text(quality: Session | Race, texts: Texts) -> str:
    if isinstance(quality, Race):
        return race_cell_text(quality, texts)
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


def long_run_text(long_run: LongRun | Race | None, texts: Texts) -> str:
    if long_run is None:
        return NO_SESSION
    if isinstance(long_run, Race):
        return race_cell_text(long_run, texts)
    if long_run.mp_km:
        return f"{long_run.km} km ({long_run.mp_km} MP)"
    return f"{long_run.km} km"


def _phase_numbers(weeks: Iterable[Week]) -> dict[tuple[Phase, str], int]:
    """Each band's number on the sheet, from 1: a phase, or its base or build part.

    Two adjacent phases can share a label (two tapers).
    """
    bands = dict.fromkeys((week.phase, phase_label(week.phase, week.number)) for week in weeks)
    return {band: number for number, band in enumerate(bands, start=1)}


def _week(
    week: Week, phase_numbers: Mapping[tuple[Phase, str], int], races: Sequence[Race], texts: Texts
) -> dict[str, Any]:
    label = phase_label(week.phase, week.number)
    document = {
        "number": week.number,
        "days": [_day(day, races) for day in week.days],
        "month": texts.months[week.month - 1],
        "kind": str(week.kind),
        "phase": phase_numbers[week.phase, label],
        "phase_label": texts.phase_labels[label],
        "phase_short": texts.phase_short_labels[label],
        "easy": {"km": list(week.easy), "text": "+".join(str(km) for km in week.easy) or NO_SESSION},
        "quality": {
            "type": "race" if isinstance(week.quality, Race) else str(week.quality.type),
            "km": week.quality_km,
            "text": quality_text(week.quality, texts),
        },
        "long": {
            "km": week.long_run_km,
            "mp_km": week.long_run.mp_km if isinstance(week.long_run, LongRun) else 0,
            "text": long_run_text(week.long_run, texts),
        },
        "planned_km": week.planned_km,
        "note": _note(week, texts),
    }
    if week.second_quality is not None:
        document["quality2"] = {
            "type": str(week.second_quality.type),
            "km": week.second_quality_km,
            "text": quality_text(week.second_quality, texts),
        }
    return document


def _day(day: date, races: Sequence[Race]) -> dict[str, Any]:
    is_race_day = any(race.date <= day <= race.last_day for race in races)
    return {"date": day.isoformat(), "text": str(day.day), "race": is_race_day}


def _note(week: Week, texts: Texts) -> str:
    """The last column: the week's own note, or a word in these weeks as in the reference, else the km."""
    if week.note is not None:
        return week.note
    words = {WeekKind.TAPER: texts.taper_note, WeekKind.RACE: texts.race_note, WeekKind.RECOVERY: texts.recovery_note}
    return words.get(week.kind, str(week.planned_km))


def _pace_legend(plan: Plan, texts: Texts) -> list[dict[str, str]]:
    used = _codes_used(plan)
    if plan.season.load.beginner:
        shown = BEGINNER_LEGEND_CODES | used
        return [entry for entry in _legend(plan, texts) if entry["code"] in shown]
    return [entry for entry in _legend(plan, texts) if entry["code"] not in ONLY_WHEN_USED_CODES - used]


def _codes_used(plan: Plan) -> set[str]:
    """The session codes on the sheet; MP also when only a long run has MP km."""
    sessions = [week.quality for week in plan.weeks] + [week.second_quality for week in plan.weeks]
    used = {str(session.type) for session in sessions if isinstance(session, Session)}
    if any(isinstance(week.long_run, LongRun) and week.long_run.mp_km for week in plan.weeks):
        used.add(str(SessionType.MARATHON_PACE))
    return used


def _legend(plan: Plan, texts: Texts) -> list[dict[str, str]]:
    load = plan.season.load
    recovery = f" + {RECOVERY_JOG_MINUTES}{MINUTES} {texts.jog}"
    easy = _easy_pace_text(plan, texts)
    return [
        {"code": "ER", "pace": easy, "label": texts.easy},
        {"code": "S", "pace": _strides_text(load, texts), "label": texts.strides},
        # Effort-based, no pace (D-015, D-054).
        {"code": "F", "pace": "", "label": texts.fartlek},
        {"code": "H", "pace": "", "label": texts.beginner_hills if load.beginner else texts.hills},
        {"code": "I", "pace": _moving_pace(plan, "interval") + recovery, "label": texts.hard},
        {"code": "T", "pace": _moving_pace(plan, "threshold") + recovery, "label": texts.comfortably_hard},
        {"code": "MP", "pace": _moving_pace(plan, "mp"), "label": ""},
        {"code": "LR", "pace": easy, "label": texts.beginner_long_run if load.beginner else texts.easy},
    ]


def _strides_text(load: Load, texts: Texts) -> str:
    """The strides run: its length and how many strides, fewer for a total beginner (D-065)."""
    run = texts.beginner_strides_run if load.beginner else f"{half_easy_run_km(load.easy_run_km)} km"
    total_beginner = load.beginner and beginner.is_total_beginner(load)
    count = beginner.TOTAL_BEGINNER_STRIDES_COUNT if total_beginner else STRIDES_COUNT
    return f"{run} + {count}{TIMES}{STRIDES_SECONDS}{SECONDS}"


def _easy_pace_text(plan: Plan, texts: Texts) -> str:
    """The easy pace, or the talk test: without a race result or an easy pace given (D-054), and for
    a pace slower than 7:00/km as printed (D-066)."""
    season_paces = plan.season.paces
    unknown = season_paces.race_result is None and season_paces.easy is None
    if unknown or round(plan.paces.easy.seconds_per_km) > SLOWEST_PRINTED_EASY_SECONDS:
        return texts.conversational
    return plan.paces.easy.format()


def _gauge_boxes(planned_kms: Iterable[int]) -> int:
    """The highest planned week rounded up to the next label (D-019); at least one label."""
    highest = max(planned_kms, default=0)
    return max(1, math.ceil(highest / GAUGE_LABEL_EVERY_KM)) * GAUGE_LABEL_EVERY_KM


def _date_range(first: date, last: date, texts: Texts) -> str:
    """`10 oct`, `28–29 aug`, `31 aug – 1 sep`."""
    if first == last:
        return _day_and_month(first, texts)
    if first.month == last.month:
        return f"{first.day}–{_day_and_month(last, texts)}"
    return f"{_day_and_month(first, texts)} – {_day_and_month(last, texts)}"


def _day_and_month(day: date, texts: Texts) -> str:
    return f"{day.day} {texts.months[day.month - 1]}"


def _number(value: float) -> str:
    """1.0 → "1", 1.5 → "1.5"."""
    return f"{value:g}"
