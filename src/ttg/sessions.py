"""The session catalogue: quality sessions and their progressions, long runs, easy runs.

Salvaged from the prototype (D-014): the H/I/T progressions and the quality-km
estimate, which reproduce the 2026 sessions (docs/TRAINING_MODEL.md §1, §3, §4).
Everything here is a pure function of an occurrence index; which week gets which
session is decided by the expanders (`ttg.expand`).
"""

import math
from collections.abc import Callable, Iterator
from dataclasses import replace

from ttg.model import EasyRuns, Session, SessionType, round_km
from ttg.paces import Pace, TrainingPaces

# A week has one quality run and one long run; the rest are easy runs (D-016).
RUNS_THAT_ARE_NOT_EASY = 2

# Quality-km estimate: warm-up + work + recoveries + cool-down [2026, prototype].
WARMUP_MINUTES = 10
COOLDOWN_MINUTES = 10
RECOVERY_JOG_MINUTES = 2  # between reps of I, T and MP; hill recovery lasts as long as the effort

# Where each progression starts [2026].
HILL_START_REPS, HILL_START_MINUTES = 6, 1
HILL_REPS_BEFORE_SPLIT = 10  # at this many reps: halve the reps, double the duration
# [owner, S8] A hill rep is at most 2′: short, hard uphill efforts. Longer climbs are the long run's
# route; sustained hard climbing is threshold work, which the T session covers (D-043).
MAX_HILL_REP_MINUTES = 2
# Hard effort in one session tops out around 15–20′ [source 31, 32]. The progression stays below it
# (9 × 2′ = 18′); it bounds overrides (W-9, D-043).
MAX_HILL_MINUTES = 20
INTERVAL_START_REPS, INTERVAL_START_MINUTES = 5, 3
THRESHOLD_START_REPS, THRESHOLD_START_MINUTES = 3, 8
THRESHOLD_LONGER_REP_EXTRA_MINUTES = 2  # 8′ → 10′ [2026]
# Tempo work is 15–40 min [source 5]: no more than 40′ at T in one session.
MAX_THRESHOLD_MINUTES = 40
MP_START_REPS, MP_REP_KM = 3, 3  # marathon-pace repeats, +1 rep a week [2026]
# [default, coach S13] At most 4 × 3 km, about 17 km with warm-up, jogs and cool-down: every
# marathon-specific long run also ends at MP (D-060).
MAX_MP_REPS = 4
# The last MP km of a marathon-specific long run: 6, 6, 8, 8, … Each distance is held for two long
# runs, since every long run of the block has them [default, coach S13] (D-060).
LONG_RUN_MP_START_KM, LONG_RUN_MP_STEP_KM = 6, 2
LONG_RUNS_PER_MP_STEP = 2
# [default, D-084] An advanced runner's: 8, 10, 12, 14, 16 km, a step every long run; Pfitzinger's
# marathon-pace long runs reach about 22 km [source 23, 24].
ADVANCED_LONG_RUN_MP_START_KM, ADVANCED_LONG_RUN_MP_MAX_KM = 8, 16
# Daniels: running at I pace in one session is at most the lesser of 10 km and 8 % of the
# week [source 11]. The I progression holds at the last step within it (owner, S5); compared in
# whole km, the sheet's precision (D-025).
MAX_INTERVAL_KM = 10
MAX_INTERVAL_SHARE_OF_WEEK = 0.08
# [default, coach S12] A week too small even for the first step (5 × 3′ is about 3 km at I) gets
# fewer reps of it, down to 3 × 3′; 9′ at I is still a VO₂max session [source 31: 2–4′ reps]. Below
# that the session stays at 3 × 3′ and W-7 says it is past the limit.
MIN_INTERVAL_REPS = 3
# Daniels: one session holds at most the lesser of 90 min or 16 miles at M pace [source 20].
# The 16 miles (25.7 km) only binds below 3:21/km, so the minutes are the cap here.
MAX_MARATHON_PACE_MINUTES = 90
# The quality run of the taper weeks before the race week: short threshold work,
# T 6 × 1 km [2026; "intensity is kept short", source 8] before a marathon or longer, and
# 4 × 1 km before a shorter race, to shed more fatigue [default, coach S13] (D-062).
TAPER_THRESHOLD_REPS, SHORT_RACE_TAPER_THRESHOLD_REPS = 6, 4
TAPER_THRESHOLD_REP_KM = 1

# [owner, S15] An easy run has to stay easy: no easy run grows past 10 km; a third easy run is the
# remedy for more mileage (W-13, D-079).
EASY_RUN_CAP_KM = 10

# [owner, S13] Towards an A race of a marathon or longer, with 4 or more runs a week, two easy runs
# grow by 2 km each, one after each deload, but not past the cap (D-059).
EASY_GROWTH_MIN_RUNS_PER_WEEK = 4
EASY_GROWTH_KM = 2
EASY_RUNS_THAT_GROW = 2

# [owner, S14] While a trained runner's long run is more than half the week, one km a loading week is
# added to the shortest easy run, up to the cap (D-068).
EASY_BALANCE_STEP_KM = 1

# The bridge week after a recovery block brings intensity back at half the volume: the session
# the progression gives that week, at half its reps, rounded down [default, owner S9; a gradual
# return after a race, source 9] (D-050).
BRIDGE_REPS_SHARE = 0.5
MIN_BRIDGE_REPS = 1  # a halved session keeps at least one rep

# A strides run (S): an easy run of e/2 km with short, fast, relaxed strides
# (TRAINING_MODEL.md §1) [default]. Only printed in the legend; the km are e/2.
STRIDES_COUNT, STRIDES_SECONDS = 6, 20

# Quality rotation of the build phase [2026]: each type progresses each time it occurs.
BUILD_ROTATION = (SessionType.HILLS, SessionType.INTERVALS, SessionType.THRESHOLD)


def hill_session(occurrence: int) -> Session:
    """6×1′, +1 rep each time; at 10 reps: halve the reps, double the duration; held at 9×2′ by the limits."""
    reps, minutes = _last_step_within(_uncapped_hill_shape, occurrence, _is_within_hill_limits)
    return Session(SessionType.HILLS, reps=reps, minutes=minutes)


def _uncapped_hill_shape(occurrence: int) -> tuple[int, int]:
    """(reps, minutes per rep) of the `occurrence`-th hill session, before the cap."""
    reps, minutes = HILL_START_REPS, HILL_START_MINUTES
    for _ in range(occurrence):
        reps += 1
        if reps >= HILL_REPS_BEFORE_SPLIT:
            reps //= 2
            minutes *= 2
    return reps, minutes


def interval_session(occurrence: int) -> Session:
    """5×3′ → 6×3′ → 5×4′ → 6×4′ → 5×5′ …"""
    return Session(
        SessionType.INTERVALS,
        reps=INTERVAL_START_REPS + occurrence % 2,
        minutes=INTERVAL_START_MINUTES + occurrence // 2,
    )


def capped_interval_session(occurrence: int, paces: TrainingPaces, easy_run_km: int, other_week_km: int) -> Session:
    """`interval_session`, held at the last step within Daniels' limit for its week; below the first
    step, fewer reps of it, down to `MIN_INTERVAL_REPS`.

    `other_week_km` are the week's km without this session (easy runs and long run).
    """
    candidates = list(_interval_candidates(occurrence))
    for session in candidates:
        week_km = other_week_km + round_km(session_km(session, paces, easy_run_km))
        if round_km(work_km(session, paces.interval)) <= interval_limit_km(week_km):
            return session
    return candidates[-1]


def _interval_candidates(occurrence: int) -> Iterator[Session]:
    """The progression's steps from `occurrence` back to the first, then the first with fewer reps."""
    for step in range(occurrence, -1, -1):
        yield interval_session(step)
    first = interval_session(0)
    for reps in range(INTERVAL_START_REPS - 1, MIN_INTERVAL_REPS - 1, -1):
        yield replace(first, reps=reps)


def interval_limit_km(week_km: int) -> int:
    """The most km at I pace one session of a `week_km` week should hold, in whole km."""
    return round_km(min(MAX_INTERVAL_KM, MAX_INTERVAL_SHARE_OF_WEEK * week_km))


def threshold_session(occurrence: int) -> Session:
    """3×8′ → 3×10′ → 4×8′ → 4×10′ → 5×8′, held there by the cap on minutes at T."""
    reps, minutes = _last_step_within(_uncapped_threshold_shape, occurrence, _is_within_threshold_cap)
    return Session(SessionType.THRESHOLD, reps=reps, minutes=minutes)


def _uncapped_threshold_shape(occurrence: int) -> tuple[int, int]:
    """(reps, minutes per rep) of the `occurrence`-th T session, before the cap."""
    reps = THRESHOLD_START_REPS + occurrence // 2
    minutes = THRESHOLD_START_MINUTES + THRESHOLD_LONGER_REP_EXTRA_MINUTES * (occurrence % 2)
    return reps, minutes


def _is_within_hill_limits(reps: int, rep_minutes: float) -> bool:
    """Reps of at most 2′, at most 20′ of effort in all (D-043)."""
    return rep_minutes <= MAX_HILL_REP_MINUTES and reps * rep_minutes <= MAX_HILL_MINUTES


def _is_within_threshold_cap(reps: int, rep_minutes: float) -> bool:
    return reps * rep_minutes <= MAX_THRESHOLD_MINUTES


def _last_step_within(
    shape: Callable[[int], tuple[int, int]], occurrence: int, fits: Callable[[int, int], bool]
) -> tuple[int, int]:
    """(reps, minutes per rep) of the `occurrence`-th step, or of the last earlier step that `fits`."""
    for step in range(occurrence, 0, -1):
        reps, minutes = shape(step)
        if fits(reps, minutes):
            return reps, minutes
    return shape(0)


def marathon_pace_session(occurrence: int, mp: Pace) -> Session:
    """3×3 km at MP, +1 rep a week up to 4×3 km, fewer where those pass the MP cap."""
    reps = min(MP_START_REPS + occurrence, MAX_MP_REPS, max(1, _max_marathon_pace_km(mp) // MP_REP_KM))
    return Session(SessionType.MARATHON_PACE, reps=reps, km=MP_REP_KM)


def marathon_long_run_mp_km(occurrence: int, mp: Pace, advanced: bool = False) -> int:
    """The MP km at the end of the `occurrence`-th marathon-specific long run: 6, 6, 8, 8, … up to the MP cap;
    an advanced runner's 8, 10, 12, … up to 16 km."""
    if advanced:
        km = ADVANCED_LONG_RUN_MP_START_KM + LONG_RUN_MP_STEP_KM * occurrence
        return min(km, ADVANCED_LONG_RUN_MP_MAX_KM, _max_marathon_pace_km(mp))
    steps = occurrence // LONG_RUNS_PER_MP_STEP
    return min(LONG_RUN_MP_START_KM + LONG_RUN_MP_STEP_KM * steps, _max_marathon_pace_km(mp))


def _max_marathon_pace_km(mp: Pace) -> int:
    """Whole km that fit into the MP cap."""
    return math.floor(MAX_MARATHON_PACE_MINUTES * mp.km_per_minute)


def taper_session(before_marathon_or_longer: bool) -> Session:
    reps = TAPER_THRESHOLD_REPS if before_marathon_or_longer else SHORT_RACE_TAPER_THRESHOLD_REPS
    return Session(SessionType.THRESHOLD, reps=reps, km=TAPER_THRESHOLD_REP_KM)


def bridge_session(session: Session) -> Session:
    """The bridge week's quality run: the week's session at half its reps, rounded down (D-050)."""
    if session.reps is None:
        return session
    reps = max(MIN_BRIDGE_REPS, math.floor(session.reps * BRIDGE_REPS_SHARE))
    return replace(session, reps=reps)


def strides_session() -> Session:
    return Session(SessionType.STRIDES)


def no_session() -> Session:
    return Session(SessionType.NONE)


def progression_session(
    session_type: SessionType, occurrence: int, paces: TrainingPaces, easy_run_km: int, other_week_km: int
) -> Session:
    """The `occurrence`-th session (from 0) of a progressing type: H, I, T or MP.

    `other_week_km` are the week's km without this session; the I cap depends on them.
    """
    match session_type:
        case SessionType.HILLS:
            return hill_session(occurrence)
        case SessionType.INTERVALS:
            return capped_interval_session(occurrence, paces, easy_run_km, other_week_km)
        case SessionType.THRESHOLD:
            return threshold_session(occurrence)
        case SessionType.MARATHON_PACE:
            return marathon_pace_session(occurrence, paces.mp)
    raise ValueError(f"{session_type} has no progression")


def half_easy_run_km(easy_run_km: int) -> int:
    """e/2 rounded up to whole km (D-022); also the length of a strides run."""
    return (easy_run_km + 1) // 2


def easy_run_kms(easy_run_km: int, runs_per_week: int, pattern: EasyRuns) -> tuple[int, ...]:
    """The easy runs of a week: all `easy_run_km`, the last halved in a reduced week (D-016, D-022)."""
    runs = (easy_run_km,) * (runs_per_week - RUNS_THAT_ARE_NOT_EASY)
    return reduced_easy_runs(runs) if pattern is EasyRuns.REDUCED else runs


def grown_easy_run_kms(easy_run_km: int, runs_per_week: int, steps: int, pattern: EasyRuns) -> tuple[int, ...]:
    """`easy_run_kms` with the first `steps` easy runs grown (D-059); a run at the cap or above stays."""
    grown_km = max(easy_run_km, min(easy_run_km + EASY_GROWTH_KM, EASY_RUN_CAP_KM))
    runs = easy_run_kms(easy_run_km, runs_per_week, EasyRuns.REGULAR)
    grown = (grown_km,) * len(runs[:steps]) + runs[steps:]
    return reduced_easy_runs(grown) if pattern is EasyRuns.REDUCED else grown


def reduced_easy_runs(runs: tuple[int, ...]) -> tuple[int, ...]:
    """A reduced week's easy runs: the last one halved (D-022)."""
    return (*runs[:-1], half_easy_run_km(runs[-1])) if runs else ()


def with_added_km(runs: tuple[int, ...], added_km: int, cap_km: int = EASY_RUN_CAP_KM) -> tuple[int, ...]:
    """The easy runs with `added_km` more, a km at a time to the shortest one below the cap (D-068)."""
    longer = list(runs)
    for _ in range(added_km):
        below_cap = [index for index, km in enumerate(longer) if km < cap_km]
        if not below_cap:
            break
        longer[min(below_cap, key=longer.__getitem__)] += EASY_BALANCE_STEP_KM
    return tuple(longer)


def halfway_km(first_km: int, second_km: int) -> int:
    """Halfway between two distances: a bridge week's runs (D-070)."""
    return round_km((first_km + second_km) / 2)


def session_km(session: Session, paces: TrainingPaces, easy_run_km: int) -> float:
    """Estimated km of a quality run, warm-up and cool-down included."""
    if session.type is SessionType.NONE:
        return 0.0
    if session.type is SessionType.STRIDES:
        return float(half_easy_run_km(easy_run_km))
    # Hill and fartlek efforts count at easy pace.
    work = work_km(session, _effort_pace(session.type, paces))
    recoveries = (_reps(session) - 1) * _recovery_minutes(session)
    easy_minutes = WARMUP_MINUTES + COOLDOWN_MINUTES + recoveries
    return work + easy_minutes * paces.easy.km_per_minute


def work_km(session: Session, pace: Pace) -> float:
    """Km of work (recoveries excluded) at `pace`, for repetitions given in minutes or in km."""
    if session.km is not None:
        return _reps(session) * session.km
    return _reps(session) * _rep_minutes(session) * pace.km_per_minute


def work_minutes(session: Session, pace: Pace) -> float:
    """Minutes of work (recoveries excluded) at `pace`, for repetitions given in minutes or in km."""
    if session.km is not None:
        return _reps(session) * session.km / pace.km_per_minute
    return _reps(session) * _rep_minutes(session)


def _reps(session: Session) -> int:
    if session.reps is None:
        raise ValueError(f"a {session.type} session has no repetitions")
    return session.reps


def _rep_minutes(session: Session) -> float:
    """Minutes per repetition of a session given in minutes (spec allows exactly one of minutes or km)."""
    if session.minutes is None:
        raise ValueError(f"this {session.type} session is given in km, not minutes")
    return session.minutes


def _effort_pace(session_type: SessionType, paces: TrainingPaces) -> Pace:
    return {
        SessionType.HILLS: paces.easy,
        SessionType.FARTLEK: paces.easy,  # effort-based, counted like hill efforts
        SessionType.INTERVALS: paces.interval,
        SessionType.THRESHOLD: paces.threshold,
        SessionType.MARATHON_PACE: paces.mp,
    }[session_type]


# Sessions whose recovery lasts as long as the effort: the jog down a hill, a fartlek's walk or jog.
EQUAL_RECOVERY_TYPES = (SessionType.HILLS, SessionType.FARTLEK)


def _recovery_minutes(session: Session) -> float:
    if session.type in EQUAL_RECOVERY_TYPES and session.minutes:
        return session.minutes
    return RECOVERY_JOG_MINUTES
