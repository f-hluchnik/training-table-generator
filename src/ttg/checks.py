"""Warnings W-3 to W-15 (TRAINING_MODEL.md §7, D-031, D-043, D-054, D-079, D-082); W-16 also here.

Each check is a small function of the plan with a named threshold. W-1 and W-2
come from the layout (D-029) and the expansion; `ttg.expand` merges them with these.
Warnings never stop the build (D-001) and are not printed on the sheet (D-027).
Pure (D-013).
"""

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import replace
from fractions import Fraction
from itertools import pairwise
from types import MappingProxyType

from ttg import long_run
from ttg.messages import Message, message
from ttg.model import (
    ADVANCED_SECOND_QUALITY_MIN_RUNS,
    LONG_ULTRA_FROM_KM,
    MAX_RUNS_PER_WEEK,
    NO_INTERVAL_WEEKS_AFTER_ULTRA,
    LongRun,
    Plan,
    PlanWarning,
    Race,
    RaceType,
    Session,
    SessionType,
    WarningCode,
    Week,
    WeekKind,
    round_km,
)
from ttg.paces import derive_paces
from ttg.sessions import (
    MAX_HILL_MINUTES,
    MAX_HILL_REP_MINUTES,
    MAX_INTERVAL_KM,
    MAX_INTERVAL_SHARE_OF_WEEK,
    MAX_THRESHOLD_MINUTES,
    interval_limit_km,
    work_km,
    work_minutes,
)

# W-3: planned km more than 10 % above the previous loading week. A common heuristic
# with weak evidence [source 21]. It compares the easy runs and the long run only: the
# quality km are an estimate that swings with the session type (owner, S5, D-031).
MAX_WEEKLY_RAMP = 0.10
# [owner, S13] What W-4 suggests; not where the easy runs are meant to be short (D-067). Easy runs
# grow only on request, and not past the cap: from there a third easy run is the advice (D-079).
NO_ADVICE_WEEKS = (WeekKind.TAPER, WeekKind.RECOVERY)
# [owner, S14] A warning on a third or more of the plan's weeks points at the inputs: the plan then
# also suggests, once, what to change in them (D-072).
PLAN_ADVICE_SHARE = Fraction(1, 3)
# W-6: at most 40′ at threshold in one session [source 5]; the same cap holds the T progression.
MAX_THRESHOLD_SESSION_MINUTES = MAX_THRESHOLD_MINUTES
# W-7: Daniels' limit for I pace in one session, the one the I progression holds within
# (`ttg.sessions`, D-030); only an override can pass it. Compared in whole km (D-031).
# W-8 [default]: an overridden threshold pace this far from the derived one.
MAX_THRESHOLD_DEVIATION_SECONDS = 10
# W-9: the hill limits the H progression keeps (`ttg.sessions`, D-043): reps of at most 2′ [owner],
# at most 20′ of effort [source 31, 32]. Only an override can pass them. Reps given in km are timed
# at easy pace, as the km estimate counts hill efforts (TRAINING_MODEL.md §3).
# W-10 [default, coach S11]: in a loading or bridge week, a quality run longer than the long run means
# the starting load is too small for the session; a taper's short threshold run may be longer.
QUALITY_CHECKED_WEEKS = (WeekKind.BUILD, WeekKind.SPECIFIC, WeekKind.BRIDGE)
# W-11: the first long run that novice plans start from, below which the beginner mode fits better
# (D-054): Higdon's novice 10K about 4.8 km [source 35], novice half 6.4 km [source 36], and a
# comfortable 10 km before a marathon plan [source 39]; the ultra as the marathon [default].
STARTING_LONG_RUN_KM: Mapping[RaceType, int] = MappingProxyType(
    {RaceType.TEN_K: 5, RaceType.HALF: 6, RaceType.MARATHON: 10, RaceType.ULTRA: 10}
)
# W-12: marathoners who ran under 30 km a week had about twice the injury risk, a retrospective
# association [source 43]. The beginner's only warning, worded to encourage (owner, S11).
MARATHON_BASE_WEEK_KM = 30
# W-13 [owner, S15]: easy runs longer than the cap each are better shared among more easy runs, up to
# 3 of them (D-079).
MAX_SUGGESTED_EASY_RUNS = 3
# W-14 [default, D-082]: the longest run before a big ultra, at least this; more before a long one.
MIN_ULTRA_PEAK_LONG_RUN_KM, MIN_LONG_ULTRA_PEAK_LONG_RUN_KM = 25, 30


def check(plan: Plan) -> tuple[PlanWarning, ...]:
    """Warnings W-3 to W-11 of the plan's weeks and paces (not W-1 and W-2, which come with the plan)."""
    warnings: list[PlanWarning] = []
    for weekly_check in _WEEKLY_CHECKS:
        warnings += weekly_check(plan)
    warnings += pace_consistency(plan)
    warnings += below_starting_level(plan)
    warnings += long_easy_runs(plan)
    warnings += short_ultra_long_run(plan)
    warnings += intervals_after_ultra(plan)
    warnings += fast_manual_mp(plan)
    warnings += advanced_unused(plan)
    warnings += plan_advice(plan, warnings)
    return tuple(warnings)


def plan_advice(plan: Plan, warnings: Sequence[PlanWarning]) -> Iterator[PlanWarning]:
    """One warning about the whole plan for each frequent W-4 or W-10, saying what to change (D-072)."""
    remedies = (
        (WarningCode.LONG_RUN_SHARE, message("advice.problem.long_run_share"), _more_running(plan)),
        (
            WarningCode.QUALITY_LONGER_THAN_LONG_RUN,
            message("advice.problem.quality_longer"),
            message("advice.remedy.start_higher"),
        ),
    )
    for code, problem, remedy in remedies:
        count = len({warning.week for warning in warnings if warning.code is code})
        if count >= PLAN_ADVICE_SHARE * len(plan.weeks):
            yield PlanWarning(
                code, None, message("advice.plan", count=count, total=len(plan.weeks), problem=problem, remedy=remedy)
            )


def _more_running(plan: Plan) -> Message:
    runs = plan.season.load.runs_per_week
    if runs < MAX_RUNS_PER_WEEK:
        return message("advice.remedy.more_runs", current=runs, runs=runs + 1)
    return message("advice.remedy.longer_easy")


def check_beginner(plan: Plan) -> tuple[PlanWarning, ...]:
    """A beginner's plan gets only W-12, an encouragement rather than a correction (owner, S11, D-054)."""
    return tuple(marathon_base(plan))


def weekly_ramp(plan: Plan) -> Iterator[PlanWarning]:
    """W-3: not after a deload, taper, race or recovery week, which are meant to be lower."""
    for previous, week in pairwise(plan.weeks):
        if not (previous.kind.is_loading and week.kind.is_loading):
            continue
        before, after = _easy_and_long_km(previous), _easy_and_long_km(week)
        if after > before * (1 + MAX_WEEKLY_RAMP):
            yield PlanWarning(
                WarningCode.WEEKLY_RAMP,
                week.number,
                message(
                    "ramp",
                    after=after,
                    change=_percent(after / before - 1, sign=True),
                    previous=previous.number,
                    before=before,
                    limit=_percent(MAX_WEEKLY_RAMP),
                ),
            )


def long_run_share(plan: Plan) -> Iterator[PlanWarning]:
    """W-4: not for a race in the long run's place, which is not a long run (D-039)."""
    for week in _weeks_with_a_long_run(plan):
        if long_run.dominates(week.long_run_km, week.planned_km):
            advice = _share_advice(plan, week)
            yield PlanWarning(
                WarningCode.LONG_RUN_SHARE,
                week.number,
                message(
                    "long_run_share",
                    share=_percent(week.long_run_km / week.planned_km),
                    week_km=week.planned_km,
                    limit=_percent(long_run.MAX_SHARE_OF_WEEK),
                    advice=advice,
                ),
            )


def long_run_above_cap(plan: Plan) -> Iterator[PlanWarning]:
    """W-5: only an override or a long starting long run can pass the cap of the target race.

    Not for a race in the long run's place: a long C race is not a long run (D-039).
    """
    for week in _weeks_with_a_long_run(plan):
        if week.target is None:  # maintenance: no race, no cap of one
            continue
        cap = long_run.cap(week.target.type)
        if week.long_run_km > cap:
            yield PlanWarning(
                WarningCode.LONG_RUN_ABOVE_CAP,
                week.number,
                message(
                    "long_run_above_cap",
                    km=week.long_run_km,
                    cap=cap,
                    race=week.target.name,
                    type=_race_type(week.target.type),
                ),
            )


def quality_longer_than_long_run(plan: Plan) -> Iterator[PlanWarning]:
    """W-10: the quality run's estimate includes its warm-up and cool-down (TRAINING_MODEL.md §3)."""
    for week in _weeks_with_a_long_run(plan):
        if week.kind in QUALITY_CHECKED_WEEKS and week.quality_km > week.long_run_km:
            yield PlanWarning(
                WarningCode.QUALITY_LONGER_THAN_LONG_RUN,
                week.number,
                message("quality_longer", quality_km=week.quality_km, long_km=week.long_run_km),
            )


def below_starting_level(plan: Plan) -> Iterator[PlanWarning]:
    """W-11: compared with the first week's target race; the beginner mode builds up more gently."""
    first_long_run_km = plan.season.load.long_run_km
    target = plan.weeks[0].target
    if target is None:
        return
    starting_km = STARTING_LONG_RUN_KM[target.type]
    if first_long_run_km < starting_km:
        yield PlanWarning(
            WarningCode.BELOW_STARTING_LEVEL,
            None,
            message(
                "below_starting_level",
                km=first_long_run_km,
                race=target.name,
                type=_race_type(target.type),
                start_km=starting_km,
            ),
        )


def marathon_base(plan: Plan) -> Iterator[PlanWarning]:
    """W-12: for a marathon or longer, the plan's biggest week."""
    long_races = [race for race in plan.season.races if race.is_key and race.type in _LONG_RACES]
    biggest_km = max(week.planned_km for week in plan.weeks)
    if long_races and biggest_km < MARATHON_BASE_WEEK_KM:
        yield PlanWarning(
            WarningCode.MARATHON_BASE,
            None,
            message("marathon_base", km=biggest_km, base_km=MARATHON_BASE_WEEK_KM),
        )


def long_easy_runs(plan: Plan) -> Iterator[PlanWarning]:
    """W-13: once, from the first week whose easy runs are each longer than the cap, if there are fewer than 3."""
    if not _fewer_than_suggested_easy_runs(plan):
        return
    cap = plan.season.load.easy_run_cap_km
    for week in plan.weeks:
        if week.easy and min(week.easy) > cap:
            yield PlanWarning(
                WarningCode.LONG_EASY_RUNS,
                None,
                message("long_easy_runs", week=week.number, cap=cap, remedy=_more_running(plan)),
            )
            return


def threshold_volume(plan: Plan) -> Iterator[PlanWarning]:
    """W-6."""
    for week, session in _sessions_of(plan, SessionType.THRESHOLD):
        minutes = work_minutes(session, plan.paces_at(week.number).threshold)
        if minutes > MAX_THRESHOLD_SESSION_MINUTES:
            yield PlanWarning(
                WarningCode.THRESHOLD_VOLUME,
                week.number,
                message("threshold_volume", minutes=minutes, limit=MAX_THRESHOLD_SESSION_MINUTES),
            )


def interval_volume(plan: Plan) -> Iterator[PlanWarning]:
    """W-7."""
    for week, session in _sessions_of(plan, SessionType.INTERVALS):
        km = round_km(work_km(session, plan.paces_at(week.number).interval))
        limit = interval_limit_km(week.planned_km)
        if km > limit:
            yield PlanWarning(
                WarningCode.INTERVAL_VOLUME,
                week.number,
                message(
                    "interval_volume",
                    km=km,
                    limit=limit,
                    max_km=MAX_INTERVAL_KM,
                    share=_percent(MAX_INTERVAL_SHARE_OF_WEEK),
                    week_km=week.planned_km,
                ),
            )


def hill_volume(plan: Plan) -> Iterator[PlanWarning]:
    """W-9: one warning per session, naming each limit it passes."""
    for week, session in _sessions_of(plan, SessionType.HILLS):
        rep_minutes = work_minutes(replace(session, reps=1), plan.paces.easy)
        total_minutes = work_minutes(session, plan.paces.easy)
        passed = {}
        if rep_minutes > MAX_HILL_REP_MINUTES:
            passed["reps"] = message("hill.reps", minutes=rep_minutes, limit=MAX_HILL_REP_MINUTES)
        if total_minutes > MAX_HILL_MINUTES:
            passed["total"] = message("hill.total", minutes=total_minutes, limit=MAX_HILL_MINUTES)
        if len(passed) == 2:
            yield PlanWarning(WarningCode.HILL_VOLUME, week.number, message("hill.both", **passed))
        elif passed:
            yield PlanWarning(
                WarningCode.HILL_VOLUME, week.number, message("hill.one", what=next(iter(passed.values())))
            )


def pace_consistency(plan: Plan) -> Iterator[PlanWarning]:
    """W-8: compares an overridden threshold pace with the one derived from the race result."""
    paces = plan.season.paces
    if paces.threshold is None or paces.race_result is None:
        return
    derived = derive_paces(paces.race_result.distance_km, paces.race_result.time).threshold
    deviation = paces.threshold.seconds_per_km - derived.seconds_per_km
    if abs(deviation) > MAX_THRESHOLD_DEVIATION_SECONDS:
        direction = message("direction.faster" if deviation < 0 else "direction.slower")
        yield PlanWarning(
            WarningCode.PACE_CONSISTENCY,
            None,
            message(
                "pace_consistency",
                pace=paces.threshold.format(),
                deviation=abs(deviation),
                direction=direction,
                derived=derived.format(),
                limit=MAX_THRESHOLD_DEVIATION_SECONDS,
            ),
        )


def short_ultra_long_run(plan: Plan) -> Iterator[PlanWarning]:
    """W-14: the longest run since the previous A or B race, against what a big ultra asks for."""
    previous_race_week = 0
    for week in plan.weeks:
        race = week.long_run
        if week.kind is not WeekKind.RACE or not isinstance(race, Race):
            continue
        if race.is_big_ultra:
            minimum = (
                MIN_LONG_ULTRA_PEAK_LONG_RUN_KM
                if race.distance_km >= LONG_ULTRA_FROM_KM
                else MIN_ULTRA_PEAK_LONG_RUN_KM
            )
            before = plan.weeks[previous_race_week : week.number - 1]
            peak_km = max((earlier.long_run_km for earlier in before), default=0)
            if peak_km < minimum:
                yield PlanWarning(
                    WarningCode.SHORT_ULTRA_LONG_RUN,
                    week.number,
                    message("short_ultra_long_run", race=race.name, peak_km=peak_km, minimum_km=minimum),
                )
        previous_race_week = week.number


def intervals_after_ultra(plan: Plan) -> Iterator[PlanWarning]:
    """W-15: only an override can put intervals this soon after a big ultra."""
    ultra_weeks = [
        (week.number, week.long_run)
        for week in plan.weeks
        if isinstance(week.long_run, Race) and week.long_run.is_big_ultra
    ]
    for week, _ in _sessions_of(plan, SessionType.INTERVALS):
        for race_week, race in ultra_weeks:
            if 0 < week.number - race_week <= NO_INTERVAL_WEEKS_AFTER_ULTRA:
                yield PlanWarning(
                    WarningCode.INTERVALS_AFTER_ULTRA,
                    week.number,
                    message(
                        "intervals_after_ultra",
                        race=race.name,
                        weeks=message("weeks", count=week.number - race_week),
                    ),
                )


def advanced_unused(plan: Plan) -> Iterator[PlanWarning]:
    """W-18: the advanced level changes the plan only with a marathon or 5 or more runs a week (D-094)."""
    load = plan.season.load
    if (
        load.advanced
        and not load.second_quality
        and not any(race.type is RaceType.MARATHON for race in plan.season.races)
    ):
        yield PlanWarning(
            WarningCode.ADVANCED_UNUSED,
            None,
            message("advanced_unused", runs=ADVANCED_SECOND_QUALITY_MIN_RUNS),
        )


def fast_manual_mp(plan: Plan) -> Iterator[PlanWarning]:
    """W-16: a given marathon pace well ahead of the race result, used from the start."""
    paces = plan.season.paces
    uses_mp = any(
        (isinstance(week.quality, Session) and week.quality.type is SessionType.MARATHON_PACE)
        or (isinstance(week.long_run, LongRun) and week.long_run.mp_km)
        for week in plan.weeks
    )
    if paces.mp is None or paces.race_result is None or not uses_mp:
        return
    derived = derive_paces(paces.race_result.distance_km, paces.race_result.time).mp
    lead = derived.seconds_per_km - paces.mp.seconds_per_km
    if lead > MAX_THRESHOLD_DEVIATION_SECONDS:
        yield PlanWarning(
            WarningCode.GOAL_PACE,
            None,
            message("fast_manual_mp", pace=paces.mp.format(), lead=lead, derived=derived.format()),
        )


_WEEKLY_CHECKS: tuple[Callable[[Plan], Iterator[PlanWarning]], ...] = (
    weekly_ramp,
    long_run_share,
    long_run_above_cap,
    threshold_volume,
    interval_volume,
    hill_volume,
    quality_longer_than_long_run,
)
_LONG_RACES = (RaceType.MARATHON, RaceType.ULTRA)


def _race_type(race_type: RaceType) -> Message:
    return message(f"racetype.{race_type}")


def _percent(share: float, sign: bool = False) -> str:
    """0.12 → "12 %" (or "+12 %"), as the sheet writes percentages."""
    return f"{'+' if sign else ''}{round(share * 100)} %"


def _share_advice(plan: Plan, week: Week) -> Message | str:
    """What W-4 suggests: longer easy runs, up to the cap; at the cap, one more easy run instead (D-079)."""
    if week.kind in NO_ADVICE_WEEKS:
        return ""
    easy = _regular_easy_runs(plan, week)
    cap = plan.season.load.easy_run_cap_km
    if easy and min(easy) >= cap:
        advice = message("long_run_share.advice.at_cap", cap=cap, remedy=_more_running(plan))
        return advice if _fewer_than_suggested_easy_runs(plan) else ""
    return message("long_run_share.advice.extend" if plan.season.load.grow_easy_runs else "long_run_share.advice.grow")


def _regular_easy_runs(plan: Plan, week: Week) -> tuple[int, ...]:
    """The easy runs of the week; in a lighter one, those of the loading week before it."""
    if week.kind.is_loading:
        return week.easy
    before = [earlier.easy for earlier in plan.weeks[: week.number - 1] if earlier.kind.is_loading]
    return before[-1] if before else week.easy


def _fewer_than_suggested_easy_runs(plan: Plan) -> bool:
    return plan.season.load.easy_runs_per_week < MAX_SUGGESTED_EASY_RUNS


def _easy_and_long_km(week: Week) -> int:
    return sum(week.easy) + week.long_run_km


def _weeks_with_a_long_run(plan: Plan) -> Iterator[Week]:
    return (week for week in plan.weeks if isinstance(week.long_run, LongRun))


def _sessions_of(plan: Plan, session_type: SessionType) -> Iterator[tuple[Week, Session]]:
    for week in plan.weeks:
        for session in (week.quality, week.second_quality):
            if isinstance(session, Session) and session.type is session_type:
                yield week, session
