"""The coaching refinements of S13 (D-059–D-067), on the five runner profiles and at their edges."""

from dataclasses import replace
from datetime import date, timedelta

import pytest

from ttg.expand import expand
from ttg.export import export
from ttg.model import (
    Load,
    Paces,
    Priority,
    Race,
    RaceResult,
    Session,
    SessionType,
    WarningCode,
    WeekKind,
)
from ttg.paces import Pace
from ttg.spec import load_season, parse_season
from ttg.texts import ENGLISH

from support import FIXTURES, TODAY, season

PROFILE_TODAY = date(2026, 12, 3)
START = date(2027, 1, 4)
HALF = Race("Half", date(2027, 6, 27), 21.0975)
MARATHON = Race("Marathon", date(2027, 10, 17), 42.195)


def profile(name):
    return expand(load_season(FIXTURES / "profiles" / f"{name}.toml"), PROFILE_TODAY)


def paces_of(plan):
    return {entry["code"]: entry["pace"] for entry in export(plan)["paces"]}


@pytest.fixture(scope="module")
def advanced():
    return profile("advanced")


# --- the printed easy pace -----------------------------------------------------------


@pytest.mark.parametrize(("easy_seconds", "printed"), [(419, "6:59"), (420, "7:00"), (420.4, "7:00")])
def test_an_easy_pace_up_to_7_00_is_printed(easy_seconds, printed):
    paces = Paces(RaceResult(10.0, timedelta(minutes=50)), easy=Pace(easy_seconds))
    shown = paces_of(expand(season(HALF, paces=paces), TODAY))
    assert shown["ER"] == shown["LR"] == printed


@pytest.mark.parametrize("beginner", [False, True])
def test_an_easy_pace_slower_than_7_00_is_conversational(beginner):
    paces = Paces(RaceResult(10.0, timedelta(minutes=50)), easy=Pace(421))
    load = Load(easy_run_km=5, long_run_km=8, beginner=beginner)
    shown = paces_of(expand(season(HALF, paces=paces, load=load), TODAY))
    assert shown["ER"] == shown["LR"] == ENGLISH.conversational


def test_a_35_minute_5_km_prints_no_easy_pace():
    shown = paces_of(profile("beginner_half"))
    assert shown["ER"] == shown["LR"] == ENGLISH.conversational


# --- marathon: easy runs, marathon pace ------------------------------------------------


def marathon_plan(**load):
    data = {
        "race": [{"name": "Marathon", "date": date(2027, 10, 17), "distance_km": 42.2}],
        "paces": {"race_result": {"distance_km": 10, "time": "45:00"}},
        "load": {"easy_run_km": 8, "long_run_km": 18, "grow_easy_runs": True, **load},
        "start": START,
    }
    return expand(parse_season(data), TODAY)


def test_easy_runs_grow_one_after_each_deload_towards_the_marathon():
    easy = {week.number: week.easy for week in marathon_plan().weeks}
    assert easy[3] == (8, 8)
    assert easy[5] == (10, 8)
    assert easy[9] == easy[38] == (10, 10)
    assert easy[40] == (10, 5)  # the taper halves the grown run (D-074)


def test_easy_runs_do_not_grow_past_10_km(advanced):
    assert max(max(week.easy) for week in marathon_plan(easy_run_km=10).weeks) == 10
    assert max(max(week.easy) for week in advanced.weeks) == 10


def test_easy_runs_do_not_grow_towards_the_shorter_b_race(advanced):
    assert {week.easy for week in advanced.weeks[:18] if week.kind.is_loading} == {(10, 10)}


@pytest.mark.parametrize(
    ("race", "load"),
    [
        (HALF, Load(10, 18)),
        (Race("Marathon", date(2027, 10, 17), 42.195, priority=Priority.B), Load(10, 18)),
        (MARATHON, Load(10, 18, runs_per_week=3)),
        (MARATHON, Load(12, 18)),  # already at the 12 km cap
    ],
)
def test_easy_runs_stay_without_a_marathon_a_race_4_runs_and_room_to_grow(race, load):
    plan = expand(season(race, load=replace(load, grow_easy_runs=True), start=START), TODAY)
    assert {week.easy[0] for week in plan.weeks if week.kind.is_loading} == {load.easy_run_km}


def test_an_easy_override_keeps_the_weeks_grown_runs():
    data = {
        "race": [{"name": "Marathon", "date": date(2027, 10, 17), "distance_km": 42.2}],
        "paces": {"race_result": {"distance_km": 10, "time": "45:00"}},
        "load": {"easy_run_km": 8, "long_run_km": 18, "grow_easy_runs": True},
        "start": START,
        "overrides": {"39": {"easy": "reduced"}},
    }
    assert expand(parse_season(data), TODAY).weeks[38].easy == (10, 5)


def test_the_marathon_block(advanced):
    weeks = advanced.weeks[38:43]  # weeks 39–43
    assert [w.long_run.mp_km for w in weeks] == [6, 6, 8, 0, 8]  # week 42 is the deload
    assert [w.quality.reps for w in weeks if w.quality.type is SessionType.MARATHON_PACE] == [3, 4, 4, 4]
    assert max(w.quality_km for w in weeks) == 17
    assert max(w.planned_km for w in advanced.weeks) == 69


def test_the_late_deload_no_longer_passes_half_the_week(advanced):
    assert [w.week for w in advanced.warnings if w.code is WarningCode.LONG_RUN_SHARE] == []


# --- hills, warnings, taper ----------------------------------------------------------


@pytest.mark.parametrize(("name", "hilly"), [("advanced", True), ("intermediate", True), ("beginner", False)])
def test_the_hilly_cue_is_in_the_footer_of_a_hilly_season(name, hilly):
    assert (ENGLISH.hilly_rule in export(profile(name))["footer"]["rules"]) is hilly


def test_own_rules_are_not_added_to():
    data = {
        "race": [{"name": "Trail", "date": date(2027, 4, 17), "distance_km": 18, "hilly": True}],
        "paces": {"race_result": {"distance_km": 10, "time": "50:00"}},
        "load": {"easy_run_km": 5, "long_run_km": 15},
        "sheet": {"rules": ["Mine."]},
    }
    assert parse_season(data).sheet.rules == ("Mine.",)


def test_the_long_run_share_warning_gives_advice_except_in_the_taper():
    plan = expand(season(HALF, load=Load(2, 25, runs_per_week=3), start=START), TODAY)
    messages = {w.week: w.message for w in plan.warnings if w.code is WarningCode.LONG_RUN_SHARE}
    taper = next(week.number for week in plan.weeks if week.kind is WeekKind.TAPER)
    assert messages[1].endswith("— consider letting the easy runs grow (grow_easy_runs = true)")
    assert messages[taper].endswith("(more than 50 %)")


def test_the_taper_before_a_shorter_race_is_t_4_x_1_km():
    week = profile("intermediate").weeks[17]
    assert week.kind is WeekKind.TAPER
    assert week.quality == Session(SessionType.THRESHOLD, reps=4, km=1)
    assert week.quality_km == 8


# --- beginners -----------------------------------------------------------------------


def test_a_beginners_half_peaks_at_18_km_with_9_km_easy_runs():
    peak = max(profile("beginner_half").weeks, key=lambda week: week.planned_km)
    assert (peak.long_run.km, peak.easy, peak.quality_km, peak.planned_km) == (18, (9,), 9, 36)


@pytest.mark.parametrize(
    ("distance_km", "load"),
    [
        (15.0, {"easy_run_km": 3, "long_run_km": 7}),  # not the half marathon itself
        (21.0975, {"easy_run_km": 3, "long_run_km": 7, "runs_per_week": 2}),  # too little other running
    ],
)
def test_otherwise_a_beginners_half_type_stays_at_16_km(distance_km, load):
    race = Race("Race", date(2027, 6, 27), distance_km)
    plan = expand(season(race, load=Load(beginner=True, **load), start=START), TODAY)
    assert max(week.long_run_km for week in plan.weeks) == 16


def test_half_the_build_weeks_of_a_2_run_beginner_are_all_easy():
    build = [week for week in profile("beginner").weeks if week.phase.race is None]
    all_easy = [week for week in build if week.quality.type is SessionType.NONE]
    efforts = [w.quality.type for w in build if w.quality.type in (SessionType.FARTLEK, SessionType.HILLS)]
    assert len(all_easy) >= len(build) / 2
    assert efforts == [SessionType.FARTLEK, SessionType.HILLS, SessionType.FARTLEK]


def test_a_total_beginner_starts_strides_in_week_5_with_4_of_them():
    plan = profile("total_beginner")
    assert [w.quality.type for w in plan.weeks[:4]] == [SessionType.NONE] * 4
    assert plan.weeks[4].quality.type is SessionType.STRIDES
    assert paces_of(plan)["S"] == "easy run + 4×20″"
    assert paces_of(profile("beginner"))["S"] == "easy run + 6×20″"


@pytest.mark.parametrize("name", ["advanced", "intermediate", "beginner_half", "beginner", "total_beginner"])
def test_a_plan_is_deterministic_and_keeps_the_schema(name):
    first = export(profile(name))
    assert first == export(profile(name))
    assert first["schema_version"] == 8
