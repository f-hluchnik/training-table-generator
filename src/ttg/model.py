"""The domain model as immutable values.

The season is what the runner writes in season.toml; the schema is documented
in docs/PLAN.md §4 (D-025). Validation lives in `ttg.spec`; these classes only
hold already-validated data. The plan side (phases, weeks, the plan) is built by
`ttg.layout` and `ttg.expand`.
"""

import datetime as dt  # not `from datetime import date`: `Race.date` would shadow the type
import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from ttg.paces import MARATHON_KM, Pace, TrainingPaces, derive_paces

# D-016: 3–6 runs a week, default 4 (one quality run, one long run, the rest easy).
MIN_RUNS_PER_WEEK = 3
MAX_RUNS_PER_WEEK = 6
DEFAULT_RUNS_PER_WEEK = 4
# D-054: a beginner runs 2–4 times a week, default 3, as in the NHS Couch to 5K and Higdon's novice
# plans [source 33, 35]; with 2 runs, the short run carries the week's gentle intensity (owner, S11).
MIN_BEGINNER_RUNS_PER_WEEK = 2
MAX_BEGINNER_RUNS_PER_WEEK = 4
DEFAULT_BEGINNER_RUNS_PER_WEEK = 3

DEFAULT_TITLE = "training plan"
MAINTENANCE_TITLE = "maintenance plan"

# The 3:1 cycle: three loading weeks, then a deload [2026, source 6]. The count restarts after every
# week that is not a loading week (D-030), so a deload never follows a taper, race or recovery week
# directly.
LOADING_WEEKS_PER_DELOAD = 3

# D-075: a maintenance plan has no race to train for. 2–6 runs a week at either level [owner]; 12 weeks
# unless `weeks` says otherwise [default], within the 15 weeks over which reduced training has been
# shown to keep endurance [source 50].
MIN_MAINTENANCE_RUNS_PER_WEEK = 2
DEFAULT_MAINTENANCE_WEEKS = 12

# D-008, TRAINING_MODEL.md §8: the standard order in which sessions are dropped.
DEFAULT_RULES = (
    "Short on time: drop an easy run → intensity → long run.",
    "Tired or ill: drop intensity first.",
    # [coach, owner S9] Notes, not numbers on the sheet (D-050). The easy runs are the base: how they are
    # split, or a little more, matters less than running them week after week (owner, S12; D-058).
    "Easy runs are the base: split them as you like, or run a little more if it stays truly easy "
    "(not in the taper). Consistency counts most.",
    "Re-check paces after A races and every 2–3 months: easy by heart rate, T and MP by a race or test.",
)
# D-054: a beginner's sheet encourages; it gives no warnings (owner, S11). Run/walk: Galloway
# [source 40]; until a run needs no walking, the walk breaks are the interval work, as in Couch to 5K
# [source 33]; easy by the talk test [source 46]; the long run is kept first [default, coach S11].
BEGINNER_RULES = (
    "Can't run the whole way yet? Run and walk, and cover the distance: walk breaks are part of the plan.",
    "F and H go inside a run. Start them once you can run it without walking; until then, your walk "
    "breaks are the intervals.",
    "Easy means you can talk in full sentences. Slower is always fine.",
    "Short on time: skip an easy run and keep the long run. Tired or sore: rest, it is part of training.",
)


# Standard race distances (MARATHON_KM comes from `ttg.paces`, which needs it for MP).
TEN_K_KM = 10.0
HALF_MARATHON_KM = 21.0975
# [default] Tolerance when classifying a race by distance, so that rounded
# distances such as 21.1 or 42.2 still count as a half or a full marathon.
RACE_DISTANCE_SLACK_KM = 0.1
# [owner, S13] "Marathon distance or longer", counted from a round 42 km (D-059, D-062).
MARATHON_OR_LONGER_FROM_KM = 42.0
# [default, D-082] The ultra rules (recovery, intervals, long-run warning) start here; a "long ultra"
# gets a longer recovery and needs a longer long run.
BIG_ULTRA_FROM_KM = 50.0
LONG_ULTRA_FROM_KM = 80.0
# [default, D-082] No intervals in the weeks after a big ultra.
NO_INTERVAL_WEEKS_AFTER_ULTRA = 3


def round_km(km: float) -> int:
    """Whole km as printed on the sheet (D-025), halves rounded up."""
    return math.floor(km + 0.5)


# D-078: the note a maintenance plan carries, and its rules [owner]: take it lightly, other things first.
# Keeping the faster run matters most for keeping fitness [source 50].
MAINTENANCE_NOTE = (
    "Maintenance plan, no race to train for: take it lightly. If you would rather do something else, "
    "do that, and skip or swap runs without guilt."
)
MAINTENANCE_RULES = (
    MAINTENANCE_NOTE,
    "Short on time: keep the faster run and the long run; the easy runs go first.",
    "Tired or ill: rest, or just run easy.",
    "Easy means you can talk in full sentences.",
)
BEGINNER_MAINTENANCE_RULES = (
    MAINTENANCE_NOTE,
    "Can't run the whole way? Run and walk: walk breaks are part of the plan.",
    "F and H go inside a run, once you can run it without walking.",
    "Easy means you can talk in full sentences. Slower is always fine.",
)

# [default, D-083] Added to the rules when a race has a goal time: the later paces are not yet earned.
GOAL_PACE_RULE = "Goal paces assume you improve: if a session feels too hard, stay with the previous paces."

# [default, coach S13] Added to the default rules, of either level, when a race is hilly (D-061).
HILLY_RULE = "Hilly race: keep the H runs, and take long runs over rolling terrain to get used to up and down."


class SeasonError(ValueError):
    """The season is invalid and nothing is built. The message names the field."""


class Priority(StrEnum):
    """Race priority (D-017)."""

    A = "A"  # full taper and recovery
    B = "B"  # taper shortened by one week
    C = "C"  # tune-up: replaces one quality run; no taper, specific or recovery block


class RaceType(StrEnum):
    """The race type decides phase lengths and the specific block (TRAINING_MODEL.md §4–§6).

    The values are the phase labels of the race-specific block when the race is the distance its
    type is named after (D-026, D-042).
    """

    TEN_K = "10 km"  # up to 10 km
    HALF = "half"  # up to a half marathon
    MARATHON = "marathon"  # up to a marathon
    ULTRA = "ultra"  # longer

    @classmethod
    def of(cls, distance_km: float) -> "RaceType":
        if distance_km <= TEN_K_KM + RACE_DISTANCE_SLACK_KM:
            return cls.TEN_K
        if distance_km <= HALF_MARATHON_KM + RACE_DISTANCE_SLACK_KM:
            return cls.HALF
        if distance_km <= MARATHON_KM + RACE_DISTANCE_SLACK_KM:
            return cls.MARATHON
        return cls.ULTRA


# The distance each race type is named after (D-042). An ultra is any distance beyond a marathon.
NAMED_DISTANCE_KM: Mapping[RaceType, float] = MappingProxyType(
    {RaceType.TEN_K: TEN_K_KM, RaceType.HALF: HALF_MARATHON_KM, RaceType.MARATHON: MARATHON_KM}
)


class SessionType(StrEnum):
    """Quality-run types (TRAINING_MODEL.md §1)."""

    HILLS = "H"
    FARTLEK = "F"  # effort-based, "comfortably hard", walk or jog between: a beginner's intervals (D-054)
    INTERVALS = "I"
    THRESHOLD = "T"
    MARATHON_PACE = "MP"
    STRIDES = "S"
    NONE = "none"

    @property
    def has_repetitions(self) -> bool:
        return self not in (SessionType.STRIDES, SessionType.NONE)


class EasyRuns(StrEnum):
    """The easy-run pattern of a week (D-022)."""

    REGULAR = "regular"  # every easy run is the full length
    REDUCED = "reduced"  # the last easy run is halved


@dataclass(frozen=True)
class Race:
    name: str
    date: dt.date
    distance_km: float
    priority: Priority = Priority.A
    end: dt.date | None = None  # last day of a multi-day race
    # Phase-length overrides in weeks (D-009, D-025); None = the default for the distance.
    taper_weeks: int | None = None  # includes the race week
    specific_weeks: int | None = None
    recovery_weeks: int | None = None
    # A course where climbs, not a steady pace, decide the effort: its race-specific block
    # leans into hill repeats and has no marathon-pace work (D-041).
    hilly: bool = False
    # A distance the runner aims to cover by the date, not an event: the sheet says GOAL (D-054).
    goal: bool = False
    # The time the runner wants to run here: MP, T and I move towards it over the season (D-083).
    goal_time: dt.timedelta | None = None

    @property
    def last_day(self) -> dt.date:
        return self.end or self.date

    @property
    def type(self) -> RaceType:
        return RaceType.of(self.distance_km)

    @property
    def is_its_types_distance(self) -> bool:
        """A 10 km, half or full marathon (within the slack), or any ultra: the type names the race (D-042)."""
        named_km = NAMED_DISTANCE_KM.get(self.type)
        return named_km is None or abs(self.distance_km - named_km) <= RACE_DISTANCE_SLACK_KM

    @property
    def is_marathon_or_longer(self) -> bool:
        return self.distance_km >= MARATHON_OR_LONGER_FROM_KM

    @property
    def is_big_ultra(self) -> bool:
        return self.distance_km >= BIG_ULTRA_FROM_KM

    @property
    def is_key(self) -> bool:
        """A and B races get their own phases; C races only replace a quality run (D-017)."""
        return self.priority is not Priority.C


@dataclass(frozen=True)
class RaceResult:
    """A recent race result: the anchor for the default paces (D-015)."""

    distance_km: float
    time: dt.timedelta


# [default, coach S11] Without a race result (a beginner, D-054), the km of hill sessions and the
# time cap of a beginner's long run are estimated from an easy pace of about 8:00/km: a 5 km in
# 32:00 gives 7:57. The sheet prints no pace then, only "conversational".
BEGINNER_REFERENCE_RESULT = RaceResult(distance_km=5.0, time=dt.timedelta(minutes=32))


@dataclass(frozen=True)
class Paces:
    """The pace anchor and the optional overrides (D-005)."""

    race_result: RaceResult | None  # optional for a beginner (D-054)
    easy: Pace | None = None
    mp: Pace | None = None
    threshold: Pace | None = None
    interval: Pace | None = None
    progress: bool = True  # MP, T and I move towards the goal times (D-089)

    def resolve(self) -> TrainingPaces:
        """The paces to use: each override where given, otherwise the derived default (D-005, D-015)."""
        result = self.race_result or BEGINNER_REFERENCE_RESULT
        derived = derive_paces(result.distance_km, result.time)
        return TrainingPaces(
            easy=derived.easy if self.easy is None else self.easy,
            mp=derived.mp if self.mp is None else self.mp,
            threshold=derived.threshold if self.threshold is None else self.threshold,
            interval=derived.interval if self.interval is None else self.interval,
        )


@dataclass(frozen=True)
class Load:
    """What the runner runs now (PLAN §4)."""

    easy_run_km: int
    long_run_km: int  # the long run of the first week
    runs_per_week: int = DEFAULT_RUNS_PER_WEEK
    beginner: bool = False  # the gentle rules of TRAINING_MODEL.md §11 (D-054)
    maintenance: bool = False  # no race: keep fit, TRAINING_MODEL.md §12 (D-075)
    grow_easy_runs: bool = False  # the easy runs may grow, as a mitigation (D-079)
    advanced: bool = False  # more marathon pace in marathon long runs (D-084)


@dataclass(frozen=True)
class Session:
    """A quality session: `reps` × (`minutes` or `km`), or a type without repetitions."""

    type: SessionType
    reps: int | None = None
    minutes: float | None = None
    km: float | None = None


@dataclass(frozen=True)
class WeekOverride:
    """Manual changes to one week (D-012); unset fields keep the computed value."""

    week: int
    easy: EasyRuns | None = None
    quality: Session | None = None
    long_run_km: int | None = None
    note: str | None = None


@dataclass(frozen=True)
class Sheet:
    """Display-only settings."""

    title: str = DEFAULT_TITLE
    rules: tuple[str, ...] = DEFAULT_RULES


@dataclass(frozen=True)
class Season:
    races: tuple[Race, ...]  # sorted by date
    paces: Paces
    load: Load
    start: dt.date | None = None  # at most one of start and weeks (D-004)
    weeks: int | None = None
    sheet: Sheet = Sheet()
    overrides: tuple[WeekOverride, ...] = ()  # sorted by week


# --- plan side -----------------------------------------------------------------


class PhaseKind(StrEnum):
    """The phases the layout places (TRAINING_MODEL.md §4–§5).

    Deload and race weeks are week kinds inside these phases (`WeekKind`).
    """

    BUILD = "build"  # general preparation
    SPECIFIC = "specific"  # race-specific preparation
    TAPER = "taper"  # ends with the race week
    RECOVERY = "recovery"  # after a race
    MAINTAIN = "maintain"  # the whole of a maintenance plan (D-075)


@dataclass(frozen=True)
class Phase:
    kind: PhaseKind
    first_week: int  # 1-based week number
    weeks: int
    race: Race | None = None  # the race prepared for or recovered from; None for build

    @property
    def last_week(self) -> int:
        return self.first_week + self.weeks - 1


class WeekKind(StrEnum):
    """What a week is for (PLAN §4 `weeks[].kind`).

    Build and specific weeks are the loading weeks of the 3:1 cycle; a deload can
    fall inside either phase. The race week is the last week of a taper. A bridge
    week is the first week of a build or specific phase after a recovery block (D-050).
    """

    BUILD = "build"
    DELOAD = "deload"
    SPECIFIC = "specific"
    BRIDGE = "bridge"
    TAPER = "taper"
    RACE = "race"
    RECOVERY = "recovery"

    @property
    def is_loading(self) -> bool:
        return self in (WeekKind.BUILD, WeekKind.SPECIFIC)


@dataclass(frozen=True)
class LongRun:
    km: int
    mp_km: int = 0  # the last km at marathon pace, printed `28 km (10 MP)` (D-018)


@dataclass(frozen=True)
class Week:
    number: int  # 1-based
    days: tuple[dt.date, ...]  # Monday to Sunday
    month: int  # 1–12, the month of the week's Thursday
    kind: WeekKind
    phase: Phase
    target: Race | None  # the race the week works toward, deciding the long-run cap; None: maintenance
    easy: tuple[int, ...]  # km of each easy run
    quality: Session | Race  # a C race up to 10 km replaces the quality run (D-017, D-030)
    quality_km: int  # estimate (TRAINING_MODEL.md §3); a C race counts its distance
    # A race replaces the long run: the A or B race of the week, or a C race from the half
    # marathon up (D-030). None: no long run.
    long_run: LongRun | Race | None
    note: str | None = None  # override text for the last column (D-025)

    @property
    def long_run_km(self) -> int:
        return counted_long_run_km(self.long_run)

    @property
    def planned_km(self) -> int:
        """The sum of all runs (D-006)."""
        return sum(self.easy) + self.quality_km + self.long_run_km


def counted_long_run_km(long_run: LongRun | Race | None) -> int:
    """The km a long-run cell adds to the week: a C race counts its distance, an A or B race does not
    (owner, S5; D-030)."""
    if isinstance(long_run, LongRun):
        return long_run.km
    if isinstance(long_run, Race) and not long_run.is_key:
        return round_km(long_run.distance_km)
    return 0


class WarningCode(StrEnum):
    """Check codes (TRAINING_MODEL.md §7)."""

    RACES_TOO_CLOSE = "W-1"
    PLAN_TOO_SHORT = "W-2"
    WEEKLY_RAMP = "W-3"
    LONG_RUN_SHARE = "W-4"
    LONG_RUN_ABOVE_CAP = "W-5"
    THRESHOLD_VOLUME = "W-6"
    INTERVAL_VOLUME = "W-7"
    PACE_CONSISTENCY = "W-8"
    HILL_VOLUME = "W-9"
    QUALITY_LONGER_THAN_LONG_RUN = "W-10"
    BELOW_STARTING_LEVEL = "W-11"
    MARATHON_BASE = "W-12"
    LONG_EASY_RUNS = "W-13"
    SHORT_ULTRA_LONG_RUN = "W-14"
    INTERVALS_AFTER_ULTRA = "W-15"
    GOAL_PACE = "W-16"
    GOAL_PACE_UNUSED = "W-17"


@dataclass(frozen=True)
class PlanWarning:
    """Questionable input: the plan is still built (D-001). Not printed on the sheet (D-027)."""

    code: WarningCode
    week: int | None
    message: str


@dataclass(frozen=True)
class PaceStage:
    """The paces of a run of weeks: towards a goal time they move in steps (D-083)."""

    first_week: int
    last_week: int
    paces: TrainingPaces


@dataclass(frozen=True)
class Plan:
    season: Season
    paces: TrainingPaces  # overrides applied
    weeks: tuple[Week, ...]
    warnings: tuple[PlanWarning, ...]  # all of them, ordered by week: layout, expansion and checks
    # Empty when the paces are the same all season; else consecutive stages covering every week.
    pace_stages: tuple[PaceStage, ...] = ()

    def paces_at(self, week: int) -> TrainingPaces:
        return paces_at(self.pace_stages, week, self.paces)


def paces_at(stages: tuple[PaceStage, ...], week: int, otherwise: TrainingPaces) -> TrainingPaces:
    return next((stage.paces for stage in stages if stage.first_week <= week <= stage.last_week), otherwise)
