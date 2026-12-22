"""Phase rules → weeks and the overrides (T-06). The 2026 reference, week for week, is in
tests/test_golden_2026.py."""

from dataclasses import replace
from datetime import date, timedelta
from itertools import pairwise

import pytest

from ttg.expand import expand
from ttg.export import long_run_text, quality_text
from ttg.model import (
    EasyRuns,
    LongRun,
    Plan,
    Priority,
    Race,
    Season,
    SeasonError,
    Session,
    SessionType,
    WarningCode,
    Week,
    WeekKind,
    WeekOverride,
    round_km,
)
from ttg.sessions import capped_interval_session, interval_limit_km, interval_session, work_km
from ttg.spec import load_season
from ttg.texts import ENGLISH

import support
from support import SEASONS, TODAY

H, I, T, MP, S, NONE = (
    SessionType.HILLS, SessionType.INTERVALS, SessionType.THRESHOLD,
    SessionType.MARATHON_PACE, SessionType.STRIDES, SessionType.NONE,
)  # fmt: skip
BUILD, DELOAD, SPECIFIC = WeekKind.BUILD, WeekKind.DELOAD, WeekKind.SPECIFIC
TAPER, RACE, RECOVERY, BRIDGE = WeekKind.TAPER, WeekKind.RACE, WeekKind.RECOVERY, WeekKind.BRIDGE

START = date(2027, 5, 3)  # a Monday
MARATHON = Race("Marathon", date(2027, 10, 10), 42.195)  # week 23 from START
FIRST_SPECIFIC = 17  # of the MARATHON-only plan: build 1–16, specific 17–21, taper 22–23


def season(*races: Race, **fields) -> Season:
    fields.setdefault("start", START)
    return support.season(*races, **fields)


def plan_of(*races: Race, **fields) -> Plan:
    return expand(season(*races, **fields), TODAY)


def week_on(day: date) -> int:
    return (day - START).days // 7 + 1


def kinds(plan: Plan) -> list[WeekKind]:
    return [week.kind for week in plan.weeks]


def quality_types(weeks: list[Week]) -> list:
    return [week.quality.type if isinstance(week.quality, Session) else "race" for week in weeks]


def long_run_kms(weeks: list[Week]) -> list[int | None]:
    return [week.long_run.km if isinstance(week.long_run, LongRun) else None for week in weeks]


@pytest.fixture(scope="module")
def plan_2026() -> Plan:
    return expand(load_season(SEASONS / "2026.toml"), TODAY)


# --- week kinds and the 3:1 cycle ------------------------------------------------------


def test_2026_week_kinds(plan_2026):
    assert kinds(plan_2026) == [
        BUILD, BUILD, BUILD, DELOAD, BUILD, BUILD, BUILD, DELOAD,  # build 1–8
        SPECIFIC, SPECIFIC, SPECIFIC, DELOAD, SPECIFIC, SPECIFIC,  # ultra specific 9–14
        TAPER, TAPER, RACE,  # ultra taper 15–17
        RECOVERY, RECOVERY,  # 18–19
        BRIDGE, SPECIFIC,  # marathon specific 20–21: the bridge back after the recovery (D-050)
        TAPER, RACE,  # 22–23
    ]  # fmt: skip


def test_the_cycle_restarts_after_the_bridge_week():
    half = Race("Half", date(2027, 6, 27), 21.0975)  # week 8; recovery 9–10
    assert kinds(plan_of(half, MARATHON))[8:15] == [RECOVERY, RECOVERY, BRIDGE, BUILD, BUILD, BUILD, DELOAD]


def test_no_bridge_week_without_a_recovery_block():
    half = Race("Half", date(2027, 6, 27), 21.0975, recovery_weeks=0)
    assert BRIDGE not in kinds(plan_of(half, MARATHON))


def test_the_cycle_continues_from_build_into_the_specific_block():
    plan = plan_of(MARATHON)  # weeks 13–21
    assert kinds(plan)[12:21] == [BUILD, BUILD, BUILD, DELOAD, SPECIFIC, SPECIFIC, SPECIFIC, DELOAD, SPECIFIC]


# --- quality runs ------------------------------------------------------------------------


def test_build_rotation_h_i_t_each_type_progressing():
    loading = [week for week in plan_of(MARATHON).weeks if week.kind is BUILD]
    sessions = [week.quality for week in loading[:7]]
    assert [(s.type, s.reps, s.minutes) for s in sessions] == [
        (H, 6, 1), (I, 5, 3), (T, 3, 8), (H, 7, 1), (I, 6, 3), (T, 3, 10), (H, 8, 1),
    ]  # fmt: skip


def test_ultra_specific_block_continues_the_build_rotation(plan_2026):
    assert quality_types([plan_2026.weeks[n - 1] for n in (9, 10, 11, 13, 14)]) == [H, I, T, H, I]


@pytest.mark.parametrize(
    ("distance_km", "expected"),
    [(42.195, [MP, MP]), (21.0975, [T, T]), (10, [I, T])],
)
def test_specific_block_quality_by_race_type(distance_km, expected):
    plan = plan_of(replace(MARATHON, distance_km=distance_km))
    specific = [week for week in plan.weeks if week.kind is SPECIFIC]
    assert quality_types(specific[:2]) == expected


@pytest.mark.parametrize(
    ("distance_km", "expected"),
    # The loading weeks of each block: 6 weeks with a deload, the half's 4 with a deload, the 10 km's 3
    # with a deload (the 3:1 cycle runs on from the build).
    [(42.195, [H, T, H, T]), (30, [H, T, H, T]), (21.0975, [H, T, H]), (10, [H, I]), (101, [H, H, H, T])],
)
def test_a_hilly_races_specific_block_alternates_hill_repeats_with_its_own_intensity(distance_km, expected):
    """D-041: hills every other quality run; threshold instead of marathon pace. D-082: a big hilly ultra
    runs hills instead of intervals in its last weeks."""
    plan = plan_of(replace(MARATHON, distance_km=distance_km, hilly=True))
    assert quality_types([week for week in plan.weeks if week.kind is SPECIFIC]) == expected


def test_a_hilly_marathon_has_no_mp_km_in_its_long_runs():
    hilly = plan_of(replace(MARATHON, hilly=True)).weeks
    flat = plan_of(MARATHON).weeks
    assert all(not isinstance(w.long_run, LongRun) or w.long_run.mp_km == 0 for w in hilly)
    # Only the MP km go: the long runs themselves are the flat marathon's.
    assert long_run_kms(hilly) == long_run_kms(flat)


def test_hilly_changes_only_the_specific_block():
    hilly, flat = plan_of(replace(MARATHON, hilly=True)).weeks, plan_of(MARATHON).weeks

    def sheet_row(week: Week) -> tuple:
        """What the sheet prints of the week."""
        return week.kind, week.easy, quality_text(week.quality, ENGLISH), long_run_text(week.long_run, ENGLISH)

    changed = {h.kind for h, f in zip(hilly, flat, strict=True) if sheet_row(h) != sheet_row(f)}
    assert changed == {SPECIFIC}


def test_specific_10k_alternation_continues_each_types_progression():
    plan = plan_of(replace(MARATHON, distance_km=10))
    build_intervals = sum(1 for w in plan.weeks if w.kind is BUILD and w.quality.type is I)
    first_specific = next(w for w in plan.weeks if w.kind is SPECIFIC)
    other_km = sum(first_specific.easy) + first_specific.long_run_km
    assert first_specific.quality == capped_interval_session(build_intervals, plan.paces, 12, other_km)


def test_intervals_hold_within_daniels_limit_for_their_week():
    plan = plan_of(MARATHON)
    intervals = [w for w in plan.weeks if isinstance(w.quality, Session) and w.quality.type is I]
    for week in intervals:
        assert round_km(work_km(week.quality, plan.paces.interval)) <= interval_limit_km(week.planned_km)
    assert intervals[-1].quality == interval_session(2)  # 5 × 4′: 6 × 4′ would be 6 km in a 59 km week


def test_a_small_week_gets_fewer_interval_reps_rather_than_passing_daniels_limit():
    """3 runs a week of 5 km easy (the coach review's intermediate season, S12): 5 × 3′ is about 3 km
    at I in a 29 km week, past 8 %; the first step loses reps instead, and no W-7 is left."""
    plan = plan_of(replace(MARATHON, distance_km=18), load=replace(support.LOAD, easy_run_km=5, runs_per_week=3))
    intervals = [w for w in plan.weeks if isinstance(w.quality, Session) and w.quality.type is I]
    assert intervals[0].quality == Session(I, reps=3, minutes=3)  # later weeks grow (D-068)
    assert WarningCode.INTERVAL_VOLUME not in {warning.code for warning in plan.warnings}


def test_deload_taper_race_and_recovery_quality(plan_2026):
    weeks = {week.number: week for week in plan_2026.weeks}
    assert weeks[4].quality == Session(S)
    assert weeks[15].quality == weeks[16].quality == Session(T, reps=6, km=1)
    assert weeks[17].quality == Session(S)  # strides keep the legs sharp before the race
    assert weeks[18].quality.type is weeks[19].quality.type is NONE


# --- C races -------------------------------------------------------------------------------


TUNE_UP = Race("Tune-up 10 km", START + timedelta(weeks=1, days=6), 10, Priority.C)  # Sunday, week 2
TUNE_UP_HALF = replace(TUNE_UP, name="Tune-up half", distance_km=21.0975)


def test_a_c_race_up_to_10_km_replaces_the_quality_run_and_counts_its_distance():
    week = plan_of(TUNE_UP, MARATHON).weeks[1]
    assert week.quality == TUNE_UP
    assert week.quality_km == 10
    assert week.long_run == LongRun(17)
    assert week.planned_km == sum(week.easy) + 10 + 17


def test_the_rotation_continues_with_the_session_a_c_race_replaced():
    loading = [week for week in plan_of(TUNE_UP, MARATHON).weeks if week.kind is BUILD]
    assert quality_types(loading[:4]) == [H, "race", I, T]


def test_a_longer_c_race_replaces_the_long_run_and_the_quality_run():
    weeks = plan_of(TUNE_UP_HALF, MARATHON).weeks
    assert (weeks[1].quality, weeks[1].long_run, weeks[1].long_run_km) == (Session(NONE), TUNE_UP_HALF, 21)
    assert weeks[1].planned_km == sum(weeks[1].easy) + 21
    # Neither progression advanced: week 3 continues where week 1 stopped.
    assert (weeks[2].quality.type, weeks[2].long_run) == (I, LongRun(17))


def test_a_deload_after_three_long_c_races_reduces_the_starting_long_run():
    """The C races took every long run before the deload, so there is no last loading long run."""
    halves = [replace(TUNE_UP_HALF, name=f"Half {n}", date=START + timedelta(days=6 + 7 * n)) for n in range(3)]
    week_4 = plan_of(*halves, MARATHON).weeks[3]
    assert (week_4.kind, week_4.long_run) == (DELOAD, LongRun(12))  # 75 % of 15, at least an easy run


def test_a_c_race_in_a_recovery_block_warns():
    half = Race("Half", date(2027, 6, 27), 21.0975)  # recovery weeks 9–10
    tune_up = replace(TUNE_UP, date=date(2027, 7, 4))  # Sunday of week 9
    warnings = [w for w in plan_of(half, tune_up, MARATHON).warnings if w.code is WarningCode.RACES_TOO_CLOSE]
    assert [w.week for w in warnings] == [9]
    assert '"Tune-up 10 km" falls in the recovery after "Half"' in warnings[0].message


def test_two_c_races_in_one_week_warn_and_the_first_replaces_the_quality_run():
    second = replace(TUNE_UP, name="Second", date=TUNE_UP.date - timedelta(days=1), distance_km=5)
    plan = plan_of(TUNE_UP, second, MARATHON)
    assert plan.weeks[1].quality == second
    assert [w.week for w in plan.warnings if w.code is WarningCode.RACES_TOO_CLOSE] == [2]


# --- long runs -------------------------------------------------------------------------------


def test_long_run_grows_two_km_a_loading_week_up_to_the_build_cap():
    weeks = plan_of(MARATHON).weeks
    # 3:1 cycle; deloads at 75 % of the last loading week; the marathon's build cap is 24 km.
    assert long_run_kms(weeks[:12]) == [15, 17, 19, 14, 21, 23, 24, 18, 24, 24, 24, 18]


def test_long_run_reaches_the_full_cap_only_in_the_specific_block():
    weeks = plan_of(MARATHON).weeks
    specific = [week for week in weeks if week.kind in (SPECIFIC, DELOAD) and week.number >= FIRST_SPECIFIC]
    assert long_run_kms(specific) == [28, 30, 32, 24, 32]
    assert max(long_run_kms([week for week in weeks if week.kind is BUILD])) < 32


def test_a_build_cap_held_for_four_weeks_rises_by_a_step_up_to_28_km():
    """D-087: a far-away marathon's build weeks hold 24 km for four loading weeks, then 26, then 28 at most."""
    far_marathon = replace(MARATHON, date=date(2027, 12, 5))
    loading = long_run_kms([week for week in plan_of(far_marathon).weeks if week.kind is BUILD])
    assert loading.count(24) == 4
    assert loading.index(24) < loading.index(26) < loading.index(28)
    assert max(loading) == 28


def test_every_marathon_specific_long_run_except_deloads_ends_with_mp_km():
    weeks = [w for w in plan_of(MARATHON).weeks if w.number >= FIRST_SPECIFIC and w.kind in (SPECIFIC, DELOAD)]
    # Weeks 17–21: each distance twice; the deload has none and does not count.
    assert [w.long_run.mp_km for w in weeks] == [6, 6, 8, 0, 8]


def test_no_mp_km_in_the_long_run_of_a_tune_up_race_week():
    tune_up = replace(TUNE_UP, date=date(2027, 8, 29))  # Sunday of week 17, the first MP long run
    weeks = plan_of(tune_up, MARATHON).weeks
    assert weeks[16].quality == tune_up
    assert weeks[16].long_run.mp_km == 0
    assert weeks[17].long_run.mp_km == 6  # the next one starts the MP km
    assert all(w.long_run.mp_km == 0 for w in plan_of(MARATHON).weeks if w.kind is BUILD)


def test_taper_long_runs_reduce_from_the_peak_since_the_last_race(plan_2026):
    weeks = plan_2026.weeks
    # Ultra: computed peak 35 (week 13; week 14's 40 is an override, which changes only
    # its own week): 75 % then 60 %. Marathon: peak 24 → 60 %.
    assert long_run_kms(weeks[14:16]) == [26, 21]
    assert long_run_kms([weeks[21]]) == [14]


def test_the_race_replaces_the_long_run_and_is_not_counted(plan_2026):
    race_week = plan_2026.weeks[16]
    assert race_week.long_run == plan_2026.season.races[0]
    assert race_week.long_run_km == 0
    assert race_week.planned_km == sum(race_week.easy) + race_week.quality_km == 24


def test_recovery_first_week_without_long_run_then_one_easy_run_length(plan_2026):
    assert long_run_kms(plan_2026.weeks[17:19]) == [None, 12]


def test_long_run_restarts_after_a_race_at_the_next_races_build_cap(plan_2026):
    # 75 % of the ultra's peak (35) would be 26; the marathon's build cap is 24. The bridge before it
    # runs halfway from the recovery's 12 km.
    assert long_run_kms(plan_2026.weeks[19:21]) == [18, 24]


def test_long_run_restarts_at_three_quarters_of_a_smaller_previous_peak():
    half = Race("Half", date(2027, 6, 27), 21.0975)  # its specific block peaks at the 21 km cap
    weeks = plan_of(half, MARATHON).weeks
    bridge, after = next(pair for pair in pairwise(weeks) if pair[0].kind is BRIDGE)
    assert after.long_run.km == 16  # 75 % of 21, below the marathon's build cap (24)
    assert bridge.long_run.km == 14  # halfway from the recovery's 12 km


# --- the bridge week (D-050) -------------------------------------------------------------


def test_the_bridge_has_the_weeks_session_at_half_its_reps(plan_2026):
    bridge, after = plan_2026.weeks[19:21]
    assert bridge.quality == Session(MP, reps=1, km=3)  # MP 3 × 3 km, halved and rounded down
    assert after.quality == Session(MP, reps=4, km=3)  # the progression advanced as in any week


def test_the_bridge_in_a_build_phase_halves_the_build_rotations_session():
    half = Race("Half", date(2027, 6, 27), 21.0975)
    weeks = plan_of(half, MARATHON).weeks
    bridge = weeks[10]  # week 11, after the half's race week 8 and recovery 9–10
    assert bridge.kind is BRIDGE
    assert bridge.quality == Session(T, reps=2, minutes=10)  # the rotation's T 4 × 10′, halved


def test_the_bridge_is_halfway_back_from_the_recovery_without_mp_km(plan_2026):
    recovery, bridge, after = plan_2026.weeks[18:21]
    assert (recovery.easy, bridge.easy, after.easy) == ((12, 6), (12, 9), (12, 12))
    assert bridge.long_run == LongRun(18)  # between the recovery's 12 km and the restart's 24 km
    assert after.long_run.mp_km > 0  # the MP alternation starts after the bridge


# --- easy runs -------------------------------------------------------------------------------


def test_easy_runs_are_reduced_in_every_week_that_is_not_a_loading_week():
    half = Race("Half", date(2027, 6, 27), 21.0975)
    expected = {BUILD: (12, 12), SPECIFIC: (12, 12), BRIDGE: (12, 9)}
    for week in plan_of(half, MARATHON).weeks:
        assert week.easy == expected.get(week.kind, (12, 6))


# --- target race ---------------------------------------------------------------------------


def test_weeks_after_the_last_key_race_target_it():
    autumn_10k = Race("Autumn 10 km", date(2027, 11, 7), 10, Priority.C)
    plan = plan_of(MARATHON, autumn_10k)
    assert {week.target for week in plan.weeks} == {MARATHON}


def test_without_key_races_the_longest_race_is_the_target():
    only_c = (replace(MARATHON, priority=Priority.C), replace(TUNE_UP, distance_km=10))
    plan = plan_of(*only_c)
    assert {week.target.name for week in plan.weeks} == {"Marathon"}
    assert set(kinds(plan)) <= {BUILD, DELOAD}


# --- overrides -------------------------------------------------------------------------------


def test_an_override_changes_only_its_own_week():
    plain = plan_of(MARATHON).weeks
    overridden = plan_of(MARATHON, overrides=(WeekOverride(2, long_run_km=30),)).weeks
    assert overridden[1].long_run == LongRun(30)
    assert overridden[2:] == plain[2:]


def test_override_fields():
    overrides = (
        WeekOverride(1, easy=EasyRuns.REDUCED, quality=Session(MP, reps=3, km=3), note="holiday"),
        WeekOverride(2, long_run_km=0),
    )
    first, second = plan_of(MARATHON, overrides=overrides).weeks[:2]
    assert first.easy == (12, 6)
    assert first.quality == Session(MP, reps=3, km=3)
    assert first.quality_km == 13  # 9 km at MP + 24′ easy at 5:37
    assert first.note == "holiday"
    assert second.long_run is None
    assert second.planned_km == sum(second.easy) + second.quality_km


def test_a_long_run_override_keeps_the_mp_km_up_to_its_length():
    plan = plan_of(MARATHON)
    mp_week = next(w for w in plan.weeks if w.kind is SPECIFIC)
    overridden = plan_of(MARATHON, overrides=(WeekOverride(mp_week.number, long_run_km=4),))
    assert overridden.weeks[mp_week.number - 1].long_run == LongRun(4, 4)


@pytest.mark.parametrize(
    ("override", "field"),
    [
        (WeekOverride(23, long_run_km=10), "23.long_run_km"),  # the marathon's race week
        (WeekOverride(2, quality=Session(T, reps=3, minutes=10)), "2.quality"),  # the 10 km tune-up's week
    ],
)
def test_an_override_cannot_replace_a_race(override, field):
    """D-038: the race would vanish from its cell while the day stays bold."""
    with pytest.raises(SeasonError, match=rf'^overrides\.{field}: the [a-z ]+ of week \d+ is the race "'):
        plan_of(TUNE_UP, MARATHON, overrides=(override,))


def test_an_override_may_change_the_other_cells_of_a_race_week():
    week_2 = plan_of(TUNE_UP, MARATHON, overrides=(WeekOverride(2, long_run_km=0),)).weeks[1]
    assert (week_2.quality, week_2.long_run) == (TUNE_UP, None)


def test_an_override_past_the_end_is_an_error():
    with pytest.raises(SeasonError, match=r"^overrides\.24: the plan has only 23 weeks$"):
        plan_of(MARATHON, overrides=(WeekOverride(24, note="x"),))
