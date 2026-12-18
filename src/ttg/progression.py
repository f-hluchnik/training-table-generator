"""Paces that move from the runner's current fitness towards goal times (D-083, D-090). Pure (D-013).

The race result, or a pace given in `[paces]`, is the current fitness; a goal time is the fitness to reach.
MP, T and I rise in a few equal steps and reach the goal as the goal race's specific block begins; the
easy pace stays that of the current fitness. A derived pace moves in VDOT, a given pace in seconds per km,
from the given value to the goal's pace. With `progress = false` nothing moves and W-17 says so.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import timedelta

from ttg.layout import Layout
from ttg.model import PaceStage, PhaseKind, PlanWarning, Race, RaceType, Season, WarningCode
from ttg.paces import MARATHON_KM, Pace, TrainingPaces, paces_for_vdot, vdot

MAX_PACE_STEPS = 3  # [default] e.g. 4:59 → 4:54 → 4:50 → 4:45
MIN_STAGE_WEEKS = 4  # [default] a pace is trained for a few weeks before the next step
# [default] A VDOT point every 6 weeks is as fast as we expect fitness to rise (W-16).
MIN_WEEKS_PER_VDOT_POINT = 6
MOVING_PACES = ("mp", "threshold", "interval")


@dataclass(frozen=True)
class _Fitness:
    """A level of fitness: the VDOT the derived paces come from, and the given paces' values then."""

    vdot: float
    given: Mapping[str, Pace]

    def pace(self, name: str) -> Pace:
        return self.given.get(name) or getattr(paces_for_vdot(self.vdot), name)


def pace_stages(season: Season, layout: Layout) -> tuple[tuple[PaceStage, ...], tuple[PlanWarning, ...]]:
    """The stages of a season with goal times (none: no stages), and W-16 or W-17 for goals not followed."""
    goals = [race for race in season.races if race.goal_time is not None]
    result = season.paces.race_result
    if not goals or result is None:
        return (), ()
    start = _Fitness(
        vdot(result.distance_km, result.time),
        {name: pace for name in MOVING_PACES if (pace := getattr(season.paces, name)) is not None},
    )
    if not season.paces.progress:
        return (), tuple(_not_used(race) for race in goals if _differs(start, _goal(race)))
    changes = {1: start}  # first week of a stage → its fitness
    warnings: list[PlanWarning] = []
    first = 1
    current = start
    for race in goals:
        reach = _goal_week(layout, race)
        goal = _goal(race)
        held = _held(current, goal)
        if held:
            warnings.append(_not_faster(race, held))
        if len(held) < len(MOVING_PACES):
            target = _reached(current, goal, held)
            available = max(0, reach - first)
            points = _points_needed(current, goal)
            if points * MIN_WEEKS_PER_VDOT_POINT > available:
                warnings.append(_too_fast(race, points, available))
            changes.update(_steps(first, reach, current, target))
            current = target
        first = layout.calendar.week_of(race.date) + 1
    stages = tuple(_stages(season, changes, layout.calendar.weeks))
    return (stages if len(stages) > 1 or len(changes) > 1 else ()), tuple(warnings)


def _goal_week(layout: Layout, race: Race) -> int:
    """The week the goal paces start: the specific block's first, else the taper's."""
    for kind in (PhaseKind.SPECIFIC, PhaseKind.TAPER):
        for phase in layout.phases:
            if phase.kind is kind and phase.race == race:
                return phase.first_week
    return layout.calendar.week_of(race.date)


def _goal(race: Race) -> _Fitness:
    """The fitness a goal time stands for; a marathon's is over the full 42.195 km, also when the file says 42."""
    assert race.goal_time is not None
    is_marathon = race.type is RaceType.MARATHON and race.is_marathon_or_longer
    return _Fitness(_goal_vdot(race, race.goal_time, is_marathon), {})


def _goal_vdot(race: Race, goal_time: timedelta, is_marathon: bool) -> float:
    return vdot(MARATHON_KM if is_marathon else race.distance_km, goal_time)


def _held(current: _Fitness, goal: _Fitness) -> tuple[str, ...]:
    """The paces the goal would not make faster: they stay as they are."""
    return tuple(name for name in MOVING_PACES if goal.pace(name).seconds_per_km >= current.pace(name).seconds_per_km)


def _differs(current: _Fitness, goal: _Fitness) -> bool:
    return any(goal.pace(name).seconds_per_km != current.pace(name).seconds_per_km for name in MOVING_PACES)


def _reached(current: _Fitness, goal: _Fitness, held: tuple[str, ...]) -> _Fitness:
    """The fitness after the goal: every given pace that is not held at the goal's pace, the VDOT at the goal's."""
    given = {name: current.given[name] if name in held else goal.pace(name) for name in current.given}
    return _Fitness(max(current.vdot, goal.vdot), given)


def _points_needed(current: _Fitness, goal: _Fitness) -> float:
    """VDOT points to the goal; a given pace's gap is counted in the seconds a point is worth at this fitness."""
    points = goal.vdot - current.vdot
    one_more = paces_for_vdot(current.vdot + 1)
    for name, pace in current.given.items():
        per_point = getattr(paces_for_vdot(current.vdot), name).seconds_per_km - getattr(one_more, name).seconds_per_km
        points = max(points, (pace.seconds_per_km - goal.pace(name).seconds_per_km) / per_point)
    return points


def _steps(first: int, reach: int, current: _Fitness, target: _Fitness) -> Iterator[tuple[int, _Fitness]]:
    """(first week, fitness) of each step; the last one starts at `reach`."""
    available = max(0, reach - first)
    steps = max(1, min(MAX_PACE_STEPS, available // MIN_STAGE_WEEKS))
    for step in range(1, steps + 1):
        week = first + round(step * available / steps) if available else reach
        yield week, _blend(current, target, step / steps)


def _blend(current: _Fitness, target: _Fitness, share: float) -> _Fitness:
    given = {
        name: Pace(pace.seconds_per_km + (target.given[name].seconds_per_km - pace.seconds_per_km) * share)
        for name, pace in current.given.items()
    }
    return _Fitness(current.vdot + (target.vdot - current.vdot) * share, given)


def _stages(season: Season, changes: dict[int, _Fitness], weeks: int) -> Iterator[PaceStage]:
    easy = season.paces.resolve().easy
    firsts = sorted(week for week in changes if week <= weeks)
    for first, following in zip(firsts, [*firsts[1:], weeks + 1], strict=True):
        yield PaceStage(first, following - 1, _paces(changes[first], easy))


def _paces(fitness: _Fitness, easy: Pace) -> TrainingPaces:
    """The paces of one stage: derived from its VDOT, the given ones at their value then; the current easy pace."""
    return replace(paces_for_vdot(fitness.vdot), easy=easy, **fitness.given)


def _not_faster(race: Race, held: tuple[str, ...]) -> PlanWarning:
    if len(held) == len(MOVING_PACES):
        what = "your current fitness: the paces stay"
    else:
        what = f"your current {', '.join(held)} pace: it stays"
    return PlanWarning(WarningCode.GOAL_PACE, None, f'the goal time for "{race.name}" is no faster than {what}')


def _too_fast(race: Race, points: float, weeks: int) -> PlanWarning:
    return PlanWarning(
        WarningCode.GOAL_PACE,
        None,
        f'the goal time for "{race.name}" needs {points:.1f} VDOT points more than your current fitness in '
        f"{weeks} weeks (we expect at most one every {MIN_WEEKS_PER_VDOT_POINT} weeks)",
    )


def _not_used(race: Race) -> PlanWarning:
    return PlanWarning(
        WarningCode.GOAL_PACE_UNUSED,
        None,
        f'the goal time for "{race.name}" differs from your current paces, but progress is off: '
        "the paces stay as they are",
    )
