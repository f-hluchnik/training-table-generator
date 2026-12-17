"""A season → its plan: the weeks, the overrides and every warning (D-012, D-037).

Each kind of plan has its expander: a trained runner's races (`ttg.race_plan`), a beginner's
(`ttg.beginner_plan`), and a plan without a race (`ttg.maintenance`). Pure (D-013).
"""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from datetime import date
from typing import Protocol

from ttg import beginner
from ttg.beginner_plan import BeginnerExpander
from ttg.checks import check, check_beginner
from ttg.layout import lay_out
from ttg.maintenance import MaintenanceExpander
from ttg.model import PaceStage, Plan, PlanWarning, Season, Week
from ttg.paces import TrainingPaces
from ttg.progression import pace_stages
from ttg.race_plan import RaceExpander


class Expander(Protocol):
    """Builds the weeks of one kind of plan; the weeks must be built before the overrides and warnings."""

    paces: TrainingPaces

    def weeks(self) -> Iterator[Week]: ...

    def with_overrides(self, weeks: tuple[Week, ...]) -> tuple[Week, ...]:
        """Apply `[overrides]`: each changes only its own week (D-012, D-030)."""
        ...

    def warnings(self, weeks: Sequence[Week]) -> tuple[PlanWarning, ...]:
        """The warnings that only the expander can see; `ttg.checks` adds the rest."""
        ...


def expand(season: Season, today: date) -> Plan:
    """The season's plan, overrides applied, with every warning. Raises SeasonError for invalid overrides.

    A beginner's plan has only the encouraging W-12; its sheet is meant to motivate (owner, S11, D-054).
    """
    paces = season.paces.resolve()
    if season.load.maintenance:
        return _plan(season, MaintenanceExpander(season, today, paces))
    if season.load.beginner:
        season = beginner.with_a_goal(season, today)  # "just start running": 5 km in 9 weeks
    layout = lay_out(season, today)
    if season.load.beginner:
        return _plan(season, BeginnerExpander(season, layout, paces), layout.warnings)
    stages, goal_warnings = pace_stages(season, layout)
    expander = RaceExpander(season, layout, paces, stages)
    return _plan(season, expander, (*layout.warnings, *goal_warnings), stages)


def _plan(
    season: Season,
    expander: Expander,
    layout_warnings: tuple[PlanWarning, ...] = (),
    stages: tuple[PaceStage, ...] = (),
) -> Plan:
    weeks = tuple(expander.weeks())
    paces = stages[0].paces if stages else expander.paces
    plan = Plan(season=season, paces=paces, weeks=expander.with_overrides(weeks), warnings=(), pace_stages=stages)
    if season.load.beginner:
        return replace(plan, warnings=_by_week(check_beginner(plan)))
    warnings = (*layout_warnings, *expander.warnings(weeks), *check(plan))
    return replace(plan, warnings=_by_week(warnings))


def _by_week(warnings: Iterable[PlanWarning]) -> tuple[PlanWarning, ...]:
    """Ordered by week; warnings about the whole plan first."""
    return tuple(sorted(warnings, key=lambda warning: (warning.week or 0, warning.code)))
