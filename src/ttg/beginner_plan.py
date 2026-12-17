"""A beginner's weeks towards a race or a goal (TRAINING_MODEL.md §11, D-054).

The phases, the week kinds and the 3:1 cycle are a trained runner's (`ttg.race_plan`); how the runs grow
and which quality run a week gets are the beginner's rules (`ttg.beginner`). Pure (D-013).
"""

from ttg import beginner, long_run
from ttg.layout import Layout
from ttg.model import (
    EasyRuns,
    LongRun,
    Phase,
    PhaseKind,
    Race,
    Season,
    Session,
    SessionType,
    Week,
    WeekKind,
    round_km,
)
from ttg.paces import TrainingPaces
from ttg.race_plan import RaceExpander, quality_beside
from ttg.sessions import no_session, strides_session


class BeginnerExpander(RaceExpander):
    """The beginner's weeks (TRAINING_MODEL.md §11, D-054); the phases and their kinds are the standard ones.

    Every run but the long run has a slot of its own length (`_slots`, longest first). A loading week
    grows by one step, to the long run or the shortest slot, or holds (`beginner`'s growth rule). The
    quality run is done inside the longest slot's run, so it counts that run's km.
    """

    def __init__(self, season: Season, layout: Layout, paces: TrainingPaces) -> None:
        super().__init__(season, layout, paces)
        load = season.load
        self._slots = (load.easy_run_km,) * (load.runs_per_week - 1)
        self._long_run_weeks_held = 0  # loading weeks at the current long run's distance
        self._total_beginner_steps = 0
        self._efforts = 0  # fartlek and hill sessions so far, for their rotation
        self._effort_steps: dict[SessionType, int] = {}  # each type's last step given
        self._alternating_weeks = 0  # 2 runs a week: build weeks so far that could have had efforts
        # Each week's slots: as built (for overrides) and as run (regular or reduced).
        self._built_slots: dict[int, tuple[int, ...]] = {}
        self._run_slots: dict[int, tuple[int, ...]] = {}

    def _loading_long_run(self, kind: WeekKind, number: int, target: Race, tune_up_week: bool) -> LongRun:
        progress = self._progress
        last_km = progress.long_run_km
        km = self._first_long_run_km(target) if last_km is None else self._step(kind, target, last_km)
        self._long_run_weeks_held = self._long_run_weeks_held + 1 if km == last_km else 1
        progress.record_loading_long_run(km)
        return LongRun(km)  # no marathon-pace km: a beginner has no MP work

    def _bridge_long_run(self, kind: WeekKind, number: int, target: Race) -> LongRun:
        return self._loading_long_run(kind, number, target, tune_up_week=False)  # a beginner's bridge steps (§11)

    def _total_beginner_step(self, kind: WeekKind, target: Race, last_km: int) -> int:
        """A step every loading week, to the long run and an easy run in turn (D-069)."""
        cap = self._beginner_long_run_cap(kind, target)
        longer_slots = self._grown_slots(min(beginner.TOTAL_BEGINNER_EASY_CAP_KM, last_km))
        easy_turn = self._total_beginner_steps % 2 == 1
        takes_easy_run = longer_slots is not None and (easy_turn or last_km >= cap)
        if not takes_easy_run and last_km >= cap:
            return last_km  # nothing may grow
        self._total_beginner_steps += 1
        if longer_slots is not None and takes_easy_run:
            self._slots = longer_slots
            return last_km
        return last_km + beginner.STEP_KM

    def _grown_slots(self, cap_km: int) -> tuple[int, ...] | None:
        """The slots with the shortest one longer; None when it may not grow (at its cap, or not asked for, D-079)."""
        return beginner.grown(self._slots, cap_km) if self.season.load.grow_easy_runs else None

    def _beginner_long_run_cap(self, kind: WeekKind, target: Race) -> int:
        """This week's long-run cap: a share of the race's cap until the race-specific block."""
        if kind is WeekKind.SPECIFIC:
            return beginner.specific_long_run_cap(target, self.paces.easy, self._slots)
        return round_km(long_run.BUILD_CAP_SHARE * beginner.long_run_cap(target, self.paces.easy))

    def _long_run_dominates(self, long_km: int) -> bool:
        """With 3 or more runs, the long run is more than half the week: an easy run is due (D-068)."""
        return len(self._slots) > 1 and long_run.dominates(long_km, sum(self._slots) + long_km)

    def _step(self, kind: WeekKind, target: Race, last_km: int) -> int:
        """One step of growth; returns the long run, which may stay as it was."""
        if beginner.steps_every_week(self.season.load, target):
            return self._total_beginner_step(kind, target, last_km)
        specific = kind is WeekKind.SPECIFIC
        standard_cap = beginner.long_run_cap(target, self.paces.easy)
        cap = self._beginner_long_run_cap(kind, target)
        step_km = beginner.long_run_step_km(last_km, specific)
        longer_km = min(last_km + step_km, cap) if last_km < cap else None
        longer_slots = self._grown_slots(beginner.easy_run_cap(target, last_km))
        long_run_may_grow = specific or beginner.long_run_may_grow(last_km, self._long_run_weeks_held)
        # Only one easy run has to catch up, so with more runs the long run is not held back (T-29).
        easy_runs_first = not specific and beginner.easy_runs_catch_up(last_km, max(self._slots))
        easy_run_due = easy_runs_first or (not specific and self._long_run_dominates(last_km))
        if longer_slots is not None and (easy_run_due or not long_run_may_grow or longer_km is None):
            self._slots = longer_slots
            return last_km
        if longer_km is None or not long_run_may_grow:
            return last_km
        if specific and longer_km > standard_cap and self.season.load.grow_easy_runs:
            self._slots = beginner.peak_easy_runs(self._slots)  # the easy runs grow with the peak (D-063)
        return longer_km

    def _easy_and_quality(
        self, kind: WeekKind, number: int, phase: Phase, target: Race, c_race: Race | None, long_km: int
    ) -> tuple[tuple[int, ...], Session | Race]:
        slots = beginner.reduced(self._slots) if kind in beginner.REDUCED_KINDS else self._slots
        self._built_slots[number], self._run_slots[number] = self._slots, slots
        if c_race is not None:
            quality: Session | Race = quality_beside(c_race, kind)
        else:
            quality = self._beginner_quality(kind, number, phase, week_km=sum(slots) + long_km, run_km=max(slots))
        if kind is WeekKind.RACE:
            kept = max(beginner.MIN_RACE_WEEK_EASY_RUNS, len(slots) - beginner.RACE_WEEK_RUNS_LEFT_OUT)
            return slots[:kept], quality
        # The quality run is done in the longest slot's run, where its efforts and walk breaks fit
        # best (T-29); without one, that run is easy.
        return (slots[1:] if _takes_a_slot(quality) else slots), quality

    def _beginner_quality(self, kind: WeekKind, number: int, phase: Phase, week_km: int, run_km: int) -> Session:
        """The week's quality run, done inside the run of `run_km` (the longest slot's, T-29)."""
        quality = beginner.quality_of(kind, number, run_km, beginner.is_total_beginner(self.season.load))
        if phase.kind is PhaseKind.BUILD and self.season.load.runs_per_week == beginner.ALTERNATING_RUNS_PER_WEEK:
            quality = self._alternated(kind, quality)
        match quality:
            case beginner.Quality.NONE:
                return no_session()
            case beginner.Quality.EFFORT:
                session = self._next_effort(beginner.hard_minutes_limit(week_km, self.paces.easy))
                if session is not None:
                    return session
        return strides_session()

    def _alternated(self, kind: WeekKind, quality: beginner.Quality) -> beginner.Quality:
        """With 2 runs, a build deload is all easy, and efforts take every other week they could (D-064)."""
        if kind is WeekKind.DELOAD:
            return beginner.Quality.NONE
        if quality is not beginner.Quality.EFFORT:
            return quality
        self._alternating_weeks += 1
        return quality if self._alternating_weeks % 2 else beginner.Quality.NONE

    def _next_effort(self, limit_minutes: float) -> Session | None:
        """Fartlek and hills in turn; None (strides instead) when even the first step is too much."""
        rotation = beginner.EFFORT_ROTATION
        session_type = rotation[self._efforts % len(rotation)]
        self._efforts += 1
        # One step further than last time, unless the week's limit holds it (it never skips a step).
        step = beginner.effort_step(session_type, self._effort_steps.get(session_type, -1) + 1, limit_minutes)
        if step is None:
            return None
        self._effort_steps[session_type] = step
        return beginner.effort_session(session_type, step)

    def _overridden_easy_runs(self, week: Week, pattern: EasyRuns) -> tuple[int, ...]:
        """As many easy runs as the week has, from the week's slots as built; reduced as in a reduced week."""
        slots = self._built_slots[week.number]
        runs = slots if pattern is EasyRuns.REGULAR else beginner.reduced(slots)
        return runs[: len(week.easy)]

    def _easy_run_km(self) -> int:
        return self._slots[0]

    def _quality_km(self, quality: Session | Race, week_number: int) -> int:
        """A beginner's quality run is done inside a run: the longest slot's (§11, T-29)."""
        if isinstance(quality, Session) and quality.type is not SessionType.NONE:
            return max(self._run_slots[week_number])
        return super()._quality_km(quality, week_number)


def _takes_a_slot(quality: Session | Race) -> bool:
    return isinstance(quality, Race) or quality.type is not SessionType.NONE
