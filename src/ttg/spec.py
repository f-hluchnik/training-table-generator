"""Read and validate season.toml (schema: docs/PLAN.md §4, D-025).

Invalid input is an error and nothing is built (PLAN §3); every message names
the offending field, e.g. `race[2].date: ...`. Questionable but valid input is
left to the checks, which only warn (D-001).
"""

import datetime as dt  # not `from datetime import date`: the reader `_Table.date` would shadow it
import math
import re
import tomllib
from collections.abc import Iterable
from enum import Enum, StrEnum, auto
from pathlib import Path
from typing import Any, NoReturn, TypeGuard, TypeVar, overload

from ttg.beginner import default_easy_run_km
from ttg.messages import Message, message, render
from ttg.model import (
    DEFAULT_BEGINNER_RUNS_PER_WEEK,
    DEFAULT_RUNS_PER_WEEK,
    MAX_BEGINNER_RUNS_PER_WEEK,
    MAX_RUNS_PER_WEEK,
    MIN_BEGINNER_RUNS_PER_WEEK,
    MIN_MAINTENANCE_RUNS_PER_WEEK,
    MIN_RUNS_PER_WEEK,
    EasyRuns,
    Load,
    Paces,
    Priority,
    Race,
    RaceResult,
    RaceType,
    Season,
    SeasonError,
    Session,
    SessionType,
    Sheet,
    WeekOverride,
)
from ttg.paces import Pace, PaceFormatError, PaceZeroError
from ttg.texts import TEXTS, Language, Texts

_TOML_LINE_PATTERN = re.compile(r"at line (\d+)")
_DURATION_PATTERN = re.compile(r"(?:(\d+):([0-5]\d)|(\d+)):([0-5]\d)")

_Choice = TypeVar("_Choice", bound=StrEnum)
_T = TypeVar("_T")

# Fields of `Race` that override a phase length (D-009), and of `Session` that
# describe its repetitions.
_PHASE_LENGTH_FIELDS = ("taper_weeks", "specific_weeks", "recovery_weeks")
_REPETITION_FIELDS = ("reps", "minutes", "km")
# `runs_per_week`: (default, minimum, maximum), for everyone (D-016) and for a beginner (D-054).
_RUNS_PER_WEEK = (DEFAULT_RUNS_PER_WEEK, MIN_RUNS_PER_WEEK, MAX_RUNS_PER_WEEK)
_BEGINNER_RUNS_PER_WEEK = (DEFAULT_BEGINNER_RUNS_PER_WEEK, MIN_BEGINNER_RUNS_PER_WEEK, MAX_BEGINNER_RUNS_PER_WEEK)


def load_season(path: Path) -> Season:
    """Read and validate a season file."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise SeasonError(_at(str(path), message("error.not_utf8", reason=error.reason, byte=error.start))) from None
    try:
        return parse_season_text(text)
    except SeasonError as error:
        raise SeasonError(_at(str(path), error.text)) from None


def peek_language(text: str) -> Language:
    """The language of the sheet a season file asks for, for the messages about an invalid file: English
    where the file cannot be read that far (the file's own errors are then what is reported)."""
    try:
        sheet: dict[str, Any] = tomllib.loads(text)["sheet"]
        return Language(sheet["language"])
    except (tomllib.TOMLDecodeError, TypeError, KeyError, ValueError):
        return Language.ENGLISH


def parse_season_text(text: str) -> Season:
    """Read and validate the text of a season file; an error names the line or the field."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SeasonError(_describe_toml_error(text, error)) from None
    return parse_season(data)


def parse_season(data: dict[str, Any]) -> Season:
    """Validate parsed TOML and build the `Season`."""
    root = _Table(data, "")
    start = root.date("start")
    weeks = root.integer("weeks", minimum=1)
    maintenance = _load_flag(data, "maintenance")
    # Without a race, `weeks` is the plan's length, so it goes with `start` (D-075).
    if start is not None and weeks is not None and not maintenance:
        _fail("weeks", message("error.weeks_and_start"))
    if maintenance and data.get("race"):
        _fail("race", message("error.maintenance_race"))
    # A beginner may give no race: "just start running" (D-054, `ttg.beginner.with_a_goal`). The flag
    # is looked up first, so the races are still checked before the load.
    races = _parse_races(
        root.tables("race") if root.has("race") else [], required=not (maintenance or _load_flag(data, "beginner"))
    )
    load = _parse_load(root.table("load", REQUIRED))
    season = Season(
        races=races,
        paces=_parse_paces(root.table("paces", None if load.beginner else REQUIRED), load.beginner),
        load=load,
        start=start,
        weeks=weeks,
        sheet=_parse_sheet(root.table("sheet"), load, races),
        overrides=_parse_overrides(root.table("overrides")),
    )
    root.close()
    _check_goal_times(races, load)
    _check_races_not_before_start(races, start)
    return season


# --- sections ----------------------------------------------------------------


def _load_flag(data: dict[str, Any], key: str) -> bool:
    """A `[load]` flag that the file as a whole depends on, looked up before the load is read."""
    load = data.get("load")
    return isinstance(load, dict) and load.get(key) is True


def _parse_races(tables: list["_Table"], required: bool) -> tuple[Race, ...]:
    if not tables and required:
        _fail("race", message("error.race_required"))
    races = [_parse_race(table) for table in tables]
    _check_unique_names(races, tables)
    return tuple(sorted(races, key=lambda race: race.date))


def _parse_race(table: "_Table") -> Race:
    race_date = table.date("date", REQUIRED)
    end = table.date("end")
    if end is not None and end < race_date:
        _fail(table.path_of("end"), message("error.end_before_date", end=str(end), date=str(race_date)))
    race = Race(
        name=table.text("name", REQUIRED),
        date=race_date,
        end=end,
        distance_km=table.positive_number("distance_km", REQUIRED),
        priority=table.choice("priority", Priority, Priority.A),
        taper_weeks=table.integer("taper_weeks", minimum=1),
        specific_weeks=table.integer("specific_weeks", minimum=0),
        recovery_weeks=table.integer("recovery_weeks", minimum=0),
        hilly=table.boolean("hilly", False),
        goal=table.boolean("goal", False),
        goal_time=table.duration("goal_time"),
    )
    table.close()
    _check_c_race_fields(race, table)
    return race


def _check_c_race_fields(race: Race, table: "_Table") -> None:
    """C races get no taper, specific or recovery block (D-017). `hilly` is allowed on them (D-085)."""
    if race.is_key:
        return
    for key in _PHASE_LENGTH_FIELDS:
        if getattr(race, key) is not None:
            _fail(table.path_of(key), message("error.c_race_blocks"))


def _check_goal_times(races: tuple[Race, ...], load: Load) -> None:
    """A goal time sets training paces, so only where paces mean something (D-083)."""
    for race in races:
        if race.goal_time is None:
            continue
        where = f'race "{race.name}".goal_time'
        if load.beginner:
            _fail(where, message("error.goal.beginner"))
        if not race.is_key:
            _fail(where, message("error.goal.c_race"))
        if race.type is RaceType.ULTRA:
            _fail(where, message("error.goal.ultra"))


def _check_unique_names(races: list[Race], tables: list["_Table"]) -> None:
    seen: set[str] = set()
    for race, table in zip(races, tables, strict=True):
        if race.name in seen:
            _fail(table.path_of("name"), message("error.name_used", name=race.name))
        seen.add(race.name)


def _check_races_not_before_start(races: Iterable[Race], start: dt.date | None) -> None:
    if start is None:
        return
    for race in races:
        if race.last_day < start:
            _fail(
                "start",
                message("error.start_after_race", start=str(start), name=race.name, last_day=str(race.last_day)),
            )


def _parse_paces(table: "_Table | None", beginner: bool) -> Paces:
    """A beginner needs no race result, so no `[paces]` at all (D-054)."""
    if table is None:
        return Paces(race_result=None)
    result_table = table.table("race_result", None if beginner else REQUIRED)
    paces = Paces(
        race_result=None if result_table is None else _parse_race_result(result_table),
        easy=table.pace("easy"),
        mp=table.pace("mp"),
        threshold=table.pace("threshold"),
        interval=table.pace("interval"),
        progress=table.boolean("progress", True),
    )
    table.close()
    return paces


def _parse_race_result(table: "_Table") -> RaceResult:
    result = RaceResult(
        distance_km=table.positive_number("distance_km", REQUIRED),
        time=table.duration("time", REQUIRED),
    )
    table.close()
    return result


def _parse_load(table: "_Table") -> Load:
    """A beginner runs 2–4 times a week, and the easy run follows from the long run (D-054); a
    maintenance plan allows 2–6 at either level (D-075)."""
    beginner = table.boolean("beginner", False)
    maintenance = table.boolean("maintenance", False)
    grow_easy_runs = table.boolean("grow_easy_runs", False)
    advanced = table.boolean("advanced", False)
    if advanced and (beginner or maintenance):
        _fail(table.path_of("advanced"), message("error.advanced_conflict"))
    easy_run_km = table.integer("easy_run_km", minimum=1)
    if easy_run_km is None and not beginner:
        _fail(table.path_of("easy_run_km"), message("error.missing"))
    long_run_km = table.integer("long_run_km", REQUIRED, minimum=1)
    default_runs, min_runs, max_runs = _BEGINNER_RUNS_PER_WEEK if beginner else _RUNS_PER_WEEK
    if maintenance:
        min_runs, max_runs = MIN_MAINTENANCE_RUNS_PER_WEEK, MAX_RUNS_PER_WEEK
    load = Load(
        easy_run_km=default_easy_run_km(long_run_km) if easy_run_km is None else easy_run_km,
        long_run_km=long_run_km,
        runs_per_week=table.integer("runs_per_week", default_runs, minimum=min_runs, maximum=max_runs),
        beginner=beginner,
        maintenance=maintenance,
        grow_easy_runs=grow_easy_runs,
        advanced=advanced,
    )
    table.close()
    return load


def _default_rules(texts: Texts, load: Load, races: tuple[Race, ...]) -> tuple[str, ...]:
    """The level's footer rules, with the hilly cue when a race is hilly (D-061)."""
    if load.maintenance:
        return texts.beginner_maintenance_rules if load.beginner else texts.maintenance_rules
    rules = texts.beginner_rules if load.beginner else texts.default_rules
    if any(race.hilly for race in races):
        rules = (*rules, texts.hilly_rule)
    if any(race.goal_time for race in races):
        rules = (*rules, texts.goal_pace_rule)
    return rules


def _parse_sheet(table: "_Table | None", load: Load, races: tuple[Race, ...]) -> Sheet:
    language = table.choice("language", Language, Language.ENGLISH) if table else Language.ENGLISH
    texts = TEXTS[language]
    default_title = texts.maintenance_title if load.maintenance else texts.title
    default_rules = _default_rules(texts, load, races)
    if table is None:
        return Sheet(title=default_title, rules=default_rules)
    sheet = Sheet(
        title=table.text("title", default_title),
        rules=table.texts("rules", default_rules),
        language=language,
    )
    table.close()
    return sheet


def _parse_overrides(table: "_Table | None") -> tuple[WeekOverride, ...]:
    if table is None:
        return ()
    overrides = [_parse_override(key, table) for key in table.names()]
    return tuple(sorted(overrides, key=lambda override: override.week))


def _parse_override(key: str, parent: "_Table") -> WeekOverride:
    if not key.isdecimal() or int(key) < 1:
        _fail(parent.path_of(key), message("error.week_number"))
    table = parent.table(key, REQUIRED)
    quality_table = table.table("quality")
    override = WeekOverride(
        week=int(key),
        easy=table.choice("easy", EasyRuns),
        quality=None if quality_table is None else _parse_session(quality_table),
        long_run_km=table.integer("long_run_km", minimum=0),
        note=table.text("note"),
    )
    table.close()
    return override


def _parse_session(table: "_Table") -> Session:
    session = Session(
        type=table.choice("type", SessionType, REQUIRED),
        reps=table.integer("reps", minimum=1),
        minutes=table.positive_number("minutes"),
        km=table.positive_number("km"),
    )
    table.close()
    if session.type.has_repetitions:
        _check_repeated_session(session, table)
    else:
        _check_session_without_repetitions(session, table)
    return session


def _check_repeated_session(session: Session, table: "_Table") -> None:
    if session.reps is None:
        _fail(table.path_of("reps"), message("error.reps_missing", type=str(session.type)))
    if (session.minutes is None) == (session.km is None):
        _fail(table.path, message("error.minutes_or_km", type=str(session.type)))


def _check_session_without_repetitions(session: Session, table: "_Table") -> None:
    for key in _REPETITION_FIELDS:
        if getattr(session, key) is not None:
            _fail(table.path_of(key), message("error.takes_no", type=str(session.type), key=key))


# --- field reading -----------------------------------------------------------


class _Required(Enum):
    """The `default` of a required field: a missing field is an error."""

    REQUIRED = auto()


REQUIRED = _Required.REQUIRED


class _Table:
    """One TOML table: typed access to its fields, and a check for unknown ones.

    Every reader takes a `default`: what a missing field reads as, or `REQUIRED`.
    """

    def __init__(self, data: dict[str, Any], path: str) -> None:
        self._data = data
        self._read: set[str] = set()
        self.path = path

    def path_of(self, key: str) -> str:
        return f"{self.path}.{key}" if self.path else key

    def names(self) -> list[str]:
        """The table's field names, for tables keyed by data such as [overrides]."""
        return list(self._data)

    def close(self) -> None:
        """Fail on a field that no reader asked for."""
        for key in self._data:
            if key not in self._read:
                _fail(self.path_of(key), message("error.unknown_field"))

    @overload
    def text(self, key: str, default: str | _Required) -> str: ...
    @overload
    def text(self, key: str, default: None = None) -> str | None: ...
    def text(self, key: str, default: str | _Required | None = None) -> str | None:
        value = self._value(key)
        if value is None:
            return self._missing(key, default)
        if not isinstance(value, str) or not value.strip():
            self._wrong_type(key, message("expected.text"), value)
        return value.strip()

    def texts(self, key: str, default: tuple[str, ...]) -> tuple[str, ...]:
        value = self._value(key)
        if value is None:
            return default
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            self._wrong_type(key, message("expected.texts"), value)
        return tuple(value)

    @overload
    def integer(
        self, key: str, default: int | _Required, *, minimum: int | None = None, maximum: int | None = None
    ) -> int: ...
    @overload
    def integer(
        self, key: str, default: None = None, *, minimum: int | None = None, maximum: int | None = None
    ) -> int | None: ...
    def integer(
        self,
        key: str,
        default: int | _Required | None = None,
        *,
        minimum: int | None = None,
        maximum: int | None = None,
    ) -> int | None:
        value = self._value(key)
        if value is None:
            return self._missing(key, default)
        if not _is_integer(value):
            self._wrong_type(key, message("expected.integer"), value)
        if minimum is not None and value < minimum:
            _fail(self.path_of(key), message("error.at_least", minimum=minimum, value=value))
        if maximum is not None and value > maximum:
            _fail(self.path_of(key), message("error.at_most", maximum=maximum, value=value))
        return value

    @overload
    def positive_number(self, key: str, default: _Required) -> float: ...
    @overload
    def positive_number(self, key: str, default: None = None) -> float | None: ...
    def positive_number(self, key: str, default: _Required | None = None) -> float | None:
        """A finite number greater than 0; whole numbers are accepted too."""
        value = self._value(key)
        if value is None:
            return self._missing(key, default)
        if not (_is_integer(value) or isinstance(value, float)) or not math.isfinite(value):
            self._wrong_type(key, message("expected.number"), value)
        if value <= 0:
            _fail(self.path_of(key), message("error.positive", value=value))
        return float(value)

    @overload
    def date(self, key: str, default: _Required) -> dt.date: ...
    @overload
    def date(self, key: str, default: None = None) -> dt.date | None: ...
    def date(self, key: str, default: _Required | None = None) -> dt.date | None:
        value = self._value(key)
        if value is None:
            return self._missing(key, default)
        if not isinstance(value, dt.date) or isinstance(value, dt.datetime):
            self._wrong_type(key, message("expected.date"), value)
        return value

    def boolean(self, key: str, default: bool) -> bool:
        value = self._value(key)
        if value is None:
            return default
        if not isinstance(value, bool):
            self._wrong_type(key, message("expected.bool"), value)
        return value

    def pace(self, key: str) -> Pace | None:
        text = self.text(key)
        if text is None:
            return None
        try:
            return Pace.parse(text)
        except PaceFormatError:
            _fail(self.path_of(key), message("error.pace_format", text=text))
        except PaceZeroError:
            _fail(self.path_of(key), message("error.pace_zero"))

    @overload
    def duration(self, key: str, default: _Required) -> dt.timedelta: ...
    @overload
    def duration(self, key: str, default: None = None) -> dt.timedelta | None: ...
    def duration(self, key: str, default: _Required | None = None) -> dt.timedelta | None:
        """A time, "h:mm:ss" or "m:ss"."""
        text = self.text(key)
        if text is None:
            return self._missing(key, default)
        try:
            return _parse_duration(text)
        except _TimeProblem as problem:
            _fail(self.path_of(key), problem.text)

    @overload
    def choice(self, key: str, choices: type[_Choice], default: _Choice | _Required) -> _Choice: ...
    @overload
    def choice(self, key: str, choices: type[_Choice], default: None = None) -> _Choice | None: ...
    def choice(self, key: str, choices: type[_Choice], default: _Choice | _Required | None = None) -> _Choice | None:
        text = self.text(key)
        if text is None:
            return self._missing(key, default)
        try:
            return choices(text)
        except ValueError:
            allowed = ", ".join(f'"{choice}"' for choice in choices)
            _fail(self.path_of(key), message("error.one_of", allowed=allowed, text=text))

    @overload
    def table(self, key: str, default: _Required) -> "_Table": ...
    @overload
    def table(self, key: str, default: None = None) -> "_Table | None": ...
    def table(self, key: str, default: _Required | None = None) -> "_Table | None":
        value = self._value(key)
        if value is None:
            return self._missing(key, default)
        if not isinstance(value, dict):
            self._wrong_type(key, message("expected.table"), value)
        return _Table(value, self.path_of(key))

    def has(self, key: str) -> bool:
        return self._value(key) is not None

    def tables(self, key: str) -> list["_Table"]:
        """A required array of tables, e.g. [[race]]; paths are numbered from 1."""
        value = self._value(key)
        if value is None:
            self._missing(key, REQUIRED)
        if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
            self._wrong_type(key, message("expected.tables", key=key), value)
        return [_Table(item, f"{self.path_of(key)}[{number}]") for number, item in enumerate(value, start=1)]

    def _value(self, key: str) -> Any:
        """The raw value, None if missing; marks the field as read."""
        self._read.add(key)
        return self._data.get(key)

    def _missing(self, key: str, default: _T | _Required) -> _T:
        """What a missing field reads as: its default, or an error if it is required."""
        if isinstance(default, _Required):
            _fail(self.path_of(key), message("error.missing"))
        return default

    def _wrong_type(self, key: str, expected: Message, value: Any) -> NoReturn:
        shown = f'"{value}"' if isinstance(value, str) else str(value)
        _fail(self.path_of(key), message("error.expected", expected=expected, shown=shown))


def _is_integer(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_duration(text: str) -> dt.timedelta:
    """Parse "h:mm:ss" or "m:ss", e.g. "3:30:02" or "42:15"."""
    match = _DURATION_PATTERN.fullmatch(text)
    if match is None:
        raise _TimeProblem(message("error.time_format", text=text))
    hours, minutes_after_hours, minutes_only, seconds = match.groups()
    duration = dt.timedelta(
        hours=int(hours or 0),
        minutes=int(minutes_after_hours or minutes_only),
        seconds=int(seconds),
    )
    if not duration:
        raise _TimeProblem(message("error.time_zero"))
    return duration


def _describe_toml_error(text: str, error: tomllib.TOMLDecodeError) -> Message:
    """tomllib reports only a position; quote the line, which names the field."""
    match = _TOML_LINE_PATTERN.search(str(error))
    if match is None:
        return message("error.toml", detail=str(error))
    line_number = int(match.group(1))
    lines = text.splitlines()
    line = lines[line_number - 1].strip() if line_number <= len(lines) else ""
    return message("error.toml.line", line=line_number, text=line, detail=str(error))


def _at(path: str, problem: Message) -> Message:
    return message("at", path=path, problem=problem)


def _fail(path: str, problem: Message) -> NoReturn:
    raise SeasonError(_at(path, problem))


class _TimeProblem(ValueError):
    """A time that is not "h:mm:ss" or "m:ss", or is 0."""

    def __init__(self, text: Message) -> None:
        super().__init__(render(text, Language.ENGLISH))
        self.text = text
