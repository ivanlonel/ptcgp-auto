"""
Blank a screenshot but for the signs the bot reads on it, so that it can be a test screen.

A whole screenshot shows player names, support IDs and friend codes. Usage::

    uv run python scripts/blank_screenshot.py SCREENSHOT TEST_SCREEN [LANGUAGE]
"""

import sys
from pathlib import Path

import numpy as np

from ptcgp_auto.screen import HEALTH_BARS, Reader, Sign, decode, encode


def blank(source: str, target: str, language: str = "pt-BR") -> None:
    """
    Blank a screenshot.

    :param source: The screenshot.
    :param target: Where to write what is left of it.
    :param language: The game's language.
    """
    reader = Reader(language)
    screen = decode(Path(source).read_bytes())
    if not (signs := reader.read(screen).signs):
        sys.exit(f"{source} shows no sign the bot knows")
    areas = [reader.pictures[sign].area for sign in signs]
    if Sign.CLOCK in signs:
        areas.extend(HEALTH_BARS)
    blanked = np.zeros_like(screen)
    for area in areas:
        blanked[area] = screen[area]
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    Path(target).write_bytes(encode(blanked))
    print(f"{target}: {', '.join(sorted(signs))}")


if __name__ == "__main__":
    blank(*sys.argv[1:])
