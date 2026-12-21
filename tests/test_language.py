"""`[sheet] language`: a Czech sheet carries Czech labels, months, rules and legend; English is the default (D-093)."""

import json
from dataclasses import fields

import pytest

from ttg.expand import expand
from ttg.export import export
from ttg.spec import load_season, parse_season_text
from ttg.texts import CZECH, ENGLISH, TEXTS, Language, Texts

from support import FIXTURES, TODAY

INTERMEDIATE = (FIXTURES / "profiles" / "intermediate.toml").read_text(encoding="utf-8")


def plan_in(language=None):
    text = INTERMEDIATE
    if language:
        text += f'\n[sheet]\nlanguage = "{language}"\n'
    return export(expand(parse_season_text(text), TODAY))


def test_the_default_language_is_english():
    plan = plan_in()
    assert plan["language"] == "en"
    assert plan["labels"]["weekdays"] == list(ENGLISH.weekdays)
    assert plan == plan_in("en")


def test_a_czech_sheet_has_czech_labels_months_and_rules():
    plan = plan_in("cs")
    assert plan["language"] == "cs"
    assert plan["labels"] == {"weekdays": list(CZECH.weekdays), "note": CZECH.note_header}
    assert plan["title"] == CZECH.title
    assert plan["footer"]["rules"][:2] == list(CZECH.default_rules[:2])
    assert {week["month"] for week in plan["weeks"] if week["month"]} <= set(CZECH.months)
    assert {week["phase_short"] for week in plan["weeks"]} <= set(CZECH.phase_short_labels.values())


def test_a_czech_sheet_keeps_the_plan_itself():
    english, czech = plan_in(), plan_in("cs")
    for week_en, week_cs in zip(english["weeks"], czech["weeks"], strict=True):
        assert week_en["planned_km"] == week_cs["planned_km"]
        assert week_en["phase"] == week_cs["phase"]


def test_an_unknown_language_is_an_error():
    with pytest.raises(Exception, match="language"):
        parse_season_text(INTERMEDIATE + '\n[sheet]\nlanguage = "de"\n')


@pytest.mark.parametrize("field", [field.name for field in fields(Texts)])
def test_every_text_is_filled_in_both_languages(field):
    for language in Language:
        assert getattr(TEXTS[language], field), (language, field)


def test_the_plan_is_json_serialisable():
    json.dumps(plan_in("cs"), ensure_ascii=False)
