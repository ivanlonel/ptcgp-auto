"""Tests for keeping a log of the matches, and pictures of the problems."""

import json
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Final

import numpy as np
from numpy.testing import assert_array_equal

from ptcgp_auto.bot import Match, Result
from ptcgp_auto.journal import keep_screen, log_match
from ptcgp_auto.screen import decode

if TYPE_CHECKING:
    from pathlib import Path

NOON: Final = datetime(2026, 12, 22, 12, 0, 5, 678, timezone(timedelta(hours=-3)))


def test_each_match_is_a_line_of_the_log(tmp_path: Path) -> None:
    """The user can read it, and a program can count how the wait pays off."""
    folder = tmp_path / "ptcgp-auto"
    won = Match(result=Result.WON, played_first=False, turn_zero=20.6, their_turn=14.4)

    log_match(folder, NOON, "Coleção", won)
    log_match(folder, NOON, "Coleção", Match(result=Result.UNKNOWN))

    text = (folder / "matches.jsonl").read_text(encoding="utf-8")
    assert '"Coleção"' in text
    assert [json.loads(line) for line in text.splitlines()] == [
        {
            "time": "2026-12-22T12:00:05-03:00",
            "instance": "Coleção",
            "result": "won",
            "played_first": False,
            "turn_zero": 20.6,
            "their_turn": 14.4,
            "waited": None,
            "really_playing": False,
            "surrendered": False,
        },
        {
            "time": "2026-12-22T12:00:05-03:00",
            "instance": "Coleção",
            "result": "unknown",
            "played_first": None,
            "turn_zero": None,
            "their_turn": None,
            "waited": None,
            "really_playing": False,
            "surrendered": False,
        },
    ]


def test_a_problem_leaves_a_picture(tmp_path: Path) -> None:
    """Its name says when it was and what was wrong."""
    folder = tmp_path / "João"
    picture = np.random.default_rng(0).integers(0, 256, (160, 90, 3), np.uint8)

    keep_screen(folder, NOON, "game closed", picture)

    (path,) = (folder / "problems").iterdir()
    assert path.name == "2026-12-22 12.00.05 game closed.png"
    assert_array_equal(decode(path.read_bytes()), picture)


def test_only_the_last_pictures_are_kept(tmp_path: Path) -> None:
    """A bot that runs for months must not fill the disk."""
    for minute in range(52):
        time = NOON + timedelta(minutes=minute)
        keep_screen(tmp_path, time, "game closed", np.zeros((16, 9, 3), np.uint8))

    names = sorted(path.name for path in (tmp_path / "problems").iterdir())
    assert len(names) == 50
    assert names[0] == "2026-12-22 12.02.05 game closed.png"
