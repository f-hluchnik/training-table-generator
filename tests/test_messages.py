"""The message catalogues (D-093): both languages say the same things with the same values."""

import json
import re
from pathlib import Path
from string import Formatter

import pytest

from ttg import web
from ttg.cli import main
from ttg.expand import expand
from ttg.export import export
from ttg.messages import CATALOGUES, Message, message, render
from ttg.model import SeasonError
from ttg.spec import parse_season_text, peek_language
from ttg.texts import Language

from support import TODAY

SOURCE = Path(__file__).parent.parent / "src" / "ttg"
ENGLISH, CZECH = (CATALOGUES[language] for language in (Language.ENGLISH, Language.CZECH))


def placeholders(template):
    """The names a template (or each form of a counted one) fills in."""
    forms = [template] if isinstance(template, str) else list(template)
    return [{name for _, name, _, _ in Formatter().parse(form) if name} for form in forms]


def test_both_languages_have_the_same_keys():
    assert set(ENGLISH) == set(CZECH)


@pytest.mark.parametrize("key", sorted(ENGLISH))
def test_a_message_has_the_same_placeholders_in_both_languages(key):
    english, czech = placeholders(ENGLISH[key]), placeholders(CZECH[key])
    assert english == czech
    assert all(names == english[0] for names in english)  # the forms of a counted noun agree


def test_a_counted_noun_has_three_forms_in_both_languages():
    counted = [key for key, template in ENGLISH.items() if not isinstance(template, str)]
    assert counted
    assert all(len(ENGLISH[key]) == len(CZECH[key]) == 3 for key in counted)


def test_every_key_is_used_by_the_core():
    code = "".join(
        path.read_text(encoding="utf-8") for path in SOURCE.glob("*.py") if not path.name.startswith("messages")
    )
    used = set(re.findall(r'"([a-z_]+(?:\.[a-z_0-9 ]+)*)"', code))
    dynamic = {"racetype.": ("10 km", "half", "marathon", "ultra"), "block.": ("recovery", "specific", "taper")}
    unused = {
        key
        for key in ENGLISH
        if key not in used
        and not any(key.startswith(prefix) and key[len(prefix) :] in tail for prefix, tail in dynamic.items())
    }
    assert unused == set()


@pytest.mark.parametrize(
    ("count", "english", "czech"),
    [
        (1, "1 week", "1 týden"),
        (2, "2 weeks", "2 týdny"),
        (4, "4 weeks", "4 týdny"),
        (5, "5 weeks", "5 týdnů"),
        (12, "12 weeks", "12 týdnů"),
    ],
)
def test_counted_nouns_follow_the_plural_rule_of_the_language(count, english, czech):
    assert render(message("weeks", count=count), Language.ENGLISH) == english
    assert render(message("weeks", count=count), Language.CZECH) == czech


def test_a_message_can_hold_messages_and_a_czech_decimal_is_a_comma():
    inner = message("goal.not_faster.all")
    outer = message("goal.not_faster", race="Prague", what=inner)
    assert (
        render(outer, Language.ENGLISH)
        == 'the goal time for "Prague" is no faster than your current fitness: the paces stay'
    )
    too_fast = message(
        "goal.too_fast", race="R", points=1.5, weeks=message("weeks", count=8), min_weeks=message("weeks", count=6)
    )
    assert "1.5 VDOT" in render(too_fast, Language.ENGLISH)
    assert "1,5 bodu VDOT" in render(too_fast, Language.CZECH)


def test_a_message_is_hashable():
    assert len({message("weeks", count=1), message("weeks", count=1)}) == 1
    assert isinstance(message("weeks", count=1), Message)


SEASON = """
[[race]]
name = "Prague"
date = 2027-05-02
distance_km = 42.195
[paces]
race_result = { distance_km = 10, time = "55:00" }
[load]
easy_run_km = 8
long_run_km = 12
runs_per_week = 3
"""


def warnings_in(language):
    text = SEASON + f'\n[sheet]\nlanguage = "{language}"\n'
    return export(expand(parse_season_text(text), TODAY))["warnings"]


def test_the_warnings_of_a_czech_plan_are_czech_and_those_of_an_english_plan_unchanged():
    english, czech = warnings_in("en"), warnings_in("cs")
    assert english
    assert [(w["code"], w["week"]) for w in english] == [(w["code"], w["week"]) for w in czech]
    assert [w["message"] for w in english] != [w["message"] for w in czech]
    assert all("{" not in w["message"] for w in czech)
    assert any("týd" in w["message"] or "km" in w["message"] for w in czech)


# --- errors (D-093, part 3) ----------------------------------------------------


def error_in(language, text):
    with pytest.raises(SeasonError) as raised:
        parse_season_text(text)
    return raised.value.in_language(language)


CS_SHEET = '\n[sheet]\nlanguage = "cs"\n'


def test_an_error_is_english_by_default_and_czech_in_a_czech_sheet():
    broken = SEASON.replace("2027-05-02", '"May"')
    assert error_in(Language.ENGLISH, broken).startswith("race[1].date: expected a date like 2026-05-04")
    assert str(SeasonError(message("error.missing"))) == "missing (required)"
    czech = error_in(Language.CZECH, SEASON.replace('name = "Prague"\n', "") + CS_SHEET)
    assert czech == "race[1].name: chybí (povinné)"


@pytest.mark.parametrize(
    ("change", "czech"),
    [
        (("easy_run_km = 8", "easy_run_km = 0"), "musí být alespoň"),
        (("distance_km = 10", "distance_km = -1"), "musí být větší než 0"),
        (("runs_per_week = 3", "runs_per_week = 3\nbogus = 1"), "neznámé pole"),
        (('"55:00"', '"abc"'), "očekává se čas ve tvaru"),
        (("runs_per_week = 3", 'runs_per_week = "x"'), "očekává se celé číslo"),
    ],
)
def test_the_usual_mistakes_are_explained_in_czech(change, czech):
    text = SEASON.replace(*change) + CS_SHEET
    assert czech in error_in(Language.CZECH, text)


def test_an_unreadable_file_is_reported_in_english_and_a_toml_error_names_the_line_in_czech():
    assert peek_language("[[[") is Language.ENGLISH
    assert peek_language(SEASON + CS_SHEET) is Language.CZECH
    assert peek_language(SEASON) is Language.ENGLISH
    with pytest.raises(SeasonError) as raised:
        parse_season_text(SEASON + CS_SHEET + "oops = \n")
    assert raised.value.in_language(Language.CZECH).startswith("řádek ")


def test_the_page_reports_an_error_in_the_language_of_the_form_and_of_a_pasted_file():
    form = json.dumps({"sheet": {"language": "cs"}, "load": {"level": "intermediate"}})
    assert "alespoň jeden" in json.loads(web.generate_json(form, "2026-12-03"))["error"]
    english = json.dumps({"load": {"level": "intermediate"}})
    assert "at least one" in json.loads(web.generate_json(english, "2026-12-03"))["error"]
    pasted = SEASON.replace('name = "Prague"\n', "") + CS_SHEET
    assert "chybí" in json.loads(web.generate_text_json(pasted, "2026-12-03"))["error"]


def test_the_command_line_reports_an_error_in_the_language_of_the_file(tmp_path, capsys):
    season = tmp_path / "season.toml"
    season.write_text(SEASON.replace('name = "Prague"\n', "") + CS_SHEET, encoding="utf-8")
    assert main(["build", str(season)]) == 1
    assert "chybí (povinné)" in capsys.readouterr().err
