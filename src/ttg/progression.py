"""Paces that move from the runner's current fitness towards goal times (D-083). Pure (D-013).

MP, T and I rise in a few equal VDOT steps and reach the goal as the goal race's specific block
begins; the easy pace stays that of the current fitness. A paces override stays fixed.
"""

from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta

from ttg.layout import Layout
from ttg.model import PaceStage, PhaseKind, PlanWarning, Race, RaceType, Season, WarningCode
from ttg.paces import MARATHON_KM, Pace, TrainingPaces, paces_for_vdot, vdot

MAX_PACE_STEPS = 3  # [default] e.g. 4:59 → 4:54 → 4:50 → 4:45
MIN_STAGE_WEEKS = 4  # [default] a pace is trained for a few weeks before the next step
# [default] A VDOT point every 6 weeks is as fast as we expect fitness to rise (W-16).
MIN_WEEKS_PER_VDOT_POINT = 6


def pace_stages(season: Season, layout: Layout) -> tuple[tuple[PaceStage, ...], tuple[PlanWarning, ...]]:
    """The stages of a season with goal times (none: no stages), and W-16 for goals out of reach."""
    goals = [race for race in season.races if race.goal_time is not None]
    result = season.paces.race_result
    if not goals or result is None:
        return (), ()
    fitness = vdot(result.distance_km, result.time)
    easy = season.paces.resolve().easy
    changes = {1: fitness}  # first week of a stage → its VDOT
    warnings: list[PlanWarning] = []
    start = 1
    for race in goals:
        assert race.goal_time is not None
        reach = _goal_week(layout, race)
        goal = _goal_vdot(race, race.goal_time)
        if goal <= fitness:
            warnings.append(_not_faster(race))
        else:
            available = max(0, reach - start)
            if (goal - fitness) * MIN_WEEKS_PER_VDOT_POINT > available:
                warnings.append(_too_fast(race, goal - fitness, available))
            changes.update(_steps(start, reach, fitness, goal))
            fitness = goal
        start = layout.calendar.week_of(race.date) + 1
    stages = tuple(_stages(season, changes, layout.calendar.weeks, easy))
    return (stages if len(stages) > 1 or len(changes) > 1 else ()), tuple(warnings)


def _goal_week(layout: Layout, race: Race) -> int:
    """The week the goal paces start: the specific block's first, else the taper's."""
    for kind in (PhaseKind.SPECIFIC, PhaseKind.TAPER):
        for phase in layout.phases:
            if phase.kind is kind and phase.race == race:
                return phase.first_week
    return layout.calendar.week_of(race.date)


def _goal_vdot(race: Race, goal_time: timedelta) -> float:
    """A marathon's goal is over the full 42.195 km, also when the season file says 42."""
    is_marathon = race.type is RaceType.MARATHON and race.is_marathon_or_longer
    return vdot(MARATHON_KM if is_marathon else race.distance_km, goal_time)


def _steps(start: int, reach: int, fitness: float, goal: float) -> Iterator[tuple[int, float]]:
    """(first week, VDOT) of each step; the last one starts at `reach`."""
    available = max(0, reach - start)
    steps = max(1, min(MAX_PACE_STEPS, available // MIN_STAGE_WEEKS))
    for step in range(1, steps + 1):
        week = start + round(step * available / steps) if available else reach
        yield week, fitness + (goal - fitness) * step / steps


def _stages(season: Season, changes: dict[int, float], weeks: int, easy: Pace) -> Iterator[PaceStage]:
    firsts = sorted(week for week in changes if week <= weeks)
    for first, following in zip(firsts, [*firsts[1:], weeks + 1], strict=True):
        yield PaceStage(first, following - 1, _paces(season, changes[first], easy))


def _paces(season: Season, fitness: float, easy: Pace) -> TrainingPaces:
    """The paces of one stage: derived from its VDOT, but the current easy pace; overrides stay."""
    derived = replace(paces_for_vdot(fitness), easy=easy)
    given = season.paces
    overrides = {name: getattr(given, name) for name in ("mp", "threshold", "interval")}
    return replace(derived, **{name: pace for name, pace in overrides.items() if pace is not None})


def _not_faster(race: Race) -> PlanWarning:
    return PlanWarning(
        WarningCode.GOAL_PACE,
        None,
        f'the goal time for "{race.name}" is no faster than your current fitness: the paces stay',
    )


def _too_fast(race: Race, points: float, weeks: int) -> PlanWarning:
    return PlanWarning(
        WarningCode.GOAL_PACE,
        None,
        f'the goal time for "{race.name}" needs {points:.1f} VDOT points more than your race result in '
        f"{weeks} weeks (we expect at most one every {MIN_WEEKS_PER_VDOT_POINT} weeks)",
    )
