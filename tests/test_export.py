"""Plan → plan.json (D-027): display strings, days, labels and the gauge. The contract's shape is
checked for every sample and snapshot in tests/test_sample_plan.py."""

from dataclasses import replace
from datetime import date

import pytest

from ttg.expand import expand
from ttg.export import BASE_LABEL, export, long_run_text, phase_label, quality_text, race_entry
from ttg.messages import message
from ttg.model import (
    LongRun,
    Phase,
    PhaseKind,
    PlanWarning,
    Priority,
    Race,
    RaceType,
    Session,
    SessionType,
    WarningCode,
    WeekOverride,
)
from ttg.spec import load_season
from ttg.texts import ENGLISH

from support import SEASONS, TODAY, season

MARATHON = Race("Marathon", date(2027, 10, 10), 42.195)


@pytest.fixture(scope="module")
def plan_2026():
    return expand(load_season(SEASONS / "2026.toml"), TODAY)


@pytest.fixture(scope="module")
def document_2026(plan_2026):
    return export(plan_2026)


def week(document, number):
    return document["weeks"][number - 1]


@pytest.mark.parametrize(
    ("quality", "text"),
    [
        (Session(SessionType.HILLS, reps=6, minutes=1), "H: 6×1′"),
        (Session(SessionType.HILLS, reps=5, minutes=1.5), "H: 5×1′30″"),
        (Session(SessionType.FARTLEK, reps=6, minutes=0.75), "F: 6×45″"),
        (Session(SessionType.THRESHOLD, reps=6, km=1), "T: 6×1 km"),
        (Session(SessionType.MARATHON_PACE, reps=3, km=3), "MP: 3×3 km"),
        (Session(SessionType.STRIDES), "S"),
        (Session(SessionType.NONE), "–"),
        (Race("Tune-up", date(2027, 4, 4), 10, Priority.C), "RACE 10 km"),
    ],
)
def test_quality_text(quality, text):
    assert quality_text(quality, ENGLISH) == text


@pytest.mark.parametrize(
    ("long_run", "text"),
    [(LongRun(15), "15 km"), (LongRun(20, 6), "20 km (6 MP)"), (MARATHON, "RACE 42 km"), (None, "–")],
)
def test_long_run_text(long_run, text):
    assert long_run_text(long_run, ENGLISH) == text


@pytest.mark.parametrize(
    ("phase", "label"),
    [
        (Phase(PhaseKind.BUILD, 1, 8), "build"),
        (Phase(PhaseKind.SPECIFIC, 9, 6, MARATHON), "marathon"),
        (Phase(PhaseKind.TAPER, 15, 2, MARATHON), "taper"),
        (Phase(PhaseKind.RECOVERY, 17, 2, MARATHON), "recovery"),
    ],
)
def test_phase_labels_are_derived(phase, label):
    assert phase_label(phase, phase.first_week) == label


@pytest.mark.parametrize(("weeks", "base_weeks"), [(8, 0), (9, 1), (24, 16)])
def test_a_long_build_block_is_base_until_its_last_8_weeks(weeks, base_weeks):
    phase = Phase(PhaseKind.BUILD, 1, weeks)
    labels = [phase_label(phase, number) for number in range(1, weeks + 1)]
    assert labels == ["base"] * base_weeks + ["build"] * (weeks - base_weeks)


def test_every_phase_label_has_a_short_form():
    """D-044: a band too short for its word shows the short form, so every label needs one."""
    labels = {BASE_LABEL} | {str(kind) for kind in PhaseKind} | {str(race_type) for race_type in RaceType}
    assert set(ENGLISH.phase_short_labels) == labels


def test_weeks_carry_the_short_form_of_their_phase_label(document_2026):
    assert {(w["phase_label"], w["phase_short"]) for w in document_2026["weeks"]} == {
        ("build", "bld."), ("ultra", "ult."), ("taper", "tap."), ("recovery", "rec."), ("marathon", "42k"),
    }  # fmt: skip


@pytest.mark.parametrize(
    ("distance_km", "label"),
    [
        (10, "10 km"), (21.1, "half"), (42.2, "marathon"), (60, "ultra"), (101, "ultra"),
        (5, "specific"), (15, "specific"), (30, "specific"), (42.4, "ultra"),
    ],
)  # fmt: skip
def test_a_specific_block_names_its_race_type_only_for_that_distance(distance_km, label):
    """D-042: a 30 km race trains as a marathon but is not labelled one."""
    race = replace(MARATHON, distance_km=distance_km)
    assert phase_label(Phase(PhaseKind.SPECIFIC, 9, 6, race), 9) == label


def test_a_deload_in_a_specific_block_keeps_the_blocks_label(document_2026):
    assert (week(document_2026, 12)["kind"], week(document_2026, 12)["phase_label"]) == ("deload", "ultra")


def test_race_days_are_marked_and_the_last_week_keeps_all_its_days(document_2026):
    ultra_week = [day["race"] for day in week(document_2026, 17)["days"]]
    assert ultra_week == [False, False, False, False, True, True, False]  # 28–29 Aug
    last = week(document_2026, 23)["days"]
    assert [day["text"] for day in last] == ["5", "6", "7", "8", "9", "10", "11"]
    assert last[5]["race"]


def test_month_is_the_month_of_the_thursday(document_2026):
    assert week(document_2026, 13)["month"] == "jul"  # 27 Jul – 2 Aug
    assert week(document_2026, 22)["month"] == "oct"  # 28 Sep – 4 Oct


def test_note_is_the_planned_km_a_word_or_the_override(document_2026):
    assert week(document_2026, 1)["note"] == str(week(document_2026, 1)["planned_km"])
    notes = [week(document_2026, n)["note"] for n in (15, 17, 18, 19, 20)]
    assert notes == ["taper", "race", "recovery", "flush", "check"]


def test_race_week_long_run_is_not_counted(document_2026):
    assert week(document_2026, 17)["long"] == {"km": 0, "mp_km": 0, "text": "RACE 101 km"}


def test_a_c_race_is_a_quality_run_of_type_race(plan_2026):
    tune_up = Race("Tune-up", date(2026, 5, 10), 10, Priority.C)  # Sunday of week 1
    season = replace(plan_2026.season, races=(tune_up, *plan_2026.season.races))
    plan = expand(season, TODAY)
    assert week(export(plan), 1)["quality"] == {"type": "race", "km": 10, "text": "RACE 10 km"}


@pytest.mark.parametrize(
    ("race", "entry"),
    [
        (MARATHON, ("10 oct", "Marathon", "A")),
        (Race("Ultra", date(2026, 8, 28), 101, Priority.B, end=date(2026, 8, 29)), ("28–29 aug", "Ultra", "B")),
        (Race("Stage race", date(2026, 8, 31), 101, end=date(2026, 9, 2)), ("31 aug – 2 sep", "Stage race", "A")),
    ],
)
def test_race_list_entry(race, entry):
    dates, name, details = entry
    assert race_entry(race, ENGLISH) == {"dates": dates, "name": name, "details": details}


def test_footer_lists_the_races(document_2026):
    assert document_2026["footer"]["races"] == [
        {"dates": "28–29 aug", "name": "Beskydská sedmička", "details": "B"},
        {"dates": "10 oct", "name": "Běhej Lesy Lednice", "details": "A"},
    ]


def test_gauge_covers_the_highest_week(document_2026):
    assert document_2026["gauge"] == {"boxes": 80, "label_every_km": 10}


def test_pace_legend_in_print_order(document_2026):
    assert document_2026["paces"] == [
        {"code": "ER", "pace": "5:30", "label": "easy"},
        {"code": "S", "pace": "6 km + 6×20″", "label": "fast, relaxed strides"},
        {"code": "H", "pace": "", "label": "hard uphill effort, jog down"},
        {"code": "I", "pace": "4:15 + 2′ jog", "label": "hard"},
        {"code": "T", "pace": "4:30 + 2′ jog", "label": "comfortably hard"},
        {"code": "MP", "pace": "4:58", "label": ""},
        {"code": "LR", "pace": "5:30", "label": "easy"},
    ]


def test_title_footer_and_warnings(plan_2026):
    warning = PlanWarning(WarningCode.PLAN_TOO_SHORT, None, message("hill.one", what="message"))
    document = export(replace(plan_2026, warnings=(warning,)))
    assert document["title"] == "marathon training plan"
    assert document["footer"]["rules"] == list(plan_2026.season.sheet.rules)
    assert document["footer"]["success"] == "A week counts as fully done at 80 % of its planned km."
    assert document["warnings"] == [{"code": "W-2", "week": None, "message": "hill repeats: message"}]


def test_phases_are_numbered_so_adjacent_phases_with_one_label_stay_apart():
    """Two 10 km races a week apart: two one-week tapers in a row, both labelled `taper`."""
    first, second = (Race(name, day, 10) for name, day in (("a", date(2027, 3, 14)), ("b", date(2027, 3, 21))))
    weeks = export(expand(season(first, second, start=date(2027, 3, 1)), TODAY))["weeks"]
    assert [(w["phase"], w["phase_label"]) for w in weeks] == [(1, "10 km"), (2, "taper"), (3, "taper")]


def test_the_2026_phases_are_numbered_in_order(document_2026):
    phases = [week["phase"] for week in document_2026["weeks"]]
    assert phases == sorted(phases)
    assert phases[0] == 1 and len(set(phases)) == phases[-1]


def test_the_footer_marks_a_hilly_race():
    assert race_entry(Race("Trail", date(2027, 10, 10), 30, hilly=True), ENGLISH)["details"] == "A, hilly"


def legend_codes(*races: Race, **fields) -> list[str]:
    document = export(expand(season(*races, start=date(2027, 5, 3), **fields), TODAY))
    return [entry["code"] for entry in document["paces"]]


def test_the_legend_lists_marathon_pace_only_when_the_plan_uses_it():
    """Owner, S12: an 18 km trail sheet printed `MP: 5:26`, a pace it never asks for."""
    assert "MP" in legend_codes(MARATHON)
    assert "MP" not in legend_codes(replace(MARATHON, distance_km=10))
    assert "MP" not in legend_codes(replace(MARATHON, distance_km=18, hilly=True))
    assert "MP" not in legend_codes(replace(MARATHON, hilly=True))  # a hilly marathon has no MP work


def test_an_mp_override_puts_marathon_pace_in_the_legend():
    override = WeekOverride(3, quality=Session(SessionType.MARATHON_PACE, reps=2, km=3))
    assert "MP" in legend_codes(replace(MARATHON, distance_km=10), overrides=(override,))


def test_mp_km_in_a_long_run_alone_keep_marathon_pace_in_the_legend():
    plan = expand(season(MARATHON, start=date(2027, 5, 3)), TODAY)
    threshold = Session(SessionType.THRESHOLD, reps=3, minutes=8)
    overrides = tuple(
        WeekOverride(week.number, quality=threshold)
        for week in plan.weeks
        if isinstance(week.quality, Session) and week.quality.type is SessionType.MARATHON_PACE
    )
    assert overrides and any(isinstance(week.long_run, LongRun) and week.long_run.mp_km for week in plan.weeks)
    assert "MP" in legend_codes(MARATHON, overrides=overrides)
