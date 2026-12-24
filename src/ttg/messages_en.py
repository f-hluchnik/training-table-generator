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
    "advanced_unused": (
        "the advanced level changes this plan only with a marathon or {runs} or more runs a week "
        "(runs_per_week): the plan is the intermediate one"
    ),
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
