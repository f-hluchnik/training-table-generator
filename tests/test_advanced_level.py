"""The advanced level (D-094): a second quality run with 5 or more runs a week, easy runs up to 12 km, W-18."""

import pytest

from ttg.expand import expand
from ttg.export import export
from ttg.model import ADVANCED_EASY_RUN_CAP_KM, EASY_RUN_CAP_KM, SessionType, WarningCode, WeekKind
from ttg.spec import parse_season_text

from support import TODAY

SEASON = """
start = 2027-01-04

[[race]]
name = "Prague"
date = 2027-05-09
distance_km = 42.195

[paces]
race_result = { distance_km = 10, time = "44:00" }

[load]
easy_run_km = 9
long_run_km = 18
runs_per_week = RUNS
advanced = ADVANCED
"""


def season(runs, advanced):
    return SEASON.replace("RUNS", str(runs)).replace("ADVANCED", str(advanced).lower())


def plan_for(runs=5, advanced=True, extra=""):
    text = season(runs, advanced) + extra
    return expand(parse_season_text(text), TODAY)


def test_an_advanced_runner_with_five_runs_has_a_second_quality_run_in_loading_weeks():
    plan = plan_for()
    loading = [week for week in plan.weeks if week.kind in (WeekKind.BUILD, WeekKind.SPECIFIC)]
    assert loading
    for week in loading:
        assert week.second_quality is not None
        assert week.second_quality.type in (SessionType.THRESHOLD, SessionType.INTERVALS)
        assert week.second_quality.type is not week.quality.type  # never two of a kind in a week
        assert week.second_quality_km > 0


def test_the_other_weeks_have_strides_or_nothing_and_every_week_keeps_the_runs_a_week():
    plan = plan_for()
    for week in plan.weeks:
        assert week.second_quality is not None
        if week.kind in (WeekKind.DELOAD, WeekKind.TAPER, WeekKind.RACE):
            assert week.second_quality.type is SessionType.STRIDES
        runs = len(week.easy) + 2 + (week.second_quality.type is not SessionType.NONE)
        if week.kind is not WeekKind.RECOVERY and week.long_run is not None and week.kind is not WeekKind.RACE:
            assert runs == 5


def test_the_second_quality_run_counts_in_the_week():
    week = next(week for week in plan_for().weeks if week.kind is WeekKind.BUILD)
    assert week.planned_km == sum(week.easy) + week.quality_km + week.second_quality_km + week.long_run_km


def test_six_runs_leave_three_easy_runs_and_four_runs_no_second_quality():
    six = next(week for week in plan_for(runs=6).weeks if week.kind is WeekKind.BUILD)
    assert len(six.easy) == 3
    assert all(week.second_quality is None for week in plan_for(runs=4).weeks)


def test_an_intermediate_plan_has_no_second_quality_run():
    plan = plan_for(advanced=False)
    assert all(week.second_quality is None for week in plan.weeks)
    assert not export(plan)["second_quality"]
    assert all("quality2" not in week for week in export(plan)["weeks"])


def test_the_sheet_carries_the_second_run_and_its_code_is_in_the_legend():
    document = export(plan_for())
    assert document["second_quality"] is True
    build = next(week for week in document["weeks"] if week["kind"] == "build")
    assert build["quality2"]["text"].startswith(("T:", "I:"))
    assert {"T", "I"} <= {entry["code"] for entry in document["paces"]}


def test_the_easy_runs_of_an_advanced_runner_may_pass_ten_km():
    assert (EASY_RUN_CAP_KM, ADVANCED_EASY_RUN_CAP_KM) == (10, 12)
    extra = "\ngrow_easy_runs = true\n"
    text = season(6, True).replace("advanced = true", "advanced = true" + extra.rstrip())
    plan = expand(parse_season_text(text.replace("easy_run_km = 9", "easy_run_km = 11")), TODAY)
    assert max(max(week.easy) for week in plan.weeks) <= ADVANCED_EASY_RUN_CAP_KM
    assert max(max(week.easy) for week in plan.weeks) > EASY_RUN_CAP_KM


@pytest.mark.parametrize(
    ("runs", "race", "warned"),
    [(4, "42.195", False), (5, "42.195", False), (5, "21.0975", False), (4, "21.0975", True)],
)
def test_w18_says_when_advanced_changes_nothing(runs, race, warned):
    text = season(runs, True).replace("42.195", race)
    codes = [warning.code for warning in expand(parse_season_text(text), TODAY).warnings]
    assert (WarningCode.ADVANCED_UNUSED in codes) is warned


def test_the_w18_message_is_in_the_sheets_language():
    text = season(4, True).replace("42.195", "21.0975") + '\n[sheet]\nlanguage = "cs"\n'
    messages = [w["message"] for w in export(expand(parse_season_text(text), TODAY))["warnings"] if w["code"] == "W-18"]
    assert messages and "pokročil" in messages[0]
