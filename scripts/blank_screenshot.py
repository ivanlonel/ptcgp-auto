"""
Blank a screenshot but for the signs the bot reads on it, so that it can be a test screen.

A whole screenshot shows player names, support IDs and friend codes. Usage::

    uv run python scripts/blank_screenshot.py SCREENSHOT TEST_SCREEN [LANGUAGE]
"""

import sys
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from ptcgp_auto.screen import COUNTERS, HEALTH_BARS, Reader, Sign, decode, encode

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from ptcgp_auto.screen import Picture, Seen


def areas(seen: Seen, pictures: Mapping[Sign, Picture]) -> Iterator[tuple[slice, slice]]:
    """
    Say what the bot reads on a screen.

    :param seen: What it sees there.
    :param pictures: The picture of each sign.
    :yield: The rows and columns of each part. Of a sign that scrolls only the spots where it is:
        the names of the player's decks are beside them.
    """
    for sign in seen.signs.keys() - seen.places.keys():
        yield pictures[sign].area
    for sign, points in seen.places.items():
        height, width = pictures[sign].image.shape[:2]
        for x, y in points:
            top, left = y - height // 2, x - width // 2
            yield np.s_[top : top + height, left : left + width]
    for x, y in seen.decks.values():
        yield np.s_[y - 50 : y + 50, x - 70 : x + 70]
    if Sign.CLOCK in seen.signs:
        yield from HEALTH_BARS
    if Sign.RANDOMS in seen.signs or Sign.STEPS in seen.signs:
        yield COUNTERS


def blank(source: str, target: str, language: str = "pt-BR") -> None:
    """
    Blank a screenshot.

    :param source: The screenshot.
    :param target: Where to write what is left of it.
    :param language: The game's language.
    """
    reader = Reader(language)
    screen = decode(Path(source).read_bytes())
    seen = reader.read(screen)
    if not (signs := seen.signs):
        sys.exit(f"{source} shows no sign the bot knows")
    blanked = np.zeros_like(screen)
    for area in areas(seen, reader.pictures):
        blanked[area] = screen[area]
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    Path(target).write_bytes(encode(blanked))
    print(f"{target}: {', '.join(sorted(signs))}")


if __name__ == "__main__":
    blank(*sys.argv[1:])
