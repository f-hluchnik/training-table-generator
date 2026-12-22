"""Every word the sheet itself prints, in each language (D-093). Pure data (D-013).

The core keeps English identifiers (`build`, `taper`, `ER`); only what a runner reads comes from here.
The rule texts keep their sources: D-008, TRAINING_MODEL.md §8 and the decisions cited beside them.
"""

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final


class Language(StrEnum):
    ENGLISH = "en"
    CZECH = "cs"


@dataclass(frozen=True)
class Texts:
    """The sheet's words in one language."""

    title: str
    maintenance_title: str
    months: tuple[str, ...]  # jan … dec
    weekdays: tuple[str, ...]  # monday first
    note_header: str
    weeks_prefix: str  # `wk 1–10`
    # D-026: the phase band's word, by kind or race type; D-044: its short form for a band too short to
    # show the word (a one-week recovery). Race types by distance, not `mar.`, which would read as March.
    phase_labels: dict[str, str]
    phase_short_labels: dict[str, str]
    # The pace legend, in print order, labelled as in the reference.
    easy: str
    hard: str
    comfortably_hard: str
    strides: str
    hills: str
    jog: str  # `+ 90″ jog` after an interval or threshold pace
    # A beginner's legend (D-054): without a race result no pace, the talk test [source 46]; strides in
    # a full easy run; hills strong, not hard, walking down allowed [source 40].
    conversational: str
    beginner_strides_run: str
    beginner_hills: str
    fartlek: str
    beginner_long_run: str
    race: str
    goal: str  # a distance by a date, not an event (D-054)
    hilly: str  # in the footer's race list, so the hill repeats of its block make sense (D-041)
    taper_note: str  # the last column shows a word instead of the km in these weeks, as in the reference
    race_note: str
    recovery_note: str
    success: str  # D-006, printed in the footer only (D-045); `{share}` is the percentage
    maintenance_success: str  # no target to hit (D-078)
    # D-008, TRAINING_MODEL.md §8: the standard order in which sessions are dropped.
    default_rules: tuple[str, ...]
    # D-054: a beginner's sheet encourages; it gives no warnings (owner, S11). Run/walk: Galloway
    # [source 40]; until a run needs no walking, the walk breaks are the interval work, as in Couch to 5K
    # [source 33]; easy by the talk test [source 46]; the long run is kept first [default, coach S11].
    beginner_rules: tuple[str, ...]
    # D-078: the note a maintenance plan carries, and its rules [owner]: take it lightly, other things
    # first. Keeping the faster run matters most for keeping fit [source 50].
    maintenance_note: str
    maintenance_rules: tuple[str, ...]  # the note first
    beginner_maintenance_rules: tuple[str, ...]  # the note first
    goal_pace_rule: str  # [default, D-083] a goal time's later paces are not yet earned
    hilly_rule: str  # [default, coach S13] added to the default rules, of either level (D-061)


_ENGLISH_MAINTENANCE_NOTE = (
    "Maintenance plan, no race to train for: take it lightly. If you would rather do something else, "
    "do that, and skip or swap runs without guilt."
)
_CZECH_MAINTENANCE_NOTE = (
    "Udržovací plán, žádný závod, na který se připravujete: berte ho s lehkostí. Pokud byste raději dělali "
    "něco jiného, dělejte to a běhy vynechte nebo vyměňte bez výčitek."
)

ENGLISH: Final = Texts(
    title="training plan",
    maintenance_title="maintenance plan",
    months=("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"),
    weekdays=("mon", "tue", "wed", "thu", "fri", "sat", "sun"),
    note_header="note",
    weeks_prefix="wk",
    phase_labels={
        "base": "base",
        "build": "build",
        "specific": "specific",
        "taper": "taper",
        "recovery": "recovery",
        "maintain": "maintain",
        "10 km": "10 km",
        "half": "half",
        "marathon": "marathon",
        "ultra": "ultra",
    },
    phase_short_labels={
        "base": "base",
        "build": "bld.",
        "specific": "spec.",
        "taper": "tap.",
        "recovery": "rec.",
        "maintain": "mnt.",
        "10 km": "10k",
        "half": "half",
        "marathon": "42k",
        "ultra": "ult.",
    },
    easy="easy",
    hard="hard",
    comfortably_hard="comfortably hard",
    strides="fast, relaxed strides",
    hills="hard uphill effort, jog down",
    jog="jog",
    conversational="conversational",
    beginner_strides_run="easy run",
    beginner_hills="strong uphill effort, walk or jog down",
    fartlek="comfortably hard, then walk or jog as long",
    beginner_long_run="easy, walk breaks fine",
    race="RACE",
    goal="GOAL",
    hilly="hilly",
    taper_note="taper",
    race_note="race",
    recovery_note="recovery",
    success="A week counts as fully done at {share} % of its planned km.",
    maintenance_success="Any week with some running in it counts.",
    default_rules=(
        "Short on time: drop an easy run → intensity → long run.",
        "Tired or ill: drop intensity first.",
        # [coach, owner S9] Notes, not numbers on the sheet (D-050). The easy runs are the base: how they
        # are split, or a little more, matters less than running them week after week (owner, S12; D-058).
        "Easy runs are the base: split them as you like, or run a little more if it stays truly easy "
        "(not in the taper). Consistency counts most.",
        "Re-check paces after A races and every 2–3 months: easy by heart rate, T and MP by a race or test.",
    ),
    beginner_rules=(
        "Can't run the whole way yet? Run and walk, and cover the distance: walk breaks are part of the plan.",
        "F and H go inside a run. Start them once you can run it without walking; until then, your walk "
        "breaks are the intervals.",
        "Easy means you can talk in full sentences. Slower is always fine.",
        "Short on time: skip an easy run and keep the long run. Tired or sore: rest, it is part of training.",
    ),
    maintenance_note=_ENGLISH_MAINTENANCE_NOTE,
    maintenance_rules=(
        _ENGLISH_MAINTENANCE_NOTE,
        "Short on time: keep the faster run and the long run; the easy runs go first.",
        "Tired or ill: rest, or just run easy.",
        "Easy means you can talk in full sentences.",
    ),
    beginner_maintenance_rules=(
        _ENGLISH_MAINTENANCE_NOTE,
        "Can't run the whole way? Run and walk: walk breaks are part of the plan.",
        "F and H go inside a run, once you can run it without walking.",
        "Easy means you can talk in full sentences. Slower is always fine.",
    ),
    goal_pace_rule="Goal paces assume you improve: if a session feels too hard, stay with the previous paces.",
    hilly_rule="Hilly race: keep the H runs, and take long runs over rolling terrain to get used to up and down.",
)

CZECH: Final = Texts(
    title="tréninkový plán",
    maintenance_title="udržovací plán",
    months=("led", "úno", "bře", "dub", "kvě", "čvn", "čvc", "srp", "zář", "říj", "lis", "pro"),
    weekdays=("po", "út", "st", "čt", "pá", "so", "ne"),
    note_header="pozn.",
    weeks_prefix="týd.",
    phase_labels={
        "base": "základ",
        "build": "stavba",
        "specific": "specifická",
        "taper": "vyladění",
        "recovery": "zotavení",
        "maintain": "udržování",
        "10 km": "10 km",
        "half": "půlmaraton",
        "marathon": "maraton",
        "ultra": "ultra",
    },
    phase_short_labels={
        "base": "zák.",
        "build": "stav.",
        "specific": "spec.",
        "taper": "vyl.",
        "recovery": "zot.",
        "maintain": "udr.",
        "10 km": "10k",
        "half": "půl",
        "marathon": "42k",
        "ultra": "ult.",
    },
    easy="lehce",
    hard="těžce",
    comfortably_hard="středně těžce",
    strides="rychlé, uvolněné rovinky",
    hills="těžké stoupání, dolů klus",
    jog="klus",
    conversational="při řeči",
    beginner_strides_run="lehký běh",
    beginner_hills="silné stoupání, dolů chůze nebo klus",
    fartlek="středně těžce, pak stejně dlouho chůze nebo klus",
    beginner_long_run="lehce, přestávky na chůzi v pořádku",
    race="ZÁVOD",
    goal="CÍL",
    hilly="kopcovitý",
    taper_note="vyladění",
    race_note="závod",
    recovery_note="zotavení",
    success="Týden se počítá jako splněný při {share} % plánovaných km.",
    maintenance_success="Počítá se každý týden, ve kterém se běhalo.",
    default_rules=(
        "Málo času: vynechte lehký běh → trénink intenzity → dlouhý běh.",
        "Únava nebo nemoc: nejdřív vynechte intenzitu.",
        "Lehké běhy jsou základ: rozdělte si je, jak chcete, nebo přidejte trochu víc, pokud zůstanou opravdu "
        "lehké (ne při vyladění). Nejvíc záleží na pravidelnosti.",
        "Tempa si ověřte po závodech A a každé 2–3 měsíce: lehké podle tepu, T a MP závodem nebo testem.",
    ),
    beginner_rules=(
        "Zatím nezvládnete uběhnout celou vzdálenost? Střídejte běh a chůzi a vzdálenost pokryjte: chůze je "
        "součást plánu.",
        "F a H patří dovnitř běhu. Začněte s nimi, až poběžíte bez chůze; do té doby jsou intervaly vaše "
        "přestávky na chůzi.",
        "Lehce znamená, že můžete mluvit v celých větách. Pomaleji je vždy v pořádku.",
        "Málo času: vynechte lehký běh a dlouhý ponechte. Únava nebo bolest: odpočiňte si, patří to k tréninku.",
    ),
    maintenance_note=_CZECH_MAINTENANCE_NOTE,
    maintenance_rules=(
        _CZECH_MAINTENANCE_NOTE,
        "Málo času: ponechte rychlejší běh a dlouhý běh; lehké běhy vypadnou první.",
        "Únava nebo nemoc: odpočiňte si, nebo jen běžte lehce.",
        "Lehce znamená, že můžete mluvit v celých větách.",
    ),
    beginner_maintenance_rules=(
        _CZECH_MAINTENANCE_NOTE,
        "Nezvládnete celou vzdálenost? Střídejte běh a chůzi: chůze je součást plánu.",
        "F a H patří dovnitř běhu, až poběžíte bez chůze.",
        "Lehce znamená, že můžete mluvit v celých větách. Pomaleji je vždy v pořádku.",
    ),
    goal_pace_rule=(
        "Cílová tempa počítají s vaším zlepšováním: pokud je trénink příliš těžký, zůstaňte u předchozích temp."
    ),
    hilly_rule=(
        "Kopcovitý závod: nevynechávejte H běhy a dlouhé běhy zařaďte do zvlněného terénu, "
        "ať si zvyknete na kopce nahoru i dolů."
    ),
)

TEXTS = MappingProxyType({Language.ENGLISH: ENGLISH, Language.CZECH: CZECH})
