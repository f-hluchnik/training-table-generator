"""Goal-time pace progression, the ultra rules, the advanced option and W-14 to W-16 (D-081 to D-084)."""

import itertools
from dataclasses import replace
from datetime import date, timedelta

import pytest

from ttg.expand import expand
from ttg.export import export
from ttg.model import (
    Load,
    LongRun,
    Paces,
    Priority,
    Race,
    SeasonError,
    Session,
    SessionType,
    WarningCode,
    WeekKind,
    WeekOverride,
)
from ttg.paces import Pace
from ttg.spec import parse_season
from ttg.texts import ENGLISH

from support import LOAD, RACE_RESULT, TODAY, season

START = date(2027, 3, 1)
MARATHON = Race("Marathon", date(2027, 12, 5), 42.2)
FAST_MARATHON = replace(MARATHON, goal_time=timedelta(hours=3, minutes=20))
ULTRA = Race("Ultra", date(2027, 6, 18), 100)


def plan_of(*races, **fields):
    return expand(season(*races, start=START, **fields), TODAY)


def codes(plan):
    return [warning.code for warning in plan.warnings]


def mp_long_runs(plan):
    return [w.long_run.mp_km for w in plan.weeks if isinstance(w.long_run, LongRun) and w.long_run.mp_km]


def test_without_a_goal_time_the_paces_are_the_same_all_season():
    plan = plan_of(MARATHON)
    assert plan.pace_stages == ()
    assert export(plan)["footer"]["pace_stages"] == []


def test_paces_rise_in_steps_and_reach_the_goal_as_the_specific_block_begins():
    plan = plan_of(FAST_MARATHON)
    stages = plan.pace_stages
    assert [stage.paces.mp.format() for stage in stages] == ["4:59", "4:54", "4:49", "4:44"]
    assert (stages[0].first_week, stages[-1].last_week) == (1, len(plan.weeks))
    assert all(a.last_week + 1 == b.first_week for a, b in itertools.pairwise(stages))
    assert stages[-1].first_week == next(w.number for w in plan.weeks if w.kind is WeekKind.SPECIFIC)
    assert {stage.paces.easy for stage in stages} == {stages[0].paces.easy}


def test_a_marathon_written_as_42_km_has_the_same_goal_pace():
    assert plan_of(replace(FAST_MARATHON, distance_km=42)).pace_stages[-1].paces.mp.format() == "4:44"


def test_a_given_pace_is_the_current_fitness_and_moves_to_the_goals_pace():
    goal_threshold = plan_of(FAST_MARATHON).pace_stages[-1].paces.threshold
    given = Pace(goal_threshold.seconds_per_km + 20)
    stages = plan_of(FAST_MARATHON, paces=Paces(RACE_RESULT, threshold=given)).pace_stages
    assert stages[0].paces.threshold == given
    assert stages[-1].paces.threshold == goal_threshold
    thresholds = [stage.paces.threshold.seconds_per_km for stage in stages]
    assert thresholds == sorted(thresholds, reverse=True)


def test_a_given_pace_ahead_of_the_goal_stays():
    threshold = Pace.parse("3:30")
    plan = plan_of(FAST_MARATHON, paces=Paces(RACE_RESULT, threshold=threshold))
    assert {stage.paces.threshold for stage in plan.pace_stages} == {threshold}
    assert len({stage.paces.mp for stage in plan.pace_stages}) > 1
    assert "threshold" in next(w.message for w in plan.warnings if w.code is WarningCode.GOAL_PACE)


def test_without_progress_the_paces_stay_and_a_different_goal_warns():
    plan = plan_of(FAST_MARATHON, paces=Paces(RACE_RESULT, progress=False))
    assert plan.pace_stages == ()
    assert WarningCode.GOAL_PACE_UNUSED in codes(plan)


def test_without_progress_a_goal_equal_to_the_current_fitness_does_not_warn():
    current = RACE_RESULT
    race = replace(MARATHON, goal_time=timedelta(hours=current.time.total_seconds() / 3600))
    plan = plan_of(replace(race, distance_km=current.distance_km), paces=Paces(RACE_RESULT, progress=False))
    assert WarningCode.GOAL_PACE_UNUSED not in codes(plan)


def test_a_season_without_goal_times_has_no_stages_whatever_progress_says():
    assert plan_of(MARATHON, paces=Paces(RACE_RESULT, progress=False)).pace_stages == ()


def test_the_sheet_shows_the_paces_by_week_and_says_they_are_not_yet_earned():
    document = export(plan_of(FAST_MARATHON))
    assert document["footer"]["pace_stages"][0]["weeks"].startswith("wk 1–")
    legend = {entry["code"]: entry["pace"] for entry in document["paces"]}
    assert legend["MP"] == "4:59 → 4:44"


@pytest.mark.parametrize(
    "goal",
    [timedelta(hours=2, minutes=40), timedelta(hours=4)],  # out of reach; slower than the result
)
def test_a_goal_out_of_reach_or_slower_warns(goal):
    assert WarningCode.GOAL_PACE in codes(plan_of(replace(MARATHON, goal_time=goal)))


def test_a_reachable_goal_does_not_warn():
    assert WarningCode.GOAL_PACE not in codes(plan_of(FAST_MARATHON))


def test_a_fast_manual_marathon_pace_warns():
    plan = plan_of(MARATHON, paces=Paces(RACE_RESULT, mp=Pace.parse("4:45")))
    assert WarningCode.GOAL_PACE in codes(plan)


@pytest.mark.parametrize(("km", "weeks"), [(60, 3), (80, 4), (100, 4)])
def test_a_long_ultra_gets_a_longer_recovery(km, weeks):
    plan = plan_of(replace(ULTRA, distance_km=km), MARATHON)
    assert sum(week.kind is WeekKind.RECOVERY for week in plan.weeks) == weeks


def test_no_intervals_in_the_three_weeks_after_an_ultra_even_with_a_short_recovery():
    plan = plan_of(replace(ULTRA, recovery_weeks=0), MARATHON)
    race_week = next(w.number for w in plan.weeks if w.kind is WeekKind.RACE)
    after = plan.weeks[race_week : race_week + 3]
    assert all(w.quality.type is not SessionType.INTERVALS for w in after if isinstance(w.quality, Session))
    assert WarningCode.INTERVALS_AFTER_ULTRA not in codes(plan)


def test_intervals_added_by_hand_after_an_ultra_warn():
    base = plan_of(ULTRA, MARATHON)
    number = next(w.number for w in base.weeks if w.kind is WeekKind.RACE) + 2
    override = WeekOverride(number, quality=Session(SessionType.INTERVALS, reps=5, minutes=3))
    assert WarningCode.INTERVALS_AFTER_ULTRA in codes(plan_of(ULTRA, MARATHON, overrides=(override,)))


def test_a_hilly_ultra_has_no_intervals_in_the_last_weeks_of_its_block():
    plan = plan_of(replace(ULTRA, hilly=True))
    block = [w for w in plan.weeks if w.phase.race and w.kind is WeekKind.SPECIFIC]
    assert all(w.quality.type is not SessionType.INTERVALS for w in block[-3:])


def test_a_short_long_run_before_an_ultra_warns_and_is_not_stretched():
    plan = plan_of(ULTRA, load=Load(easy_run_km=10, long_run_km=10))
    assert WarningCode.SHORT_ULTRA_LONG_RUN in codes(expand(season(ULTRA, weeks=6, load=Load(10, 10)), TODAY))
    loading = [w.long_run.km for w in plan.weeks if w.kind.is_loading]
    assert all(b - a <= 2 for a, b in itertools.pairwise(loading))


def test_an_advanced_runner_runs_more_marathon_pace_in_long_runs():
    standard = mp_long_runs(plan_of(MARATHON))
    advanced = mp_long_runs(plan_of(MARATHON, load=replace(LOAD, advanced=True)))
    assert max(standard) < max(advanced) <= 16
    assert advanced[:3] == [8, 10, 12]


def a_file(**race):
    return {
        "race": [{"name": "r", "date": date(2027, 10, 10), "distance_km": 42.2, **race}],
        "paces": {"race_result": {"distance_km": 42.2, "time": "3:30:00"}},
        "load": {"easy_run_km": 10, "long_run_km": 18},
    }


def test_the_season_file_reads_a_goal_time_and_adds_its_rule():
    parsed = parse_season(a_file(goal_time="3:20:00"))
    assert parsed.races[0].goal_time == timedelta(hours=3, minutes=20)
    assert ENGLISH.goal_pace_rule in parsed.sheet.rules


@pytest.mark.parametrize("race", [{"priority": "C"}, {"distance_km": 100}])
def test_a_goal_time_needs_a_key_race_up_to_a_marathon(race):
    with pytest.raises(SeasonError, match="goal_time"):
        parse_season(a_file(goal_time="3:20:00", **race))


def test_a_hilly_race_may_have_a_goal_time_and_gets_the_same_paces_as_a_flat_one():
    flat = plan_of(FAST_MARATHON)
    hilly = plan_of(replace(FAST_MARATHON, hilly=True))
    assert hilly.pace_stages == flat.pace_stages


def test_advanced_does_not_go_with_beginner():
    data = a_file()
    data["load"] |= {"advanced": True, "beginner": True}
    with pytest.raises(SeasonError, match=r"load\.advanced"):
        parse_season(data)


def test_a_c_race_may_be_hilly_and_changes_only_its_label():
    c_race = replace(Race("Trail", date(2027, 4, 17), 18, priority=Priority.C), hilly=True)
    plain = plan_of(replace(c_race, hilly=False), ULTRA)
    hilly = plan_of(c_race, ULTRA)
    assert [w.long_run_km for w in plain.weeks] == [w.long_run_km for w in hilly.weeks]
    assert export(hilly)["footer"]["races"][0]["details"] == "C, hilly"
