"""The command line: ``ptcgp-auto``, or ``python -m ptcgp_auto``."""

import sys

from cyclopts import App

from ptcgp_auto import __version__

__all__ = ["main", "make_app"]


def make_app() -> App:
    """
    Build the command line.

    :return: The app; calling it runs the command its tokens name.
    """
    return App(
        name="ptcgp-auto",
        help="Play Pokémon TCG Pocket's online matches on BlueStacks by itself.",
        version=__version__,
    )


def main() -> None:
    """Run the command line on the process's arguments, and exit with its code."""
    make_app()(sys.argv[1:])
