"""The Czech messages (D-093): same keys and placeholders as messages_en.py, which a test checks.

Terms are the owner-approved ones (lehký běh, trénink intenzity, trénink prahové hodnoty, vyladění, zotavení,
blok zaměřený na závod). The numbers stand where the sentence puts a noun that would change its form, so no
sentence needs a declension.
"""

from collections.abc import Mapping

CZECH_MESSAGES: Mapping[str, str | tuple[str, str, str]] = {
    "weeks": ("{count} týden", "{count} týdny", "{count} týdnů"),
    "direction.faster": "rychlejší",
    "direction.slower": "pomalejší",
    "racetype.10 km": "10 km",
    "racetype.half": "půlmaraton",
    "racetype.marathon": "maraton",
    "racetype.ultra": "ultra",
    "block.recovery": "zotavení",
    "block.specific": "blok zaměřený na závod",
    "block.taper": "vyladění",
    "advice.plan": "{count} z {total} týdnů má {problem}: {remedy}",
    "advice.problem.long_run_share": "dlouhý běh přes polovinu týdne",
    "advice.problem.quality_longer": "trénink intenzity delší než dlouhý běh",
    "advice.remedy.more_runs": "zvažte zvýšení počtu běhů týdně z {current} na {runs} (runs_per_week = {runs})",
    "advice.remedy.longer_easy": "zvažte delší lehké běhy (easy_run_km)",
    "advice.remedy.start_higher": "zvažte vyšší počáteční easy_run_km nebo long_run_km",
    "ramp": "lehké běhy a dlouhý běh: {after} km, {change} oproti {before} km v týdnu {previous} (více než {limit})",
    "long_run_share": "dlouhý běh tvoří {share} z {week_km} km týdne (více než {limit}){advice}",
    "long_run_share.advice.at_cap": " — lehké běhy mají už {cap} km nebo víc: {remedy}",
    "long_run_share.advice.extend": (
        " — zvažte prodloužení lehkých běhů o 1–2 km, pokud to rozvrh dovolí, aby se zátěž vyrovnala"
    ),
    "long_run_share.advice.grow": " — zvažte, zda nenechat lehké běhy růst (grow_easy_runs = true)",
    "long_run_above_cap": "dlouhý běh {km} km je nad limitem {cap} km pro „{race}“ ({type})",
    "quality_longer": (
        "trénink, asi {quality_km} km včetně rozcvičení a vyklusání, je delší než dlouhý běh ({long_km} km)"
    ),
    "below_starting_level": (
        "první dlouhý běh {km} km je krátký pro „{race}“ ({type}): plány obvykle začínají asi na {start_km} km; "
        "režim pro začátečníky (beginner = true v [load]) staví zátěž pozvolněji"
    ),
    "marathon_base": (
        "Váš největší týden má {km} km. První maraton jde nejlépe od zhruba {base_km} km týdně: půlmaraton "
        "cestou nebo pozdější termín dá nohám čas se k tomu dostat. Chůze v závodě je v pořádku."
    ),
    "long_easy_runs": "od týdne {week} je každý lehký běh delší než {cap} km: {remedy}",
    "threshold_volume": "{minutes:.0f}′ v tempu prahu v jednom tréninku (více než {limit}′)",
    "interval_volume": (
        "{km} km v tempu intervalů v jednom tréninku (nejvýš {limit}: menší z {max_km} km a {share} "
        "z {week_km} km týdne)"
    ),
    "hill.reps": "úseky po {minutes:.0f}′ (nejvýš {limit}′)",
    "hill.total": "{minutes:.0f}′ celkem (nejvýš {limit}′)",
    "hill.one": "opakování do kopce: {what}",
    "hill.both": "opakování do kopce: {reps} a {total}",
    "pace_consistency": (
        "tempo prahu {pace} je o {deviation:.1f} s/km {direction} než {derived}, odvozené z výsledku závodu "
        "(více než {limit})"
    ),
    "short_ultra_long_run": (
        "nejdelší běh před „{race}“ má {peak_km} km (méně než {minimum_km} km): "
        "plán se buduje postupně a dál už neskočí"
    ),
    "intervals_after_ultra": (
        "trénink intenzity příliš brzy po „{race}“ (odstup {weeks}): nejdřív lehký běh, rovinky nebo "
        "trénink prahové hodnoty"
    ),
    "fast_manual_mp": (
        "maratonské tempo {pace} je o {lead:.0f} s/km rychlejší než {derived}, což naznačuje váš výsledek závodu, "
        "a používá se od prvního týdne: pokud je to tempo, ke kterému se chcete dopracovat, odstraňte mp "
        "a závodu dejte goal_time"
    ),
    # chyby v souboru sezóny nebo formuláři (D-093, část 3)
    "at": "{path}: {problem}",
    "error.not_utf8": "není textový soubor v UTF-8 ({reason} na bajtu {byte})",
    "error.toml": "neplatný TOML: {detail}",
    "error.toml.line": "řádek {line} „{text}“: neplatný TOML: {detail}",
    "error.weeks_and_start": "zadejte buď start, nebo weeks, ne obojí",
    "error.maintenance_race": "udržovací plán nemá závod: odstraňte [[race]], nebo maintenance z [load]",
    "error.race_required": "je potřeba alespoň jeden [[race]]",
    "error.end_before_date": "{end} je před datem závodu {date}",
    "error.c_race_blocks": "závod C nemá vyladění, blok zaměřený na závod ani zotavení (D-017)",
    "error.goal.beginner": "plán pro začátečníky nemá tempa, která by se posouvala k cíli",
    "error.goal.c_race": "zadejte ho závodu A nebo B, ne C",
    "error.goal.ultra": "cílový čas vyžaduje závod nejvýše maratonský: pro ultra nelze tempo odvodit",
    "error.name_used": "„{name}“ používá jiný závod",
    "error.start_after_race": "{start} je po závodě „{name}“ dne {last_day}",
    "error.advanced_conflict": "nejde ani s beginner, ani s maintenance",
    "error.missing": "chybí (povinné)",
    "error.week_number": "očekává se číslo týdne (1, 2, ...)",
    "error.reps_missing": "chybí (povinné pro typ {type})",
    "error.minutes_or_km": "zadejte právě jedno z minutes nebo km pro typ {type}",
    "error.takes_no": "typ „{type}“ nebere {key}",
    "error.unknown_field": "neznámé pole",
    "error.at_least": "musí být alespoň {minimum}, nalezeno {value}",
    "error.at_most": "musí být nejvýše {maximum}, nalezeno {value}",
    "error.positive": "musí být větší než 0, nalezeno {value}",
    "error.expected": "očekává se {expected}, nalezeno {shown}",
    "expected.integer": "celé číslo",
    "expected.number": "číslo",
    "expected.date": "datum ve tvaru 2026-05-04 (bez uvozovek)",
    "expected.date_text": "datum ve tvaru 2026-05-04",
    "expected.bool": "true nebo false (bez uvozovek)",
    "expected.table": "tabulka",
    "expected.text": "neprázdný text v uvozovkách",
    "expected.texts": 'seznam textů, např. ["…", "…"]',
    "expected.tables": "tabulky [[{key}]]",
    "error.one_of": "očekává se jedna z hodnot {allowed}, nalezeno „{text}“",
    "error.pace_format": "očekává se tempo ve tvaru „4:58“ (minuty:sekundy na km), nalezeno „{text}“",
    "error.pace_zero": "tempo musí být větší než 0:00",
    "error.time_format": "očekává se čas ve tvaru „3:30:02“ nebo „42:15“, nalezeno „{text}“",
    "error.time_zero": "čas musí být větší než 0:00",
    "error.late.weeks": "{weeks} začíná {monday}, po závodě „{name}“ dne {last_day}",
    "error.late.start": "plán začíná {monday}, po závodě „{name}“ dne {last_day}",
    "error.late.none": "bez start a weeks plán začíná {monday}, po závodě „{name}“ dne {last_day}",
    "error.past_end": "plán má jen {weeks}",
    "cell.quality": "trénink intenzity",
    "cell.long": "dlouhý běh",
    "error.race_override": "{cell} v týdnu {week} je závod „{name}“, který nelze přepsat",
    "error.too_long": (
        "plán by měl {weeks}; tato stránka dělá plány nejvýše na {max} (příkazový řádek žádný limit nemá)"
    ),
    "error.overridden_twice": "týden {week} je přepsán dvakrát",
    "races_same_week": (
        "„{earlier}“ a „{race}“ jsou ve stejném týdnu: jeden závodní týden, po „{earlier}“ žádné zotavení"
    ),
    "shortened": "„{owner}“, {block}: zkráceno z {wanted} na {fitted} ({reason})",
    "shortened.plan_starts_late": "plán začíná příliš pozdě",
    "shortened.races_close": "„{previous}“ a „{race}“ jsou příliš blízko u sebe",
    "c_races_same_week": "„{first}“ a „{second}“ jsou ve stejném týdnu: na tabulce je jen „{first}“",
    "c_race_in_recovery": (
        "„{race}“ připadá na zotavení po „{after}“: závodění se vrací dřív, než blok zotavení dovoluje"
    ),
    "goal.not_faster": "cílový čas pro „{race}“ není rychlejší než {what}",
    "goal.not_faster.all": "vaše současná forma: tempa zůstávají",
    "goal.not_faster.some": "vaše současné tempo {paces}: zůstává",
    "goal.too_fast": (
        "cílový čas pro „{race}“ vyžaduje o {points:.1f} bodu VDOT víc než vaše současná forma za {weeks} "
        "(čekáme nejvýš jeden bod za {min_weeks})"
    ),
    "goal.not_used": (
        "cílový čas pro „{race}“ se liší od vašich současných temp, ale postup je vypnutý: tempa zůstávají, jak jsou"
    ),
}
