"""A trained runner's easy runs, week by week (TRAINING_MODEL.md §4).

The load's runs, grown towards a marathon (D-059) and while the long run is more than half the week
(D-068), if the runner asks for it (D-079); a lighter week halves the last one (D-022),
a taper or race week the grown one (D-074). The numbers and the arithmetic of single weeks are in
`ttg.sessions`; here is what carries over from week to week. A beginner's easy runs follow other
rules (`ttg.beginner`). Pure (D-013).
"""

from dataclasses import dataclass

from ttg import long_run
from ttg.model import EasyRuns, Load, Priority, Race, WeekKind
from ttg.sessions import (
    EASY_BALANCE_STEP_KM,
    EASY_GROWTH_MIN_RUNS_PER_WEEK,
    EASY_RUNS_THAT_GROW,
    grown_easy_run_kms,
    halfway_km,
    reduced_easy_runs,
    with_added_km,
)


@dataclass(frozen=True)
class _Growth:
    """How far one week's easy runs are grown."""

    marathon_steps: int = 0  # runs grown towards a marathon (D-059)
    added_km: int = 0  # km added because of the long run's share (D-068)


class EasyRunPlanner:
    """Plans each week's easy runs; weeks must be planned in order."""

    def __init__(self, load: Load) -> None:
        self._load = load
        self._grows = load.grow_easy_runs  # D-079
        self._marathon_steps = 0  # towards the next marathon
        self._added_km = 0  # kept for the rest of the plan
        self._reached_marathon_steps = 0  # the last loading week's, which a taper keeps (D-074)
        self._growth_by_week: dict[int, _Growth] = {}

    def plan_week(self, kind: WeekKind, number: int, target: Race) -> tuple[int, ...]:
        """The week's easy runs before its share of long run is known (`balance`)."""
        self._growth_by_week[number] = self._next_growth(kind, target)
        if kind is WeekKind.BRIDGE:  # halfway from the recovery's runs back to the full ones (D-070)
            recovery = self._load_runs(EasyRuns.REDUCED, _Growth())
            return tuple(map(halfway_km, recovery, self.runs_of(number, EasyRuns.REGULAR)))
        return self.runs_of(number, EasyRuns.REGULAR if kind.is_loading else EasyRuns.REDUCED)

    def balance(
        self, kind: WeekKind, number: int, runs: tuple[int, ...], long_km: int, quality_km: int
    ) -> tuple[int, ...]:
        """The planned runs, longer if the long run is more than half the week (D-068)."""
        if kind.is_loading and number > 1:  # week 1 is the runner's starting load
            return self._with_next_km(number, runs, long_km, quality_km)
        if kind is WeekKind.DELOAD:
            return self._deload_within_share(number, runs, long_km, quality_km)
        return runs

    def runs_of(self, number: int, pattern: EasyRuns) -> tuple[int, ...]:
        """The easy runs of an already planned week, regular or reduced; also for overrides."""
        growth = self._growth_by_week[number]
        regular = with_added_km(self._load_runs(EasyRuns.REGULAR, growth), growth.added_km, self._load.easy_run_cap_km)
        return regular if pattern is EasyRuns.REGULAR else reduced_easy_runs(regular)

    def finish_race(self) -> None:
        """The growth towards a marathon starts afresh after a race."""
        self._marathon_steps = 0

    def _load_runs(self, pattern: EasyRuns, growth: _Growth) -> tuple[int, ...]:
        load = self._load
        return grown_easy_run_kms(load, growth.marathon_steps, pattern)

    def _next_growth(self, kind: WeekKind, target: Race) -> _Growth:
        """This week's growth; a recovery week has none, a taper or race week the one reached (D-074)."""
        steps = self._next_marathon_steps(kind, target)
        if kind is WeekKind.RECOVERY:
            self._reached_marathon_steps = 0
            return _Growth()
        if kind.is_loading:
            self._reached_marathon_steps = steps
        elif kind in (WeekKind.TAPER, WeekKind.RACE):
            steps = self._reached_marathon_steps
        return _Growth(steps, self._added_km)

    def _next_marathon_steps(self, kind: WeekKind, target: Race) -> int:
        """How many easy runs are grown this week; a deload earns the next step (D-059).

        Only build, specific and deload weeks take a step.
        """
        grows = (
            self._grows
            and target.priority is Priority.A
            and target.is_marathon_or_longer
            and self._load.runs_per_week >= EASY_GROWTH_MIN_RUNS_PER_WEEK
        )
        if not grows or not (kind.is_loading or kind is WeekKind.DELOAD):
            return 0
        steps = self._marathon_steps
        if kind is WeekKind.DELOAD:
            self._marathon_steps = min(steps + 1, EASY_RUNS_THAT_GROW)
        return steps

    def _with_next_km(self, number: int, runs: tuple[int, ...], long_km: int, quality_km: int) -> tuple[int, ...]:
        """One more easy step if the long run dominates; kept from then on."""
        if not self._grows or not long_run.dominates(long_km, sum(runs) + quality_km + long_km):
            return runs
        longer = with_added_km(runs, EASY_BALANCE_STEP_KM, self._load.easy_run_cap_km)
        if longer != runs:
            self._added_km += EASY_BALANCE_STEP_KM
            growth = self._growth_by_week[number]
            self._growth_by_week[number] = _Growth(growth.marathon_steps, self._added_km)
        return longer

    def _deload_within_share(
        self, number: int, runs: tuple[int, ...], long_km: int, quality_km: int
    ) -> tuple[int, ...]:
        """A deload cuts its easy runs only as far as the long run's share allows."""
        full = self.runs_of(number, EasyRuns.REGULAR)
        longer = list(runs)
        while long_run.dominates(long_km, sum(longer) + quality_km + long_km):
            shorter = [index for index, km in enumerate(longer) if km < full[index]]
            if not shorter:
                break
            longer[shorter[-1]] += EASY_BALANCE_STEP_KM
        return tuple(longer)
