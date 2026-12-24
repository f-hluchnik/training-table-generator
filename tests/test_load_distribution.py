"""How the week's load is spread (T-37, D-068–D-073), on the five runner profiles and at their edges."""

from dataclasses import replace
from datetime import date, timedelta
from itertools import pairwise

import pytest

from ttg import beginner, checks, long_run
from ttg.expand import expand
from ttg.messages import message
from ttg.model import EASY_RUN_CAP_KM, Load, PlanWarning, Race, SessionType, WarningCode, WeekKind
from ttg.sessions import session_km, threshold_session, with_added_km
from ttg.spec import load_season

from support import FIXTURES, PACES, TODAY, season

PROFILE_TODAY = date(2026, 12, 3)
TRAIL = Race("Trail", date(2027, 4, 18), 18, hilly=True)
W4, W10 = WarningCode.LONG_RUN_SHARE, WarningCode.QUALITY_LONGER_THAN_LONG_RUN


def profile(name):
    return expand(load_season(FIXTURES / "profiles" / f"{name}.toml"), PROFILE_TODAY)


@pytest.fixture(scope="module")
def intermediate():
    return profile("intermediate")


def trail_plan(**load):
    return expand(season(TRAIL, load=Load(grow_easy_runs=True, **load), start=date(2027, 1, 4)), TODAY)


def plan_advice(plan):
    return {warning.code: warning.message for warning in plan.warnings if warning.week is None}


# --- easy runs grow while the long run dominates (D-068) ----------------------------------


@pytest.mark.parametrize(
    ("runs", "added", "longer"),
    [((5,), 3, (8,)), ((5, 5), 3, (7, 6)), ((9, 5), 9, (10, 10)), ((12, 5), 1, (12, 6))],
)
def test_added_km_go_to_the_shortest_easy_run_up_to_the_cap(runs, added, longer):
    assert with_added_km(runs, added, EASY_RUN_CAP_KM) == longer


def test_the_easy_run_grows_a_km_a_loading_week_from_the_runners_starting_load(intermediate):
    loading = [week.easy for week in intermediate.weeks[:7] if week.kind.is_loading]
    # It holds at 8 km in weeks 6 and 7, where the long run is half the week or less.
    assert loading == [(5,), (6,), (7,), (8,), (8,), (8,)]
    assert all(max(week.easy) <= EASY_RUN_CAP_KM for week in intermediate.weeks)


def test_a_deload_keeps_only_as_much_easy_running_as_the_share_needs(intermediate):
    for before, week in pairwise(intermediate.weeks):
        if week.kind is WeekKind.DELOAD:
            assert week.easy <= before.easy
            assert week.planned_km < before.planned_km


def test_easy_runs_stay_as_given_while_the_long_run_is_half_the_week_or_less():
    plan = trail_plan(easy_run_km=8, long_run_km=10)
    loading = [week for week in plan.weeks if week.kind.is_loading]
    assert not any(long_run.dominates(week.long_run_km, week.planned_km) for week in loading)
    assert {week.easy for week in loading} == {(8, 8)}


def test_a_beginners_easy_run_takes_the_build_step_while_the_long_run_dominates():
    weeks = profile("beginner_half").weeks
    fifth, before = weeks[4], weeks[3]
    assert (before.long_run_km, fifth.long_run_km, fifth.easy) == (6, 8, (4,))  # was a 9 km long run


def test_a_beginners_half_still_peaks_at_18_km():
    assert max(week.long_run_km for week in profile("beginner_half").weeks) == beginner.HALF_MARATHON_PEAK_KM


@pytest.mark.parametrize(("name", "tapered"), [("intermediate", (5,)), ("advanced", (10, 5))])
def test_a_taper_and_race_week_halve_the_grown_easy_run(name, tapered):
    weeks = profile(name).weeks
    assert [week.easy for week in weeks[-2:]] == [tapered, tapered]


def test_a_recovery_week_goes_back_to_the_starting_load():
    weeks = profile("advanced").weeks
    assert {week.easy for week in weeks if week.kind is WeekKind.RECOVERY} == {(10, 5)}


# --- a total beginner (D-069) --------------------------------------------------------------


def test_a_total_beginner_steps_every_loading_week_towards_5_km():
    weeks = profile("total_beginner").weeks
    loading = [week.planned_km for week in weeks if week.kind.is_loading]
    assert loading == [2, 3, 4, 5, 6, 7]


# --- the bridge (D-070) --------------------------------------------------------------------


def test_volume_returns_in_two_steps_after_a_b_race():
    weeks = profile("advanced").weeks
    bridge = next(i for i, week in enumerate(weeks) if week.kind is WeekKind.BRIDGE)
    assert [week.planned_km for week in weeks[bridge - 1 : bridge + 2]] == [25, 38, 44]


# --- advice about the whole plan (D-072) ---------------------------------------------------


def test_a_frequent_long_run_warning_suggests_one_more_run(intermediate):
    assert plan_advice(intermediate)[W4].endswith("consider 4 runs a week instead of 3 (runs_per_week = 4)")
    assert intermediate.warnings[0].week is None  # about the whole plan: first


def test_at_the_most_runs_it_suggests_longer_easy_runs():
    plan = trail_plan(easy_run_km=1, long_run_km=30, runs_per_week=6)
    assert plan_advice(plan)[W4].endswith("consider longer easy runs (easy_run_km)")


@pytest.mark.parametrize(("count", "advised"), [(2, False), (3, True)])
def test_advice_from_a_third_of_the_weeks_on(count, advised):
    plan = trail_plan(easy_run_km=8, long_run_km=10)
    nine_weeks = replace(plan, weeks=plan.weeks[:9])
    warnings = [PlanWarning(W10, week, message("hill.one", what="x")) for week in range(1, count + 1)]
    advice = list(checks.plan_advice(nine_weeks, warnings))
    assert [(warning.code, warning.week) for warning in advice] == ([(W10, None)] if advised else [])
    assert all("starting easy_run_km or long_run_km" in warning.message for warning in advice)


def test_occasional_warnings_get_no_advice():
    assert plan_advice(profile("advanced")) == {}


@pytest.mark.parametrize("name", ["beginner", "beginner_half", "total_beginner"])
def test_a_beginner_gets_no_advice(name):
    assert profile(name).warnings == ()


# --- quality distance ----------------------------------------------------------------------


def test_quality_km_are_the_work_plus_warm_up_jogs_and_cool_down():
    """T 4 × 10′ at 5:05 is 7.9 km of work; 10′ + 3 × 2′ + 10′ at 6:07 add 4.3 km."""
    paces = season(TRAIL, paces=PACES).paces.resolve()
    work = 4 * 10 * 60 / paces.threshold.seconds_per_km
    easy = (10 + 3 * 2 + 10) * 60 / paces.easy.seconds_per_km
    assert session_km(threshold_session(3), paces, easy_run_km=5) == pytest.approx(work + easy)
    assert threshold_session(3).type is SessionType.THRESHOLD


# --- the days ------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["total_beginner", "beginner", "beginner_half", "intermediate", "advanced"])
def test_every_week_has_7_consecutive_days(name):
    days = [day for week in profile(name).weeks for day in week.days]
    assert len(days) == 7 * len(profile(name).weeks)
    assert all(after - before == timedelta(days=1) for before, after in pairwise(days))
