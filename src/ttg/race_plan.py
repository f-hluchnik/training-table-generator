"""A trained runner's weeks towards races (TRAINING_MODEL.md §4, D-012).

The phases from `ttg.layout` are walked week by week. Progressions (the quality rotation, the long run,
the 3:1 cycle) carry over from week to week; an override changes only its own week, never the
progressions after it (D-030). A beginner's weeks (`ttg.beginner_plan`) change some of these rules.
Pure (D-013).
"""

from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from ttg import long_run
from ttg.easy_runs import EasyRunPlanner
from ttg.layout import Layout
from ttg.messages import message
from ttg.model import (
    LOADING_WEEKS_PER_DELOAD,
    NO_INTERVAL_WEEKS_AFTER_ULTRA,
    EasyRuns,
    LongRun,
    PaceStage,
    Phase,
    PhaseKind,
    PlanWarning,
    Race,
    RaceType,
    Season,
    Session,
    SessionType,
    WarningCode,
    Week,
    WeekKind,
    counted_long_run_km,
    paces_at,
    round_km,
)
from ttg.overrides import apply_overrides
from ttg.paces import TrainingPaces
from ttg.sessions import (
    BUILD_ROTATION,
    bridge_session,
    halfway_km,
    marathon_long_run_mp_km,
    no_session,
    progression_session,
    session_km,
    strides_session,
    taper_session,
)

# Quality runs of the race-specific block, in rotation (TRAINING_MODEL.md §4).
SPECIFIC_ROTATION: Mapping[RaceType, tuple[SessionType, ...]] = MappingProxyType(
    {
        RaceType.TEN_K: (SessionType.INTERVALS, SessionType.THRESHOLD),
        RaceType.HALF: (SessionType.THRESHOLD,),
        RaceType.MARATHON: (SessionType.MARATHON_PACE,),
        RaceType.ULTRA: BUILD_ROTATION,  # D-023
    }
)

# [default, D-041] A hilly race's race-specific block: every other quality run is hill repeats, the
# others are the race's own intensity, threshold instead of marathon pace (hills, not a steady pace,
# decide the effort on its course). Sources in TRAINING_MODEL.md §4.
HILLY_SPECIFIC_ROTATION: Mapping[RaceType, tuple[SessionType, ...]] = MappingProxyType(
    {
        RaceType.TEN_K: (SessionType.HILLS, SessionType.INTERVALS, SessionType.HILLS, SessionType.THRESHOLD),
        RaceType.HALF: (SessionType.HILLS, SessionType.THRESHOLD),
        RaceType.MARATHON: (SessionType.HILLS, SessionType.THRESHOLD),
        RaceType.ULTRA: (SessionType.HILLS, SessionType.INTERVALS, SessionType.HILLS, SessionType.THRESHOLD),
    }
)

# [default, owner S5] A C race up to 10 km replaces the quality run (D-017). From the half
# marathon up it is the week's long, hard effort: it replaces the long run, and the week has
# no other quality run.
SHORT_C_RACE = RaceType.TEN_K
# [default, D-082] In the last weeks of a hilly big ultra's specific block, hill repeats replace
# intervals: no road sharpening just before a mountain race.
NO_INTERVAL_WEEKS_BEFORE_HILLY_ULTRA = 4


@dataclass
class _Progress:
    """What carries over from one week to the next."""

    rotation_positions: Counter[tuple[SessionType, ...]] = field(default_factory=Counter)
    occurrences: Counter[SessionType] = field(default_factory=Counter)
    second_occurrences: Counter[SessionType] = field(default_factory=Counter)  # of the second quality run (D-094)
    loading_streak: int = 0
    long_run_km: int | None = None  # the last loading week's long run since the last race
    peak_km: int | None = None  # the longest loading long run since the last race
    previous_peak_km: int | None = None  # the peak before the last race
    mp_long_runs: int = 0  # marathon-specific long runs with MP km so far
    weeks_at_build_cap: int = 0  # build weeks since the last race that reached the build cap (D-087)
    previous_kind: WeekKind | None = None  # a bridge week follows a recovery block (D-050)

    def record_loading_long_run(self, km: int) -> None:
        self.long_run_km = km
        self.peak_km = max(km, self.peak_km or 0)


class RaceExpander:
    """The weeks of a trained runner's plan, built in order; `ttg.beginner_plan` overrides its hooks."""

    def __init__(
        self, season: Season, layout: Layout, paces: TrainingPaces, stages: tuple[PaceStage, ...] = ()
    ) -> None:
        self.season = season
        self.layout = layout
        self.paces = paces
        self._stages = stages
        self._progress = _Progress()
        self._race_weeks = _race_weeks(layout.phases)
        self._c_races = _c_races_by_week(season, layout)
        self._easy = EasyRunPlanner(season.load)
        self._second_qualities: dict[int, Session] = {}  # built with the week's easy runs, taken by the week

    # --- weeks from the phase rules -------------------------------------------

    def weeks(self) -> Iterator[Week]:
        for phase in self.layout.phases:
            for number in range(phase.first_week, phase.last_week + 1):
                yield self._week(number, phase)

    def _week(self, number: int, phase: Phase) -> Week:
        kind = self._kind(number, phase)
        target = self._target(number)
        c_race = self._c_race(number)
        # Order matters: both calls advance the progressions, and the I cap needs the long run's km.
        long = self._long_run(kind, number, phase, target, c_race)
        long_km = counted_long_run_km(long)
        easy, quality = self._easy_and_quality(kind, number, phase, target, c_race, long_km)
        self._progress.loading_streak = self._progress.loading_streak + 1 if kind.is_loading else 0
        self._progress.previous_kind = kind
        calendar = self.layout.calendar
        second = self._second_qualities.pop(number, None)
        return Week(
            number=number,
            days=calendar.days(number),
            month=calendar.month(number),
            kind=kind,
            phase=phase,
            target=target,
            easy=easy,
            quality=quality,
            quality_km=self._quality_km(quality, number),
            second_quality=second,
            second_quality_km=0 if second is None else self._quality_km(second, number),
            long_run=long,
        )

    def _easy_and_quality(
        self, kind: WeekKind, number: int, phase: Phase, target: Race, c_race: Race | None, long_km: int
    ) -> tuple[tuple[int, ...], Session | Race]:
        """The week's easy runs and quality run; advances the rotation and the easy runs' growth."""
        easy = self._easy.plan_week(kind, number, target)
        quality = self._quality(kind, number, phase, target, c_race, other_week_km=sum(easy) + long_km)
        quality_km = self._quality_km(quality, number)
        if self.season.load.second_quality:
            second = self._second_quality(kind, number, phase, target, quality, sum(easy) + long_km + quality_km)
            self._second_qualities[number] = second
            quality_km += self._quality_km(second, number)
        if c_race is None or not _replaces_long_run(c_race):  # a race is not a long run (D-039)
            easy = self._easy.balance(kind, number, easy, long_km, quality_km)
        return easy, quality

    def _second_quality(
        self, kind: WeekKind, number: int, phase: Phase, target: Race, first: Session | Race, other_week_km: int
    ) -> Session:
        """An advanced runner's second quality run (D-094): a loading week's T, or I beside a T week's;
        strides in a lighter week; none in a recovery."""
        match kind:
            case WeekKind.BUILD | WeekKind.SPECIFIC | WeekKind.BRIDGE if not isinstance(first, Race):
                session = self._next_second_quality(number, phase, first, other_week_km)
                return bridge_session(session) if kind is WeekKind.BRIDGE else session
            case WeekKind.RECOVERY:
                return no_session()
        return strides_session()

    def _next_second_quality(self, number: int, phase: Phase, first: Session, other_week_km: int) -> Session:
        """T, or I when the week's first run is T, each type progressing on its own count."""
        session_type = SessionType.THRESHOLD
        if first.type is SessionType.THRESHOLD:
            session_type = self._instead_of_intervals(number, phase)
        progress = self._progress
        occurrence = progress.second_occurrences[session_type]
        progress.second_occurrences[session_type] += 1
        paces = self._paces_at(number)
        return progression_session(session_type, occurrence, paces, self.season.load.easy_run_km, other_week_km)

    def _kind(self, number: int, phase: Phase) -> WeekKind:
        match phase.kind:
            case PhaseKind.BUILD | PhaseKind.SPECIFIC if self._progress.previous_kind is WeekKind.RECOVERY:
                return WeekKind.BRIDGE
            case PhaseKind.BUILD | PhaseKind.SPECIFIC if self._progress.loading_streak == LOADING_WEEKS_PER_DELOAD:
                return WeekKind.DELOAD
            case PhaseKind.BUILD:
                return WeekKind.BUILD
            case PhaseKind.SPECIFIC:
                return WeekKind.SPECIFIC
            case PhaseKind.TAPER:
                return WeekKind.RACE if number == phase.last_week else WeekKind.TAPER
            case PhaseKind.RECOVERY:
                return WeekKind.RECOVERY
        raise ValueError(f"unknown phase kind {phase.kind}")

    def _long_run(
        self, kind: WeekKind, number: int, phase: Phase, target: Race, c_race: Race | None
    ) -> LongRun | Race | None:
        """The week's long run; advances the long-run progression unless a C race takes its place."""
        if kind is WeekKind.RACE:
            assert phase.race is not None  # a taper belongs to its race
            self._finish_race()
            return phase.race
        if c_race is not None and _replaces_long_run(c_race):
            return c_race
        easy_run_km = self._easy_run_km()
        match kind:
            case WeekKind.BUILD | WeekKind.SPECIFIC:
                return self._loading_long_run(kind, number, target, tune_up_week=c_race is not None)
            case WeekKind.BRIDGE:
                return self._bridge_long_run(kind, number, target)
            case WeekKind.DELOAD:
                # Long C races can have taken the place of every loading long run since the last race.
                last_km = self._progress.long_run_km or self._first_long_run_km(target)
                return LongRun(long_run.deload(last_km, easy_run_km))
            case WeekKind.TAPER:
                weeks_to_race_week = phase.last_week - number
                return LongRun(long_run.taper(self._taper_peak(), weeks_to_race_week, easy_run_km))
            case WeekKind.RECOVERY:
                first_week = number == phase.first_week  # easy runs only (TRAINING_MODEL.md §4)
                return None if first_week else LongRun(easy_run_km)
        raise ValueError(f"unknown week kind {kind}")

    def _quality(
        self, kind: WeekKind, number: int, phase: Phase, target: Race, c_race: Race | None, other_week_km: int
    ) -> Session | Race:
        """The week's quality run; advances the rotation unless a C race takes its place."""
        if c_race is not None:
            return quality_beside(c_race, kind)
        match kind:
            case WeekKind.BUILD | WeekKind.SPECIFIC:
                return self._next_quality(number, phase, target, other_week_km)
            case WeekKind.BRIDGE:
                # The rotation advances as in any week of the phase, at half the volume (D-050).
                return bridge_session(self._next_quality(number, phase, target, other_week_km))
            case WeekKind.DELOAD:
                return strides_session()
            case WeekKind.TAPER:
                return taper_session(target.is_marathon_or_longer)
            case WeekKind.RACE:
                return strides_session()  # keeps the legs sharp before the race (D-033)
            case WeekKind.RECOVERY:
                return no_session()
        raise ValueError(f"unknown week kind {kind}")

    def _next_quality(self, number: int, phase: Phase, target: Race, other_week_km: int) -> Session:
        """The next session of a rotation; each type progresses each time it occurs [2026]."""
        progress = self._progress
        rotation = _rotation(phase, target)
        session_type = rotation[progress.rotation_positions[rotation] % len(rotation)]
        progress.rotation_positions[rotation] += 1
        if session_type is SessionType.INTERVALS:
            session_type = self._instead_of_intervals(number, phase)
        occurrence = progress.occurrences[session_type]
        progress.occurrences[session_type] += 1
        paces = self._paces_at(number)
        return progression_session(session_type, occurrence, paces, self.season.load.easy_run_km, other_week_km)

    def _instead_of_intervals(self, number: int, phase: Phase) -> SessionType:
        """Intervals, unless a big ultra was just run (T) or a hilly one is close (H) (D-082)."""
        calendar = self.layout.calendar
        if any(
            race.is_big_ultra and 0 < number - calendar.week_of(race.last_day) <= NO_INTERVAL_WEEKS_AFTER_ULTRA
            for race in self.season.races
        ):
            return SessionType.THRESHOLD
        race = phase.race
        if (
            phase.kind is PhaseKind.SPECIFIC
            and race is not None
            and race.hilly
            and race.is_big_ultra
            and number > phase.last_week - NO_INTERVAL_WEEKS_BEFORE_HILLY_ULTRA
        ):
            return SessionType.HILLS
        return SessionType.INTERVALS

    def _paces_at(self, number: int) -> TrainingPaces:
        return paces_at(self._stages, number, self.paces)

    def _loading_long_run(self, kind: WeekKind, number: int, target: Race, tune_up_week: bool) -> LongRun:
        """+2 km a loading week up to the cap; after a race, a restart (TRAINING_MODEL.md §4, §6)."""
        progress = self._progress
        if progress.long_run_km is not None:
            in_specific_block = kind is WeekKind.SPECIFIC
            build_cap = long_run.stepped_build_cap(target.type, progress.weeks_at_build_cap)
            cap = long_run.cap(target.type) if in_specific_block else build_cap
            km = long_run.grow(progress.long_run_km, cap)
            if not in_specific_block and km >= build_cap:
                progress.weeks_at_build_cap += 1
        else:
            km = self._first_long_run_km(target)
        progress.record_loading_long_run(km)
        return LongRun(km, self._long_run_mp_km(kind, number, target, km, tune_up_week))

    def _bridge_long_run(self, kind: WeekKind, number: int, target: Race) -> LongRun:
        """Halfway from the recovery's long run to the restart, which the next loading week runs (D-070)."""
        return LongRun(halfway_km(self._easy_run_km(), self._first_long_run_km(target)))

    def _first_long_run_km(self, target: Race) -> int:
        """The first loading long run of the plan (the starting load) or after a race (a restart)."""
        previous_peak_km = self._progress.previous_peak_km
        if previous_peak_km is None:
            return self.season.load.long_run_km
        return long_run.restart(previous_peak_km, target.type, self._easy_run_km())

    def _long_run_mp_km(self, kind: WeekKind, number: int, target: Race, km: int, tune_up_week: bool) -> int:
        """MP km in every marathon-specific long run (D-060), none in a tune-up race's week (D-033)."""
        if kind is not WeekKind.SPECIFIC or target.type is not RaceType.MARATHON or target.hilly or tune_up_week:
            return 0
        progress = self._progress
        mp = self._paces_at(number).mp
        mp_km = marathon_long_run_mp_km(progress.mp_long_runs, mp, self.season.load.advanced)
        progress.mp_long_runs += 1
        return min(mp_km, km)

    def _taper_peak(self) -> int:
        """The peak the taper reduces from: since the last race, else before it, else the starting long run."""
        progress = self._progress
        return progress.peak_km or progress.previous_peak_km or self.season.load.long_run_km

    def _finish_race(self) -> None:
        progress = self._progress
        progress.previous_peak_km = self._taper_peak()
        progress.peak_km = None
        progress.weeks_at_build_cap = 0
        progress.long_run_km = None
        self._easy.finish_race()

    def _target(self, number: int) -> Race:
        """The next A or B race; after the last one, the last one; without any, the longest race."""
        upcoming = [race for race, race_week in self._race_weeks if race_week >= number]
        if upcoming:
            return upcoming[0]
        if self._race_weeks:
            return self._race_weeks[-1][0]
        return max(self.season.races, key=lambda race: race.distance_km)

    def _c_race(self, number: int) -> Race | None:
        """The week's C race; of several, the first (`warnings` reports the others)."""
        races = self._c_races.get(number)
        return races[0] if races else None

    def _overridden_easy_runs(self, week: Week, pattern: EasyRuns) -> tuple[int, ...]:
        return self._easy.runs_of(week.number, pattern)

    def _easy_run_km(self) -> int:
        """An easy run's length now: the floor of a reduced long run, and the recovery's long run."""
        return self.season.load.easy_run_km

    def _quality_km(self, quality: Session | Race, week_number: int) -> int:
        if isinstance(quality, Race):
            return round_km(quality.distance_km)  # a C race counts (owner, S5)
        return round_km(session_km(quality, self._paces_at(week_number), self.season.load.easy_run_km))

    def warnings(self, weeks: Sequence[Week]) -> tuple[PlanWarning, ...]:
        """W-1 for C races that share a week or fall in a recovery block (TRAINING_MODEL.md §4)."""
        shared = (
            PlanWarning(
                WarningCode.RACES_TOO_CLOSE,
                number,
                message("c_races_same_week", first=races[0].name, second=races[1].name),
            )
            for number, races in self._c_races.items()
            if len(races) > 1
        )
        in_recovery = (
            PlanWarning(
                WarningCode.RACES_TOO_CLOSE,
                week.number,
                message("c_race_in_recovery", race=race.name, after=week.phase.race.name),
            )
            for week in weeks
            if week.kind is WeekKind.RECOVERY and week.phase.race and (race := self._c_race(week.number))
        )
        return (*shared, *in_recovery)

    # --- overrides ----------------------------------------------------------------

    def with_overrides(self, weeks: tuple[Week, ...]) -> tuple[Week, ...]:
        """Apply `[overrides]`: each changes only its own week (D-012, D-030)."""
        return apply_overrides(self.season.overrides, weeks, self._quality_km, self._overridden_easy_runs)


def quality_beside(c_race: Race, kind: WeekKind) -> Session | Race:
    """A C race's week: a short one is the quality run; a long one took the long run's place, and one
    hard effort a week is enough (D-017, D-030)."""
    return no_session() if _replaces_long_run(c_race) and kind is not WeekKind.RACE else c_race


def _rotation(phase: Phase, target: Race) -> tuple[SessionType, ...]:
    """The quality rotation of a build or specific phase."""
    return _specific_rotation(target) if phase.kind is PhaseKind.SPECIFIC else BUILD_ROTATION


def _specific_rotation(race: Race) -> tuple[SessionType, ...]:
    """The quality runs of the race's specific block (TRAINING_MODEL.md §4, D-041)."""
    rotations = HILLY_SPECIFIC_ROTATION if race.hilly else SPECIFIC_ROTATION
    return rotations[race.type]


def _replaces_long_run(c_race: Race) -> bool:
    return c_race.type is not SHORT_C_RACE


def _race_weeks(phases: Sequence[Phase]) -> list[tuple[Race, int]]:
    """The A and B races with their race weeks (the last week of each taper), in order."""
    return [(phase.race, phase.last_week) for phase in phases if phase.kind is PhaseKind.TAPER and phase.race]


def _c_races_by_week(season: Season, layout: Layout) -> dict[int, list[Race]]:
    by_week: defaultdict[int, list[Race]] = defaultdict(list)
    for race in season.races:
        if not race.is_key:
            by_week[layout.calendar.week_of(race.date)].append(race)
    return dict(by_week)
