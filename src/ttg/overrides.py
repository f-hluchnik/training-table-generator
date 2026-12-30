"""`[overrides]`: manual changes to single weeks (D-012, D-030).

Applied after the weeks are expanded, so they never change the progressions. Pure (D-013).
"""

from collections.abc import Callable
from dataclasses import replace

from ttg.messages import message
from ttg.model import EasyRuns, LongRun, Race, SeasonError, Session, Week, WeekOverride


def apply_overrides(
    overrides: tuple[WeekOverride, ...],
    weeks: tuple[Week, ...],
    quality_km: Callable[[Session | Race, int], int],
    easy_runs: Callable[[Week, EasyRuns], tuple[int, ...]],
) -> tuple[Week, ...]:
    """The weeks with each override applied to its own week.

    `quality_km(quality, week number)` and `easy_runs(week, pattern)` are the rules of the plan's
    expander. Raises SeasonError for a week the plan does not have, and for an overridden race.
    """
    by_week = {override.week: override for override in overrides}
    past_end = [number for number in by_week if number > len(weeks)]
    if past_end:
        problem = message("error.past_end", weeks=message("weeks", count=len(weeks)))
        raise SeasonError(message("at", path=f"overrides.{past_end[0]}", problem=problem))

    def overridden(week: Week, override: WeekOverride) -> Week:
        _check_no_race_overridden(week, override)
        quality = week.quality if override.quality is None else override.quality
        long = week.long_run if override.long_run_km is None else _long_run_override(week, override.long_run_km)
        return replace(
            week,
            easy=week.easy if override.easy is None else easy_runs(week, override.easy),
            quality=quality,
            quality_km=quality_km(quality, week.number),
            long_run=long,
            note=week.note if override.note is None else override.note,
        )

    return tuple(overridden(week, by_week[week.number]) if week.number in by_week else week for week in weeks)


def _check_no_race_overridden(week: Week, override: WeekOverride) -> None:
    """A race is not a session: an override must not replace the race in its cell (D-038)."""
    cells = (
        ("quality", "cell.quality", override.quality, week.quality),
        ("long_run_km", "cell.long", override.long_run_km, week.long_run),
    )
    for field_name, cell, value, computed in cells:
        if value is not None and isinstance(computed, Race):
            problem = message("error.race_override", cell=message(cell), week=week.number, name=computed.name)
            raise SeasonError(message("at", path=f"overrides.{week.number}.{field_name}", problem=problem))


def _long_run_override(week: Week, km: int) -> LongRun | None:
    """0 means no long run; the computed MP km stay, up to the new length."""
    if km == 0:
        return None
    mp_km = week.long_run.mp_km if isinstance(week.long_run, LongRun) else 0
    return LongRun(km, min(mp_km, km))
