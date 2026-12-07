"""`[load] grow_easy_runs`: the easy runs grow only when asked, in any plan; the long run always does (D-079)."""

from dataclasses import replace
from datetime import date

import pytest

from ttg.expand import expand
from ttg.model import Load, Race, WeekKind
from ttg.spec import parse_season
from ttg.web import generate

from support import TODAY, season

START = date(2027, 1, 4)
HALF = Race("Half", date(2027, 6, 27), 21.0975)
MARATHON = Race("Marathon", date(2027, 10, 17), 42.195)


def built(race, load, grow):
    return expand(season(race, load=replace(load, grow_easy_runs=grow), start=START), TODAY)


def easy_runs(plan):
    return {week.easy for week in plan.weeks if week.kind.is_loading}


def long_runs(plan):
    return [week.long_run_km for week in plan.weeks if week.kind.is_loading]


def test_the_easy_runs_do_not_grow_by_default():
    assert Load(10, 15).grow_easy_runs is False


@pytest.mark.parametrize(("race", "load"), [(MARATHON, Load(8, 15)), (HALF, Load(6, 16, runs_per_week=3))])
def test_a_trained_runners_easy_runs_grow_only_when_asked(race, load):
    assert easy_runs(built(race, load, grow=False)) == {(load.easy_run_km,) * (load.runs_per_week - 2)}
    assert len(easy_runs(built(race, load, grow=True))) > 1


@pytest.mark.parametrize("race", [Race("10k", date(2027, 3, 7), 10.0), HALF])
def test_a_beginners_long_run_takes_the_steps_the_easy_runs_leave(race):
    load = Load(2, 5, runs_per_week=3, beginner=True)
    kept, grown = built(race, load, grow=False), built(race, load, grow=True)
    assert {km for runs in easy_runs(kept) for km in runs} == {2}
    assert max(max(runs) for runs in easy_runs(grown)) > 2
    assert max(long_runs(kept)) >= max(long_runs(grown))


def test_the_long_run_grows_the_same_way_either_way():
    assert long_runs(built(MARATHON, Load(10, 15), grow=False)) == long_runs(built(MARATHON, Load(10, 15), grow=True))


def test_a_lighter_week_still_shortens_the_easy_runs():
    deload = next(week for week in built(MARATHON, Load(10, 15), grow=False).weeks if week.kind is WeekKind.DELOAD)
    assert deload.easy == (10, 5)


def test_the_season_file_reads_the_flag():
    race = {"name": "10k", "date": date(2027, 3, 1), "distance_km": 10}
    paces = {"race_result": {"distance_km": 10, "time": "48:00"}}
    load = {"easy_run_km": 10, "long_run_km": 15}
    assert parse_season({"race": [race], "paces": paces, "load": load}).load.grow_easy_runs is False
    assert parse_season({"race": [race], "paces": paces, "load": {**load, "grow_easy_runs": True}}).load.grow_easy_runs


@pytest.mark.parametrize("grow", [True, False])
def test_the_web_form_writes_it_into_the_season_file(grow):
    form = {
        "load": {"grow_easy_runs": grow, "easy_run_km": "10", "long_run_km": "15"},
        "paces": {"race_result": {"distance_km": "10", "time": "48:00"}},
        "race": [{"name": "10k", "date": "2027-06-01", "distance_km": "10"}],
    }
    assert ("grow_easy_runs = true" in generate(form, TODAY).season_toml) is grow
