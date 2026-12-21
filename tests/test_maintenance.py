"""The maintenance plan: no race, keep fit (TRAINING_MODEL.md §12, D-075–D-078)."""

from datetime import date
from typing import Any

import pytest

from ttg.expand import expand
from ttg.export import export
from ttg.model import (
    PhaseKind,
    SeasonError,
    SessionType,
    WarningCode,
    WeekKind,
)
from ttg.spec import parse_season
from ttg.texts import ENGLISH
from ttg.web import generate

from support import TODAY

PACES = {"race_result": {"distance_km": 10, "time": "48:00"}}


def data(beginner: bool = False, paces: Any = PACES, **load: Any) -> dict[str, Any]:
    load = {"maintenance": True, "easy_run_km": 10, "long_run_km": 15, "grow_easy_runs": True, **load}
    if beginner:
        return {"load": {"beginner": True, **load}}
    return {"paces": paces, "load": load}


def plan_of(season: dict[str, Any]):
    return expand(parse_season(season), TODAY)


def test_it_lasts_12_weeks_from_next_monday_in_cycles_of_three_and_a_deload():
    plan = plan_of(data())
    assert len(plan.weeks) == 12
    assert plan.weeks[0].days[0] == date(2026, 11, 16)
    assert [week.kind for week in plan.weeks[:8]] == [*[WeekKind.BUILD] * 3, WeekKind.DELOAD] * 2
    assert {week.phase.kind for week in plan.weeks} == {PhaseKind.MAINTAIN}
    assert all(week.target is None for week in plan.weeks)


def test_weeks_sets_the_length_and_may_go_with_start():
    plan = plan_of({**data(), "start": date(2027, 1, 6), "weeks": 20})
    assert len(plan.weeks) == 20
    assert plan.weeks[0].days[0] == date(2027, 1, 4)


def test_the_first_cycle_is_what_the_runner_runs_now():
    week = plan_of(data()).weeks[0]
    assert (week.easy, week.long_run_km) == ((10, 10), 15)


def test_each_cycle_adds_a_km_to_the_long_run_and_to_one_easy_run():
    weeks = plan_of(data(easy_run_km=8)).weeks
    assert [(weeks[n].easy, weeks[n].long_run_km) for n in (0, 4, 8)] == [
        ((8, 8), 15),
        ((9, 8), 16),
        ((9, 9), 17),
    ]


def test_the_growth_stops_a_quarter_above_the_start():
    last = plan_of({**data(easy_run_km=8, long_run_km=12), "weeks": 48}).weeks[-2]
    assert (last.easy, last.long_run_km) == ((10, 10), 15)


@pytest.mark.parametrize(("start_km", "peak_km"), [(18, 21), (25, 25)])
def test_the_long_run_does_not_grow_past_a_half_marathon(start_km, peak_km):
    weeks = plan_of({**data(long_run_km=start_km), "weeks": 40}).weeks
    assert max(week.long_run_km for week in weeks) == peak_km


def test_a_trained_runner_takes_hills_intervals_and_threshold_in_turn_and_gently():
    quality = [week.quality for week in plan_of(data()).weeks if week.kind is WeekKind.BUILD]
    assert [session.type for session in quality[:3]] == [
        SessionType.HILLS,
        SessionType.INTERVALS,
        SessionType.THRESHOLD,
    ]
    assert quality[3:6] == quality[:3]  # the first step is held for two cycles
    assert quality[6].reps == quality[0].reps + 1


def test_a_deload_is_strides_a_shorter_long_run_and_a_halved_easy_run():
    deload = plan_of(data()).weeks[3]
    assert deload.quality.type is SessionType.STRIDES
    assert (deload.easy, deload.long_run_km) == ((10, 5), 11)


@pytest.mark.parametrize("beginner", [False, True])
@pytest.mark.parametrize("runs", [2, 3, 4, 5, 6])
def test_either_level_runs_2_to_6_times_a_week(beginner, runs):
    week = plan_of(data(beginner, runs_per_week=runs)).weeks[0]
    assert len(week.easy) + 2 == runs  # the quality run and the long run besides


@pytest.mark.parametrize("runs", [1, 7])
def test_runs_outside_2_to_6_are_refused(runs):
    with pytest.raises(SeasonError, match=r"load\.runs_per_week"):
        parse_season(data(runs_per_week=runs))


def test_a_race_is_refused():
    race = {"name": "10k", "date": date(2027, 3, 1), "distance_km": 10}
    with pytest.raises(SeasonError, match="race: a maintenance plan has no race"):
        parse_season({**data(), "race": [race]})


def test_without_maintenance_a_missing_race_is_still_an_error():
    season = data()
    del season["load"]["maintenance"]
    with pytest.raises(SeasonError, match="race"):
        parse_season(season)


def test_a_beginner_needs_no_race_result_and_gets_strides_fartlek_and_hills():
    plan = plan_of(data(beginner=True, easy_run_km=4, long_run_km=6))
    first = plan.weeks[:4]
    assert [week.quality.type for week in first] == [
        SessionType.STRIDES,
        SessionType.FARTLEK,
        SessionType.HILLS,
        SessionType.STRIDES,
    ]
    assert plan.warnings == ()
    assert (first[0].quality_km, first[3].quality_km) == (4, 3)  # done inside that week's run


def test_a_total_beginner_runs_everything_easy():
    plan = plan_of(data(beginner=True, easy_run_km=1, long_run_km=2, runs_per_week=2))
    assert {week.quality.type for week in plan.weeks} == {SessionType.NONE}
    assert plan.weeks[0].easy == (1,)


def test_an_override_changes_only_its_week():
    season = {**data(), "overrides": {"2": {"easy": "reduced", "long_run_km": 8}}}
    weeks = plan_of(season).weeks
    assert (weeks[1].easy, weeks[1].long_run_km) == ((10, 5), 8)
    assert (weeks[2].easy, weeks[2].long_run_km) == ((10, 10), 15)


def test_checks_still_warn_but_none_is_about_a_race():
    codes = {str(warning.code) for warning in plan_of(data(runs_per_week=2)).warnings}
    assert "W-4" in codes
    assert not codes & {"W-1", "W-2", "W-5", "W-11", "W-12"}


@pytest.mark.parametrize("beginner", [False, True])
def test_the_sheet_says_it_is_a_maintenance_plan_to_be_taken_lightly(beginner):
    document = export(plan_of(data(beginner)))
    assert document["title"] == ENGLISH.maintenance_title
    assert document["footer"]["rules"][0] == ENGLISH.maintenance_note
    assert "80 %" not in document["footer"]["success"]
    assert document["footer"]["races"] == []
    assert {week["phase_label"] for week in document["weeks"]} == {"maintain"}


def test_the_web_form_drops_its_race_rows_and_writes_a_season_file_that_says_so():
    form = {
        "load": {"maintenance": True, "beginner": False, "easy_run_km": "10", "long_run_km": "15"},
        "paces": {"race_result": {"distance_km": "10", "time": "48:00"}},
        "race": [{"name": "kept aside", "date": "", "distance_km": ""}],
    }
    generated = generate(form, TODAY)
    assert generated.plan["footer"]["races"] == []
    assert "maintenance = true" in generated.season_toml
    assert "race = " not in generated.season_toml and "[[race]]" not in generated.season_toml


@pytest.mark.parametrize(("result", "beginner"), [({"distance_km": "10", "time": "48:00"}, False), ({}, True)])
def test_the_web_form_with_the_level_open_goes_by_the_race_time(result, beginner):
    form = {
        "load": {"maintenance": True, "easy_run_km": "5", "long_run_km": "8"},
        "paces": {"race_result": result},
        "race": [],
    }
    assert generate(form, TODAY).beginner is beginner


def test_w4_in_a_deload_week_advises_one_more_run_for_easy_runs_at_the_cap():
    plan = plan_of(data(easy_run_km=12, long_run_km=22, runs_per_week=3))
    deload = next(week.number for week in plan.weeks if week.kind is WeekKind.DELOAD)
    message = next(w.message for w in plan.warnings if w.code is WarningCode.LONG_RUN_SHARE and w.week == deload)
    assert message.endswith("consider 4 runs a week instead of 3 (runs_per_week = 4)")
