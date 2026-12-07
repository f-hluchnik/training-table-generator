"""A maintenance plan: no race, keep fit (TRAINING_MODEL.md §12, D-075–D-077).

One phase of 3:1 cycles. The first cycle is what the runner runs now; each later cycle adds a
kilometre to the long run and, if the easy runs may grow (D-079), one to an easy run, up to a modest
ceiling. One run a week is a little faster. The deload's long run is the standard one. Pure (D-013).
"""

from collections import Counter
from collections.abc import Iterator, Sequence
from datetime import date

from ttg import beginner, long_run
from ttg.calendar import plan_calendar
from ttg.model import (
    LOADING_WEEKS_PER_DELOAD,
    EasyRuns,
    LongRun,
    Phase,
    PhaseKind,
    PlanWarning,
    Race,
    Season,
    Session,
    SessionType,
    Week,
    WeekKind,
    round_km,
)
from ttg.overrides import apply_overrides
from ttg.paces import TrainingPaces
from ttg.sessions import (
    BUILD_ROTATION,
    EASY_RUN_CAP_KM,
    RUNS_THAT_ARE_NOT_EASY,
    no_session,
    progression_session,
    reduced_easy_runs,
    session_km,
    strides_session,
    with_added_km,
)

CYCLE_WEEKS = LOADING_WEEKS_PER_DELOAD + 1  # the last week of each cycle is the deload

# [default, owner S15] A gentle progression (D-076): each cycle after the first adds 1 km to the long
# run and 1 km to one easy run, until a run is a quarter longer than at the start (at least 1 km
# longer). Keeping fitness needs no growth [source 50].
GROWTH_STEP_KM = 1
MAX_GROWTH_SHARE = 0.25
# [default] The long run does not grow past a half marathon's distance; a longer one stays as it is.
MAX_LONG_RUN_KM = 21

# [default] The faster run repeats gently (D-077): a type takes its next step every second time it
# comes round, and stays at its third. A trained runner takes the build rotation, H, I, T; a beginner
# strides, fartlek and hills.
TIMES_PER_QUALITY_STEP = 2
LAST_QUALITY_STEP = 2
BEGINNER_ROTATION = (SessionType.STRIDES, SessionType.FARTLEK, SessionType.HILLS)


class MaintenanceExpander:
    """The weeks of a maintenance plan.

    `_runs` are the runs besides the long run, longest first. A trained runner's quality run is a run
    of its own, so these are the easy runs; a beginner's is done inside the longest of them (§11).
    """

    def __init__(self, season: Season, today: date, paces: TrainingPaces) -> None:
        self.season = season
        self.paces = paces
        self._calendar = plan_calendar(season, today)
        self._phase = Phase(PhaseKind.MAINTAIN, 1, self._calendar.weeks)
        load = season.load
        not_in_runs = 1 if load.beginner else RUNS_THAT_ARE_NOT_EASY
        self._runs = (load.easy_run_km,) * (load.runs_per_week - not_in_runs)
        self._long_km = load.long_run_km
        self._loading_weeks = 0
        self._sessions_so_far: Counter[SessionType] = Counter()
        # Each week's runs before any cut (for overrides) and as run (a deload's are shorter).
        self._built_runs: dict[int, tuple[int, ...]] = {}
        self._week_runs: dict[int, tuple[int, ...]] = {}

    def weeks(self) -> Iterator[Week]:
        for number in range(1, self._phase.weeks + 1):
            yield self._week(number)

    def _week(self, number: int) -> Week:
        position = (number - 1) % CYCLE_WEEKS
        if position == 0 and number > 1:
            self._grow()
        kind = WeekKind.DELOAD if position == LOADING_WEEKS_PER_DELOAD else WeekKind.BUILD
        long_km = self._long_km
        runs = self._runs
        if kind is WeekKind.DELOAD:
            long_km = long_run.deload(long_km, self.season.load.easy_run_km)
            runs = self._reduced(runs)
        self._built_runs[number], self._week_runs[number] = self._runs, runs
        easy, quality = self._easy_and_quality(kind, runs, long_km)
        return Week(
            number=number,
            days=self._calendar.days(number),
            month=self._calendar.month(number),
            kind=kind,
            phase=self._phase,
            target=None,
            easy=easy,
            quality=quality,
            quality_km=self._quality_km(quality, number),
            long_run=LongRun(long_km),
        )

    # --- progression --------------------------------------------------------------

    def _grow(self) -> None:
        """The next cycle's step: the long run, then the shortest easy run, each up to its ceiling.

        The easy runs grow only when the runner asked for it (D-079); the long run always grows.
        """
        load = self.season.load
        ceiling = min(_ceiling_km(load.long_run_km), MAX_LONG_RUN_KM)
        self._long_km = max(self._long_km, min(self._long_km + GROWTH_STEP_KM, ceiling))
        if not load.grow_easy_runs:
            return
        # An easy run stays shorter than the long run.
        easy_ceiling = min(
            _ceiling_km(load.easy_run_km), self._long_km - beginner.EASY_RUN_BELOW_LONG_RUN_KM, EASY_RUN_CAP_KM
        )
        self._runs = with_added_km(self._runs, GROWTH_STEP_KM, easy_ceiling)

    def _reduced(self, runs: tuple[int, ...]) -> tuple[int, ...]:
        """A deload's runs: a beginner's each a little shorter, otherwise the last one halved (D-022)."""
        return beginner.reduced(runs) if self.season.load.beginner else reduced_easy_runs(runs)

    # --- the faster run -----------------------------------------------------------

    def _easy_and_quality(self, kind: WeekKind, runs: tuple[int, ...], long_km: int) -> tuple[tuple[int, ...], Session]:
        if self.season.load.beginner:
            quality = self._beginner_quality(kind, run_km=max(runs), week_km=sum(runs) + long_km)
            return (runs if quality.type is SessionType.NONE else runs[1:]), quality
        return runs, self._trained_quality(kind, other_week_km=sum(runs) + long_km)

    def _trained_quality(self, kind: WeekKind, other_week_km: int) -> Session:
        if kind is WeekKind.DELOAD:
            return strides_session()
        session_type = self._next_type(BUILD_ROTATION)
        step = self._next_step(session_type)
        return progression_session(session_type, step, self.paces, self.season.load.easy_run_km, other_week_km)

    def _beginner_quality(self, kind: WeekKind, run_km: int, week_km: int) -> Session:
        """Strides, fartlek or hills inside the longest run; a total beginner just runs easy."""
        if beginner.is_total_beginner(self.season.load):
            return no_session()
        if kind is WeekKind.DELOAD:
            return strides_session()
        session_type = self._next_type(BEGINNER_ROTATION)
        if session_type is SessionType.STRIDES or run_km < beginner.MIN_EFFORT_RUN_KM:
            return strides_session()
        limit = beginner.hard_minutes_limit(week_km, self.paces.easy)
        step = beginner.effort_step(session_type, self._next_step(session_type), limit)
        return strides_session() if step is None else beginner.effort_session(session_type, step)

    def _next_type(self, rotation: tuple[SessionType, ...]) -> SessionType:
        session_type = rotation[self._loading_weeks % len(rotation)]
        self._loading_weeks += 1
        return session_type

    def _next_step(self, session_type: SessionType) -> int:
        times = self._sessions_so_far[session_type]
        self._sessions_so_far[session_type] += 1
        return min(times // TIMES_PER_QUALITY_STEP, LAST_QUALITY_STEP)

    def _quality_km(self, quality: Session | Race, week_number: int) -> int:
        load = self.season.load
        assert isinstance(quality, Session)  # without races there is no race in a quality cell
        if load.beginner and quality.type is not SessionType.NONE:
            return max(self._week_runs[week_number])  # done inside that run (§11)
        return round_km(session_km(quality, self.paces, load.easy_run_km))

    # --- the rest of an expander --------------------------------------------------

    def warnings(self, weeks: Sequence[Week]) -> tuple[PlanWarning, ...]:
        return ()  # without races, nothing but the checks of `ttg.checks` applies

    def with_overrides(self, weeks: tuple[Week, ...]) -> tuple[Week, ...]:
        return apply_overrides(self.season.overrides, weeks, self._quality_km, self._overridden_easy_runs)

    def _overridden_easy_runs(self, week: Week, pattern: EasyRuns) -> tuple[int, ...]:
        """As many easy runs as the week has, from its runs before any cut."""
        runs = self._built_runs[week.number]
        if pattern is EasyRuns.REDUCED:
            runs = self._reduced(runs)
        return runs[: len(week.easy)]


def _ceiling_km(start_km: int) -> int:
    """How long a run may grow from `start_km`."""
    return start_km + max(GROWTH_STEP_KM, round_km(MAX_GROWTH_SHARE * start_km))
