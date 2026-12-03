"""Snapshots of the plan.json of the reference seasons (D-020) and of the five runner profiles
in fixtures/profiles/ (D-059–D-067), one per level.

`plan-2026.json` is the golden season's output (its differences from the reference sheet are
in tests/test_golden_2026.py). `plan-test-2027.json` freezes the defaults once the owner has
reviewed them. The profiles are generated as on 3 Dec 2026, since they give no start date.
After an intended change, regenerate them and review the diff:

    TTG_UPDATE_SNAPSHOTS=1 pytest tests/test_snapshots.py
"""

import json
import os
from datetime import date
from pathlib import Path

import pytest

from ttg.expand import expand
from ttg.export import export
from ttg.spec import load_season

from support import FIXTURES, SEASONS, TODAY

SNAPSHOTS = {"2026.toml": "plan-2026.json", "test-2027.toml": "plan-test-2027.json"}
PROFILES = ("advanced", "intermediate", "beginner_half", "beginner", "total_beginner")
PROFILE_TODAY = date(2026, 12, 3)
UPDATE = os.environ.get("TTG_UPDATE_SNAPSHOTS") == "1"


def generate(path: Path, today: date) -> dict:
    return export(expand(load_season(path), today))


def assert_matches(document: dict, snapshot: Path) -> None:
    if UPDATE:
        snapshot.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert document == json.loads(snapshot.read_text(encoding="utf-8"))


@pytest.mark.parametrize(("season_file", "snapshot"), SNAPSHOTS.items())
def test_season_matches_its_snapshot(season_file, snapshot):
    assert_matches(generate(SEASONS / season_file, TODAY), FIXTURES / snapshot)


@pytest.mark.parametrize("profile", PROFILES)
def test_profile_matches_its_snapshot(profile):
    folder = FIXTURES / "profiles"
    assert_matches(generate(folder / f"{profile}.toml", PROFILE_TODAY), folder / f"{profile}.json")
