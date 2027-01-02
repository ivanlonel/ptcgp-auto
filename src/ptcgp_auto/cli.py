"""The command line: ``ptcgp-auto``, or ``python -m ptcgp_auto``."""

import os
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from math import inf
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final

from cyclopts import App, Parameter
from cyclopts.validators import Number
from rich.console import Console

from ptcgp_auto import __version__
from ptcgp_auto.bluestacks import BlueStacks, SetupError
from ptcgp_auto.bot import Bot, Result
from ptcgp_auto.collect import Collector
from ptcgp_auto.journal import keep_screen, log_match
from ptcgp_auto.runner import play
from ptcgp_auto.screen import Reader
from ptcgp_auto.solo import RANDOM, STEP_UP, Solo

if TYPE_CHECKING:
    from collections.abc import Callable

    from ptcgp_auto.bot import Action, Match, Trouble
    from ptcgp_auto.screen import Image, Seen
    from ptcgp_auto.solo import Battle, Series

    type _Decide = Callable[[float, Seen | Trouble], Action | None]

__all__ = ["collect", "event", "main", "make_app", "random_battles", "step_up"]

Target = Annotated[int | None, Parameter(validator=Number(gte=1))]


class _Reporter:
    """Tells the user what happens, and keeps it."""

    def __init__(self, console: Console, instance: str, nouns: tuple[str, str] | None) -> None:
        """
        Start the clock.

        :param console: Where to tell it.
        :param instance: The name of the instance the bot plays on.
        :param nouns: What one thing it plays is called, and several, if it plays any.
        """
        self._console: Final = console
        self._instance: Final = instance
        self._nouns: Final = nouns
        self._folder: Final = Path(os.environ["LOCALAPPDATA"]) / "ptcgp-auto"
        self._results: Final[Counter[Result]] = Counter()
        self._start: Final = time.monotonic()

    def say(self, text: str, style: str = "") -> None:
        """
        Print a line, with the time.

        :param text: The line.
        :param style: Its colour.
        """
        self._console.print(f"{time.strftime('%H:%M:%S')}  {text}", style=style)

    def match(self, match: Match | Battle) -> None:
        """
        Tell how a match or a solo battle went.

        :param match: The match or the battle.
        """
        self._results[match.result] += 1
        line = f"#{self._results.total()} {match.result:<4}  {match.story}"
        self.say(line, "green" if match.result is Result.WON else "")
        self._keep(lambda time: log_match(self._folder, time, self._instance, match))

    def problem(self, text: str, screen: Image | None) -> None:
        """
        Tell what is wrong.

        :param text: What it is.
        :param screen: What was on the screen, if that is worth keeping.
        """
        self.say(text, "yellow")
        if screen is not None:
            self._keep(lambda time: keep_screen(self._folder, time, text, screen))

    def end(self) -> None:
        """Sum up what was played, and ring the terminal's bell."""
        if self._nouns is not None:
            matches = _count(self._results.total(), *self._nouns)
            counts = [(self._results[result], result) for result in Result]
            parts = [f"{number} {result}" for number, result in counts if number]
            results = f": {', '.join(parts)}" if parts else ""
            self.say(f"{matches} in {(time.monotonic() - self._start) / 60:.0f} min{results}")
        self._console.bell()

    def _keep(self, write: Callable[[datetime], None]) -> None:
        """
        Write something down, or tell why that can't be done. The bot goes on either way.

        :param write: Writes it, given the time.
        """
        try:
            write(datetime.now(UTC).astimezone())
        except OSError as error:
            self.say(f"can't write the log: {error}", "red")


def event(
    instance: str | None = None,
    /,
    *,
    wait: Annotated[int, Parameter(validator=Number(gte=0))] = 70,
    matches: Target = None,
    wins: Target = None,
    close: Annotated[bool, Parameter(negative=())] = False,
    resume_after: Target = None,
) -> int:
    """
    Play event matches until Ctrl+C, or until as many are played or won as asked for.

    :param instance: The BlueStacks instance to play on: its name, the last word of it, or any
        other part that fits no other instance. Not needed for the only one.
    :param wait: How long to wait for the opponent to give up once their first turn is over, in
        seconds.
    :param matches: Stop after this many matches.
    :param wins: Stop after this many wins.
    :param close: Then close the instance, too.
    :param resume_after: When another device logs in to the account, wait this many minutes, then
        take it back and go on. Otherwise the bot closes the instance and stops then.
    :return: The exit code: 1 when the user has to put something right, or another device has the
        account.
    """
    targets = [
        _count(target, *noun)
        for target, noun in ((wins, ("win", "wins")), (matches, ("match", "matches")))
        if target is not None
    ]
    until = f"stops at {' or '.join(targets)}" if targets else "until Ctrl+C"

    def start(reporter: _Reporter, delay: float | None) -> _Decide:
        return Bot(reporter.match, wait, matches or inf, wins or inf, resume_after=delay).step

    intro, nouns = f"event, waits {wait} s, {until}", ("match", "matches")
    return _play(instance, intro, nouns, start, close=close, resume_after=resume_after)


def step_up(
    instance: str | None = None,
    /,
    *,
    deck: Target = None,
    wins: Target = None,
    losses: Target = None,
    close: Annotated[bool, Parameter(negative=())] = False,
    resume_after: Target = None,
) -> int:
    """
    Win the solo step-up battles with the game's own auto-battle, one after another.

    :param instance: The BlueStacks instance to play on: its name, the last word of it, or any
        other part that fits no other instance. Not needed for the only one.
    :param deck: The number of your deck to play with. Otherwise it takes the ones the game
        recommends.
    :param wins: Stop after this many wins. Once all battles are won, it plays the last one again
        and again until then.
    :param losses: Stop after this many losses in a row. Otherwise it tries until it wins.
    :param close: Close the instance, too, once it stops.
    :param resume_after: When another device logs in to the account, wait this many minutes, then
        take it back and go on. Otherwise the bot closes the instance and stops then.
    :return: The exit code: 1 when the user has to put something right, or another device has the
        account.
    """
    return _play_solo(
        instance, STEP_UP, deck, wins, losses, close=close, resume_after=resume_after
    )


def random_battles(
    instance: str | None = None,
    /,
    *,
    deck: Target = None,
    wins: Target = None,
    losses: Target = None,
    close: Annotated[bool, Parameter(negative=())] = False,
    resume_after: Target = None,
) -> int:
    """
    Win all rewards of the solo random battles with the game's own auto-battle.

    :param instance: The BlueStacks instance to play on: its name, the last word of it, or any
        other part that fits no other instance. Not needed for the only one.
    :param deck: The number of your deck to play with. Otherwise it keeps the one the game offers,
        which is the last one that was played or chosen.
    :param wins: Stop after this many wins. Once all rewards are won, it plays the last level again
        and again until then, for events that pay for each win.
    :param losses: Stop after this many losses in a row. Otherwise it goes on: the points of lost
        battles count, too.
    :param close: Close the instance, too, once it stops.
    :param resume_after: When another device logs in to the account, wait this many minutes, then
        take it back and go on. Otherwise the bot closes the instance and stops then.
    :return: The exit code: 1 when the user has to put something right, or another device has the
        account.
    """
    return _play_solo(instance, RANDOM, deck, wins, losses, close=close, resume_after=resume_after)


def collect(
    instance: str | None = None,
    /,
    *,
    close: Annotated[bool, Parameter(negative=())] = False,
    resume_after: Target = None,
) -> int:
    """
    Take the rewards of all completed missions, then all gifts, and thank whoever sent cards.

    :param instance: The BlueStacks instance to collect on: its name, the last word of it, or any
        other part that fits no other instance. Not needed for the only one.
    :param close: Close the instance, too, once nothing is left to collect.
    :param resume_after: When another device logs in to the account, wait this many minutes, then
        take it back and go on. Otherwise the bot closes the instance and stops then.
    :return: The exit code: 1 when the user has to put something right, or another device has the
        account.
    """

    def start(reporter: _Reporter, delay: float | None) -> _Decide:
        return Collector(reporter.say, resume_after=delay).step

    intro = "missions and gifts, until none is left"
    return _play(instance, intro, None, start, close=close, resume_after=resume_after)


def make_app() -> App:
    """
    Build the command line.

    :return: The app; calling it runs the command its tokens name.
    """
    app = App(
        name="ptcgp-auto",
        help=(
            "Play Pokémon TCG Pocket's online matches and solo battles on BlueStacks by itself, "
            "and collect the rewards of missions and the gifts."
        ),
        version=__version__,
    )
    app.command(event, validator=_check)
    app.command(step_up)
    app.command(random_battles, name="random")
    app.command(collect)
    return app


def main() -> None:
    """Run the command line on the process's arguments, and exit with its code."""
    make_app()(sys.argv[1:])


def _play_solo(
    instance: str | None,
    series: Series,
    deck: int | None,
    wins: int | None,
    losses: int | None,
    *,
    close: bool,
    resume_after: int | None,
) -> int:
    """
    Play a list of solo battles.

    :param instance: What the user calls the instance to play on.
    :param series: The list.
    :param deck: The number of the deck to play with, if the user wants a certain one.
    :param wins: After how many wins to stop, instead of when nothing is left to win.
    :param losses: After how many losses in a row to stop, if after any.
    :param close: Whether to close the instance once the bot stops.
    :param resume_after: After how many minutes to go on when another device logs in, if at all.
    :return: The exit code.
    """
    goal = series.goal if wins is None else f"{_count(wins, 'battle is', 'battles are')} won"
    until = f"until {goal}"
    if losses is not None:
        until += f" or {losses} in a row {'is' if losses == 1 else 'are'} lost"
    choice = [] if deck is None else [f"deck {deck}"]

    def start(reporter: _Reporter, delay: float | None) -> _Decide:
        return Solo(
            series,
            reporter.match,
            reporter.say,
            losses or inf,
            deck,
            wins=wins or inf,
            resume_after=delay,
        ).step

    intro, nouns = ", ".join([series.name, *choice, until]), ("battle", "battles")
    return _play(instance, intro, nouns, start, close=close, resume_after=resume_after)


def _play(
    instance: str | None,
    intro: str,
    nouns: tuple[str, str] | None,
    start: Callable[[_Reporter, float | None], _Decide],
    *,
    close: bool,
    resume_after: int | None,
) -> int:
    """
    Play until the bot stops, and tell the user about it.

    :param instance: What the user calls the instance to play on.
    :param intro: What is about to be done.
    :param nouns: What one thing that is played is called, and several, if anything is.
    :param start: Makes the bot, given whom to tell what happens, and how long to leave the account
        to another device, in seconds, if it is to come back.
    :param close: Whether to close the instance once the bot stops.
    :param resume_after: After how many minutes to go on when another device logs in, if at all.
    :return: The exit code.
    """
    console = Console(markup=False, emoji=False, highlight=False, soft_wrap=True)
    if resume_after is not None:
        intro += f", resumes {resume_after} min after another login"
    reason = ""
    try:
        phone = BlueStacks.installed().instance(instance)
        reporter = _Reporter(console, phone.name, nouns)
        reporter.say(f"{phone.name}, {intro}")
        try:
            decide = start(reporter, resume_after and 60 * resume_after)
            reason = play(phone, Reader(), decide, reporter.problem)
        except KeyboardInterrupt:
            close = False
        if reason:
            reporter.say(f"{reason}, closing {phone.name}", "yellow")
        reporter.end()
    except SetupError as error:
        Console(stderr=True, markup=False, highlight=False, soft_wrap=True).print(error)
        return 1
    if (close or reason) and not phone.close():
        reporter.say(f"{phone.name} didn't close", "red")
        return 1
    return 1 if reason else 0


def _check(
    *, matches: int | None = None, wins: int | None = None, close: bool = False, **_: object
) -> None:
    """
    Refuse to close BlueStacks after nothing in particular.

    :param matches: After how many matches to stop, if after any.
    :param wins: After how many wins, if after any.
    :param close: Whether to close BlueStacks then.
    :raise ValueError: When there is no such number.
    """
    if close and matches is None and wins is None:
        message = "--close needs --matches or --wins"
        raise ValueError(message)


def _count(number: int, one: str, many: str) -> str:
    """
    Say how many there are of something.

    :param number: How many.
    :param one: What one is called.
    :param many: What several are.
    :return: Both.
    """
    return f"{number} {one if number == 1 else many}"
