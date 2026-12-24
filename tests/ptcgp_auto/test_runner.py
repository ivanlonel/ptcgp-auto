"""Tests for playing: looking at the phone, asking the bot, and doing what it says."""

import time
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Final

import numpy as np
import pytest
from numpy.testing import assert_array_equal

from ptcgp_auto.bluestacks import Instance, PhoneError, SetupError
from ptcgp_auto.bot import Drag, Restart, Stop, Tap, Trouble
from ptcgp_auto.runner import play
from ptcgp_auto.screen import Reader, Seen, Sign, decode, encode
from tests.fakes import GAME, LAUNCHER

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Image

EVENT: Final = (Path(__file__).with_name("screens") / "pt-BR" / "event.png").read_bytes()
READER: Final = Reader()


class Decisions:
    """Stand in for the bot: note what it is told, and say what the test wants."""

    def __init__(self, *actions: Action | None) -> None:
        r"""
        Prepare what to say.

        :param \*actions: What to say after each look. After the last one, it says to stop.
        """
        self.actions = [*actions, Stop()]
        self.times: list[float] = []
        self.seen: list[Seen | Trouble] = []

    def __call__(self, now: float, seen: Seen | Trouble) -> Action | None:
        """
        Decide what to do.

        :param now: The time.
        :param seen: What is seen.
        :return: What to do.
        """
        self.times.append(now)
        self.seen.append(seen)
        return self.actions.pop(0)


def ignore(text: str, screen: Image | None) -> None:
    """
    Take no notice of a problem.

    :param text: What is wrong.
    :param screen: What was on the screen.
    """


@pytest.fixture(name="running")
def running_fixture(folder: Path, phone: Instance, monkeypatch: pytest.MonkeyPatch) -> Instance:
    """
    Prepare a phone where the game runs already. It has no window: opening one takes seconds.

    :param folder: The folder with its state.
    :param phone: The phone.
    :param monkeypatch: pytest's way to replace something for a test.
    :return: The phone.
    """
    monkeypatch.setattr(Instance, "start_game", lambda _: None)
    (folder / "focus").write_text(GAME)
    (folder / "screen.png").write_bytes(EVENT)
    return phone


def test_the_game_is_started_first(folder: Path, phone: Instance) -> None:
    """So the user can start the bot with everything closed."""
    (folder / "android").unlink()
    (folder / "screen.png").write_bytes(EVENT)
    decide = Decisions()

    play(phone, READER, decide, ignore)

    assert phone.game_in_front()
    assert isinstance(decide.seen[0], Seen)


def test_the_bot_is_told_what_the_screen_shows(running: Instance) -> None:
    """It decides on nothing else."""
    decide = Decisions()

    play(running, READER, decide, ignore)

    seen = decide.seen[0]
    assert isinstance(seen, Seen)
    assert seen.signs.keys() == {Sign.START, Sign.BATTLE_MENU}


@pytest.mark.parametrize(
    ("focus", "expected"), [(GAME, Seen({})), (LAUNCHER, Trouble.GAME_CLOSED)]
)
def test_a_screen_without_a_sign_may_not_be_the_games(
    folder: Path, running: Instance, focus: str, expected: Seen | Trouble
) -> None:
    """After a crash Android shows something else, and only Android knows."""
    (folder / "focus").write_text(focus)
    (folder / "screen.png").write_bytes(encode(np.zeros((1600, 900, 3), np.uint8)))
    decide = Decisions()

    play(running, READER, decide, ignore)

    assert decide.seen == [expected]


def test_the_bot_is_told_that_the_phone_is_gone(folder: Path, phone: Instance) -> None:
    """A closed BlueStacks can be opened at once, while a frozen one may come back."""
    (folder / "screen.png").write_bytes(EVENT)
    decide = Decisions(None, None)
    losses: Iterator[Callable[[], object]] = iter([(folder / "android").unlink, phone.close])

    def lose(now: float, seen: Seen | Trouble) -> Action | None:
        next(losses, lambda: None)()
        return decide(now, seen)

    play(phone, READER, lose, ignore, pause=0)

    assert decide.seen[1:] == [Trouble.NO_ANSWER, Trouble.BLUESTACKS_CLOSED]


def test_what_the_bot_decides_is_done(folder: Path, running: Instance) -> None:
    """In that order, and nothing else."""
    slow = Drag((600, 1200), (600, 800), 2)
    decide = Decisions(Tap((450, 1251)), None, Drag((235, 1540), (450, 935)), slow)

    play(running, READER, decide, ignore, pause=0)

    assert (folder / "done").read_text().splitlines() == [
        "tap 450 1251",
        "swipe 235 1540 450 935 400",
        "swipe 600 1200 600 800 2000",
    ]


def test_a_restart_tells_why_and_what_was_on_the_screen(folder: Path, phone: Instance) -> None:
    """The user can find out later what it was that the bot didn't know."""
    (folder / "screen.png").write_bytes(EVENT)
    told: list[tuple[str, Image | None]] = []

    def complain(text: str, screen: Image | None) -> None:
        told.append((text, screen))

    play(phone, READER, Decisions(Restart("game closed")), complain, pause=0)

    assert [text for text, _ in told] == ["game closed, restarting"]
    assert_array_equal(told[0][1], decode(EVENT))
    assert (folder / "done").read_text().splitlines() == ["stopped jp.pokemon.pokemontcgp"]
    assert phone.game_in_front()


def test_a_restart_can_include_bluestacks(folder: Path, phone: Instance) -> None:
    """The line says so: its window closes, and then comes up in front of all others."""
    (folder / "screen.png").write_bytes(EVENT)
    decisions = Decisions(Restart("game closed", bluestacks=True))
    told: list[str] = []
    runs: list[str] = []

    def decide(now: float, seen: Seen | Trouble) -> Action | None:
        runs.append((folder / "android").read_text())
        return decisions(now, seen)

    play(phone, READER, decide, lambda text, _: told.append(text), pause=0)

    assert told == ["game closed, restarting BlueStacks"]
    assert runs[0] != runs[1]
    assert phone.game_in_front()


def test_a_bluestacks_that_does_not_close_is_told(
    folder: Path, running: Instance, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the user can put right what holds it open. The game at least starts again."""
    monkeypatch.setattr(Instance, "close", lambda _: False)
    decide = Decisions(Restart("game closed", bluestacks=True))
    told: list[str] = []

    play(running, READER, decide, lambda text, _: told.append(text), pause=0)

    assert told == ["game closed, restarting BlueStacks", f"{running.name} didn't close"]
    assert (folder / "done").read_text().splitlines() == ["stopped jp.pokemon.pokemontcgp"]


def test_a_restart_can_wait(running: Instance, monkeypatch: pytest.MonkeyPatch) -> None:
    """The user learns at once why nothing happens, and for how long."""
    order: list[str | float] = []
    monkeypatch.setattr(time, "sleep", lambda seconds: order.append(seconds) if seconds else None)
    monkeypatch.setattr(Instance, "restart_game", lambda _: order.append("restarted"))
    decide = Decisions(Restart("another device logged in", 180))

    play(running, READER, decide, lambda text, _: order.append(text), pause=0)

    assert order == ["another device logged in, restarting in 3 min", 180, "restarted"]


@pytest.mark.parametrize("reason", ["", "another device logged in"])
def test_it_tells_why_the_bot_stopped(running: Instance, reason: str) -> None:
    """There is nothing to tell when what was asked for is done."""
    assert play(running, READER, Decisions(Stop(reason)), ignore) == reason


def test_a_restart_only_tells_what_was_seen_since_the_last(
    folder: Path, running: Instance, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While BlueStacks stays closed, the same old picture would push the useful ones out."""
    android = folder / "android"
    address = android.read_text()
    android.unlink()
    changes: Iterator[Callable[[], object]] = iter(
        [lambda: android.write_text(address), android.unlink]
    )
    monkeypatch.setattr(Instance, "restart_game", lambda _: next(changes, lambda: None)())
    told: list[bool] = []

    def complain(_: str, screen: Image | None) -> None:
        told.append(screen is not None)

    play(running, READER, Decisions(*[Restart("trouble")] * 3), complain, pause=0)

    assert told == [False, True, False]


def test_a_tap_that_fails_is_no_reason_to_end(folder: Path, running: Instance) -> None:
    """The phone can go away between a look and a tap. The next look shows it."""
    decide = Decisions(Tap((450, 1251)))

    def lose(now: float, seen: Seen | Trouble) -> Action | None:
        (folder / "android").unlink(missing_ok=True)
        return decide(now, seen)

    play(running, READER, lose, ignore, pause=0)

    assert decide.seen[1:] == [Trouble.BLUESTACKS_CLOSED]


@pytest.mark.parametrize("error", [PhoneError, SetupError])
def test_a_restart_that_fails_is_told(
    running: Instance, monkeypatch: pytest.MonkeyPatch, error: type[Exception]
) -> None:
    """It may work the next time. While a game is updated, it even seems to be missing."""

    def fail(_: Instance) -> None:
        raise errors.pop()

    monkeypatch.setattr(Instance, "restart_game", fail)
    errors = [error("what is wrong")]
    told: list[str] = []
    decide = Decisions(Restart("game closed"))

    play(running, READER, decide, lambda text, _: told.append(text), pause=0)

    assert told == ["game closed, restarting", "what is wrong"]
    assert len(decide.seen) == 2


def test_a_start_that_fails_ends_it_only_if_the_user_can_help(
    running: Instance, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A game that isn't installed won't come by itself, but BlueStacks may need another try."""

    def fail(_: Instance) -> None:
        raise errors.pop()

    monkeypatch.setattr(Instance, "start_game", fail)
    errors = [SetupError("not installed"), PhoneError("didn't start")]
    told: list[str] = []
    decide = Decisions()

    play(running, READER, decide, lambda text, _: told.append(text))

    assert told == ["didn't start"]
    assert len(decide.seen) == 1
    with pytest.raises(SetupError, match="not installed"):
        play(running, READER, Decisions(), ignore)


def test_it_looks_once_a_second(running: Instance, monkeypatch: pytest.MonkeyPatch) -> None:
    """The time that looking and acting take is part of it."""
    slept: list[float] = []
    monkeypatch.setattr(time, "sleep", slept.append)
    decide = Decisions(None, Tap((450, 1251)), None)

    play(running, READER, decide, ignore, pause=60)

    took = [later - earlier for earlier, later in pairwise(decide.times)]
    assert [work + rest for work, rest in zip(took, slept, strict=True)] == pytest.approx(
        [60, 60, 60], abs=0.1
    )
    assert max(slept) < 60
