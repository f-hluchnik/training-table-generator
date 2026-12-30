"""The English messages (D-093). Keys and placeholders are the contract; messages_cs.py has the same."""

from collections.abc import Mapping

ENGLISH_MESSAGES: Mapping[str, str | tuple[str, str, str]] = {
    # counted nouns
    "weeks": ("{count} week", "{count} weeks", "{count} weeks"),
    # words
    "direction.faster": "faster",
    "direction.slower": "slower",
    "racetype.10 km": "10 km",
    "racetype.half": "half",
    "racetype.marathon": "marathon",
    "racetype.ultra": "ultra",
    "block.recovery": "recovery",
    "block.specific": "specific block",
    "block.taper": "taper",
    # checks
    "advice.plan": "{count} of {total} weeks have {problem}: {remedy}",
    "advice.problem.long_run_share": "a long run over half the week",
    "advice.problem.quality_longer": "a quality run longer than the long run",
    "advice.remedy.more_runs": "consider {runs} runs a week instead of {current} (runs_per_week = {runs})",
    "advice.remedy.longer_easy": "consider longer easy runs (easy_run_km)",
    "advice.remedy.start_higher": "consider a higher starting easy_run_km or long_run_km",
    "ramp": "easy runs and long run: {after} km, {change} on week {previous}'s {before} km (more than {limit})",
    "long_run_share": "the long run is {share} of the week's {week_km} km (more than {limit}){advice}",
    "long_run_share.advice.at_cap": " — the easy runs are already {cap} km or longer: {remedy}",
    "long_run_share.advice.extend": " — consider extending easy runs by 1–2 km if schedule allows to balance load",
    "long_run_share.advice.grow": " — consider letting the easy runs grow (grow_easy_runs = true)",
    "long_run_above_cap": 'the long run of {km} km is above the {cap} km cap for "{race}" ({type})',
    "quality_longer": (
        "the quality run, about {quality_km} km with warm-up and cool-down, is longer than the {long_km} km long run"
    ),
    "below_starting_level": (
        'a first long run of {km} km is short for "{race}" ({type}): plans usually start from about {start_km} km; '
        "the beginner mode (beginner = true in [load]) builds up more gently"
    ),
    "marathon_base": (
        "your biggest week is {km} km. A first marathon goes best from about {base_km} km a week: a half marathon "
        "on the way, or a later date, gives your legs time to get there. Walk breaks in the race are fine."
    ),
    "long_easy_runs": "from week {week} the easy runs are each longer than {cap} km: {remedy}",
    "threshold_volume": "{minutes:.0f}′ at threshold in one session (more than {limit}′)",
    "interval_volume": (
        "{km} km at interval pace in one session (at most {limit}: the lesser of {max_km} km and {share} "
        "of the week's {week_km} km)"
    ),
    "hill.reps": "reps of {minutes:.0f}′ (at most {limit}′)",
    "hill.total": "{minutes:.0f}′ in all (at most {limit}′)",
    "hill.one": "hill repeats: {what}",
    "hill.both": "hill repeats: {reps} and {total}",
    "pace_consistency": (
        "threshold pace {pace} is {deviation:.1f} s/km {direction} than {derived}, derived from the race result "
        "(more than {limit})"
    ),
    "short_ultra_long_run": (
        'the longest run before "{race}" is {peak_km} km (less than {minimum_km} km): '
        "the plan builds up gradually and will not jump further"
    ),
    "intervals_after_ultra": 'intervals {weeks} or less after "{race}": run easy, strides or threshold first',
    "fast_manual_mp": (
        "marathon pace {pace} is {lead:.0f} s/km faster than {derived}, what your race result suggests, and is used "
        "from the first week: if it is a pace to work towards, remove mp and give the race a goal_time"
    ),
    # errors in the season file or the form (D-093, part 3)
    "at": "{path}: {problem}",
    "error.not_utf8": "not a UTF-8 text file ({reason} at byte {byte})",
    "error.toml": "invalid TOML: {detail}",
    "error.toml.line": 'line {line} "{text}": invalid TOML: {detail}',
    "error.weeks_and_start": "give either start or weeks, not both",
    "error.maintenance_race": "a maintenance plan has no race: remove [[race]], or maintenance from [load]",
    "error.race_required": "at least one [[race]] is required",
    "error.end_before_date": "{end} is before the race date {date}",
    "error.c_race_blocks": "a C race has no taper, specific or recovery block (D-017)",
    "error.goal.beginner": "the beginner plan has no paces to move towards a goal",
    "error.goal.c_race": "give it to an A or B race, not a C race",
    "error.goal.ultra": "a goal time needs a race up to a marathon: there is no pace to derive for an ultra",
    "error.name_used": '"{name}" is used by another race',
    "error.start_after_race": '{start} is after the race "{name}" on {last_day}',
    "error.advanced_conflict": "goes with neither beginner nor maintenance",
    "error.missing": "missing (required)",
    "error.week_number": "expected a week number (1, 2, ...)",
    "error.reps_missing": "missing (required for type {type})",
    "error.minutes_or_km": "give exactly one of minutes or km for type {type}",
    "error.takes_no": 'type "{type}" takes no {key}',
    "error.unknown_field": "unknown field",
    "error.at_least": "must be at least {minimum}, got {value}",
    "error.at_most": "must be at most {maximum}, got {value}",
    "error.positive": "must be greater than 0, got {value}",
    "error.expected": "expected {expected}, got {shown}",
    "expected.integer": "a whole number",
    "expected.number": "a number",
    "expected.date": "a date like 2026-05-04 (without quotes)",
    "expected.date_text": "a date like 2026-05-04",
    "expected.bool": "true or false (without quotes)",
    "expected.table": "a table",
    "expected.text": "non-empty text in quotes",
    "expected.texts": 'a list of texts, e.g. ["…", "…"]',
    "expected.tables": "[[{key}]] tables",
    "error.one_of": 'expected one of {allowed}, got "{text}"',
    "error.pace_format": 'expected a pace like "4:58" (minutes:seconds per km), got "{text}"',
    "error.pace_zero": "a pace must be greater than 0:00",
    "error.time_format": 'expected a time like "3:30:02" or "42:15", got "{text}"',
    "error.time_zero": "a time must be greater than 0:00",
    "error.late.weeks": '{weeks} start on {monday}, after the race "{name}" on {last_day}',
    "error.late.start": 'the plan starts on {monday}, after the race "{name}" on {last_day}',
    "error.late.none": 'without start or weeks the plan starts on {monday}, after the race "{name}" on {last_day}',
    "error.past_end": "the plan has only {weeks}",
    "cell.quality": "quality run",
    "cell.long": "long run",
    "error.race_override": 'the {cell} of week {week} is the race "{name}", which cannot be overridden',
    "error.too_long": (
        "the plan would be {weeks} long; this page makes plans of up to {max} (the command-line tool has no limit)"
    ),
    "error.overridden_twice": "week {week} is overridden twice",
    # layout and races
    "races_same_week": '"{earlier}" and "{race}" are in the same week: one race week, no recovery after "{earlier}"',
    "shortened": '"{owner}": {block} shortened from {wanted} to {fitted} ({reason})',
    "shortened.plan_starts_late": "the plan starts too late",
    "shortened.races_close": '"{previous}" and "{race}" are too close',
    "c_races_same_week": '"{first}" and "{second}" are in the same week: only "{first}" is on the sheet',
    "c_race_in_recovery": (
        '"{race}" falls in the recovery after "{after}": racing returns sooner than the recovery block allows'
    ),
    # goal times
    "goal.not_faster": 'the goal time for "{race}" is no faster than {what}',
    "goal.not_faster.all": "your current fitness: the paces stay",
    "goal.not_faster.some": "your current {paces} pace: it stays",
    "goal.too_fast": (
        'the goal time for "{race}" needs {points:.1f} VDOT points more than your current fitness in {weeks} '
        "(we expect at most one every {min_weeks})"
    ),
    "goal.not_used": (
        'the goal time for "{race}" differs from your current paces, but progress is off: the paces stay as they are'
    ),
}
