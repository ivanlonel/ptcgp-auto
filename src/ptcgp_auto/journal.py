"""Keep what the bot has seen: a log of the matches, and pictures of the problems."""

import json
from typing import TYPE_CHECKING, Final

from ptcgp_auto.screen import encode

if TYPE_CHECKING:
    from datetime import datetime
    from pathlib import Path

    from ptcgp_auto.bot import Match
    from ptcgp_auto.screen import Image
    from ptcgp_auto.step_up import Battle

__all__ = ["keep_screen", "log_match"]

PICTURES: Final = 50
"""How many pictures of problems to keep."""


def log_match(folder: Path, time: datetime, instance: str, match: Match | Battle) -> None:
    """
    Add a match or a solo battle to the log, ``matches.jsonl``: a line of JSON for each.

    :param folder: Where the log is.
    :param time: When it was over.
    :param instance: Where it was played.
    :param match: The match or the battle.
    """
    folder.mkdir(parents=True, exist_ok=True)
    entry = {"time": time.isoformat(timespec="seconds"), "instance": instance}
    line = json.dumps(entry | match.model_dump(mode="json"), ensure_ascii=False)
    with (folder / "matches.jsonl").open("a", encoding="utf-8") as log:
        log.write(f"{line}\n")


def keep_screen(folder: Path, time: datetime, reason: str, screen: Image) -> None:
    """
    Keep a picture of a problem, below ``problems``, and only the last ones.

    :param folder: Where the folder of the pictures is.
    :param time: When it happened.
    :param reason: What was wrong.
    :param screen: What was on the screen.
    """
    problems = folder / "problems"
    problems.mkdir(parents=True, exist_ok=True)
    (problems / f"{time:%Y-%m-%d %H.%M.%S} {reason}.png").write_bytes(encode(screen))
    for old in sorted(problems.glob("*.png"))[:-PICTURES]:
        old.unlink(missing_ok=True)  # another instance's bot may do the same just now
