"""Tests for the command line."""

import json
from functools import partial
from itertools import pairwise, product
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final

import numpy as np
import pytest

from ptcgp_auto.bluestacks import BlueStacks, Instance
from ptcgp_auto.bot import Restart, Stop
from ptcgp_auto.cli import main
from ptcgp_auto.runner import play
from ptcgp_auto.screen import Reader, Sign, decode
from tests.ptcgp_auto._game import see
from tests.ptcgp_auto._solo import RandomGame, SoloGame

if TYPE_CHECKING:
    from collections.abc import Callable

    from ptcgp_auto.bot import Action, Trouble
    from ptcgp_auto.screen import Image, Point, Seen

    type Run = Callable[..., tuple[int, list[str], str]]
    type Decide = Callable[[float, Seen | Trouble], Action | None]
    type Complain = Callable[[str, Image | None], None]

SCREENS: Final = Path(__file__).with_name("screens") / "pt-BR"
ACTIVE: Final = (450, 935)
"""Where a card is dropped to become the Active Pokémon."""
DECK_6: Final = (114, 1080)
"""Where the number 6 is on the screen ``decks_middle``."""


@pytest.fixture(name="run")
def run_fixture(
    folder: Path,
    bluestacks: BlueStacks,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> Run:
    """
    Run the command line on the BlueStacks that stands in for the real one.

    :param folder: The folder with the phone's state. The log goes there too.
    :param bluestacks: The installation.
    :param monkeypatch: pytest's way to replace something for a test.
    :param capsys: pytest's way to read what is printed.
    :return: Runs it with some arguments, and tells its exit code, the lines it printed, without
        their times, and its errors.
    """
    monkeypatch.setattr(BlueStacks, "installed", lambda: bluestacks)
    monkeypatch.setenv("LOCALAPPDATA", str(folder))

    def run(*arguments: str) -> tuple[int, list[str], str]:
        monkeypatch.setattr("sys.argv", ["ptcgp-auto", *arguments])
        with pytest.raises(SystemExit) as caught:
            main()
        printed = capsys.readouterr()
        assert isinstance(caught.value.code, int)
        return caught.value.code, [line[10:] for line in printed.out.splitlines()], printed.err

    return run


def tell(folder: Path, *pages: tuple[str, Sign | Point | None]) -> None:
    r"""
    Tell the phone how its screen changes.

    :param folder: The folder with its state.
    :param \*pages: Each screen, and what has to be touched there: a sign, a place, or nothing.
    """
    reader, lines = Reader(), []
    for (name, touched), (following, _) in pairwise(pages):
        signs = reader.read(decode((SCREENS / f"{name}.png").read_bytes())).signs
        point = signs[touched] if isinstance(touched, Sign) else touched
        place = ",".join(map(str, point)) if point else "-"
        lines.append(f"{place} {SCREENS / following}.png\n")
    (folder / "screen.png").write_bytes((SCREENS / f"{pages[0][0]}.png").read_bytes())
    (folder / "story").write_text("".join(lines), encoding="utf-8")


def test_help_says_what_the_program_does(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``ptcgp-auto --help`` says what the program is for and succeeds."""
    monkeypatch.setattr("sys.argv", ["ptcgp-auto", "--help"])

    with pytest.raises(SystemExit) as caught:
        main()

    assert caught.value.code == 0
    assert "Pokémon TCG Pocket" in capsys.readouterr().out


def test_it_plays_from_a_closed_bluestacks_until_it_is_done(
    folder: Path, phone: Instance, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One match is surrendered, the opponent leaves the other, and BlueStacks closes again."""
    monkeypatch.setattr("ptcgp_auto.cli.play", partial(play, pause=0))
    (folder / "android").unlink()
    tell(
        folder,
        ("title", Sign.TITLE),
        ("home", Sign.BATTLE_TAB),
        ("battle_menu", Sign.VERSUS),
        ("versus_menu", Sign.EVENT),
        ("event", Sign.START),
        ("searching", None),
        ("going_second", ACTIVE),
        ("ready", Sign.BATTLE),
        ("our_turn", Sign.MENU),
        ("surrender", Sign.SURRENDER),
        ("confirm", Sign.CONFIRM),
        ("lost", None),
        ("event", Sign.START),
        ("going_first", ACTIVE),
        ("won", Sign.CONTINUE),
        ("won_next", Sign.NEXT),
        ("thanks", Sign.THANKS),
        ("thanked", Sign.CLOSE),
        ("event", None),
    )

    code, lines, errors = run("event", "coleção", "--matches", "2", "--close")

    assert not errors
    assert lines == [
        f"{phone.name}, event, waits 70 s, stops at 2 matches",
        "#1 lost  opponent was really playing, surrendered",
        "#2 won   opponent quit during turn zero",
        "2 matches in 0 min: 1 won, 1 lost",
    ]
    assert code == 0
    assert not phone.is_open()
    log = (folder / "ptcgp-auto" / "matches.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["result"] for line in log] == ["lost", "won"]


def test_it_wins_the_step_up_battles_until_none_is_left(
    folder: Path, phone: Instance, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It chooses a deck, switches the auto-battle on, and closes BlueStacks in the end."""
    clock = iter(range(1_000))  # ends the test if the bot does something else
    monkeypatch.setattr(
        "ptcgp_auto.runner.time",
        SimpleNamespace(monotonic=lambda: next(clock), sleep=lambda _: None),
    )
    (folder / "android").unlink()
    tell(
        folder,
        ("title", Sign.TITLE),
        ("home", Sign.BATTLE_TAB),
        ("battle_menu", Sign.SOLO),
        ("solo_menu", Sign.STEP_UP),
        ("steps", (600, 904)),
        ("fight", (450, 1030)),
        ("decks", (243, 1371)),
        ("decks", (163, 783)),
        ("decks_chosen", Sign.CHOOSE),
        ("fight", Sign.AUTO_OFF),
        ("fight_auto", Sign.FIGHT),
        ("battle_auto", None),
        ("won", Sign.CONTINUE),
        ("won_next", Sign.NEXT),
        ("steps_won", None),
    )

    code, lines, errors = run("step-up", "coleção", "--close")

    assert not errors
    assert lines == [
        f"{phone.name}, step-up battles, until all are won",
        "#1 won   in 0 min",
        "all battles are won",
        "1 battle in 0 min: 1 won",
    ]
    assert code == 0
    assert not phone.is_open()
    (line,) = (folder / "ptcgp-auto" / "matches.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(line).keys() == {"time", "instance", "result", "seconds"}


def test_it_plays_the_random_battles_until_nothing_is_left_to_win(
    phone: Instance, run: Run, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It takes the deck asked for, and looks through the whole list before it ends."""
    clock = iter(range(1_000))  # ends the test if the bot does something else
    monkeypatch.setattr(
        "ptcgp_auto.runner.time",
        SimpleNamespace(monotonic=lambda: next(clock), sleep=lambda _: None),
    )
    tell(
        folder,
        ("solo_menu", Sign.RANDOM),
        ("randoms", (600, 1100)),
        ("fight", (450, 1030)),
        ("decks_middle", (243, 1371)),
        ("decks_middle", DECK_6),
        ("decks_middle", Sign.CHOOSE),
        ("fight_auto", Sign.FIGHT),
        ("battle_auto", None),
        ("won", Sign.CONTINUE),
        ("won_next", Sign.NEXT),
        ("fight_auto", Sign.CLOSE),
        ("randoms_finished", Sign.BATTLE_MENU),
        ("battle_menu", Sign.SOLO),
        ("solo_menu", Sign.RANDOM),
        ("randoms_finished", None),
    )

    code, lines, errors = run("random", "coleção", "--deck", "6")

    assert not errors
    assert lines == [
        f"{phone.name}, random battles, deck 6, until all rewards are won",
        "#1 won   in 0 min",
        "all rewards are won",
        "1 battle in 0 min: 1 won",
    ]
    assert code == 0


def test_it_plays_the_last_random_level_on_during_an_event(
    phone: Instance, run: Run, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The event's notice hides part of it, and the game opens its page again by itself."""
    clock = iter(range(1_000))  # ends the test if the bot does something else
    monkeypatch.setattr(
        "ptcgp_auto.runner.time",
        SimpleNamespace(monotonic=lambda: next(clock), sleep=lambda _: None),
    )
    tell(
        folder,
        ("solo_menu", Sign.RANDOM),
        ("randoms_event", Sign.BATTLE_MENU),
        ("solo_menu", Sign.RANDOM),
        ("randoms_event_end", (600, 1097)),
        ("fight_auto", Sign.FIGHT),
        ("battle_auto", None),
        ("won", Sign.CONTINUE),
        ("won_next", Sign.NEXT),
        ("fight_auto", Sign.FIGHT),
        ("battle_auto", None),
        ("won", Sign.CONTINUE),
        ("won_next", Sign.NEXT),
        ("fight_auto", None),
    )

    code, lines, errors = run("random", "coleção", "--wins", "2")

    assert not errors
    assert lines == [
        f"{phone.name}, random battles, until 2 battles are won",
        "all rewards are won, playing on",
        "#1 won   in 0 min",
        "#2 won   in 0 min",
        "2 battles in 0 min: 2 won",
    ]
    assert code == 0


def test_it_collects_missions_and_gifts_until_none_is_left(
    folder: Path, phone: Instance, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It looks at the missions again after the gifts, and closes BlueStacks in the end."""
    clock = iter(range(1_000))  # ends the test if the bot does something else
    monkeypatch.setattr(
        "ptcgp_auto.runner.time",
        SimpleNamespace(monotonic=lambda: next(clock), sleep=lambda _: None),
    )
    (folder / "android").unlink()
    tell(
        folder,
        ("title", Sign.TITLE),
        ("home", (803, 1400)),
        ("missions", Sign.COMPLETE_ALL),
        ("items", (450, 1030)),
        ("missions_done", Sign.MISSION_GROUP),
        ("missions_list_collections", Sign.MISSION_LIST),
        ("home", (803, 1400)),
        ("missions_list_collections", (814, 1507)),
        ("collections_more", Sign.MORE),
        ("expansions_other", (251, 1367)),
        ("expansions", (801, 1067)),
        ("collections", Sign.BACK),
        ("missions_list", Sign.MISSION_LIST),
        ("home", (803, 1400)),
        ("missions_list", Sign.MISSION_LIST),
        ("home", Sign.GIFTS),
        ("gifts", Sign.CLAIM_ALL),
        ("items_many", (450, 1356)),
        ("card", Sign.CONTINUE),
        ("register", (450, 300)),
        ("registered", Sign.NEXT),
        ("friends", Sign.THANKS),
        ("thanked", Sign.CLOSE),
        ("gifts_none", Sign.NO_GIFTS),
        ("home", (803, 1400)),
        ("missions_list", Sign.MISSION_LIST),
        ("home", None),
    )

    code, lines, errors = run("collect", "coleção", "--close")

    assert not errors
    assert lines == [
        f"{phone.name}, missions and gifts, until none is left",
        "took the rewards of missions",
        "took the gifts",
        "registered new cards",
        "sent thanks",
        "nothing is left to collect",
    ]
    assert code == 0
    assert not phone.is_open()
    assert not (folder / "ptcgp-auto").exists(), "there is nothing to keep"


@pytest.mark.parametrize(
    ("arguments", "resumes"),
    [([], ""), (["--resume-after", "3"], ", resumes 3 min after another login")],
)
def test_it_says_what_it_will_collect(
    run: Run,
    phone: Instance,
    monkeypatch: pytest.MonkeyPatch,
    arguments: list[str],
    resumes: str,
) -> None:
    """There is no sum in the end, as there is nothing to count."""
    monkeypatch.setattr("ptcgp_auto.cli.play", lambda *_: None)

    code, lines, _ = run("collect", "cole", *arguments)

    assert lines == [f"{phone.name}, missions and gifts, until none is left{resumes}"]
    assert code == 0


@pytest.mark.parametrize(
    ("arguments", "intro"),
    [
        (["step-up", "cole"], "step-up battles, until all are won"),
        (["step-up", "cole", "--deck", "12"], "step-up battles, deck 12, until all are won"),
        (["random", "cole"], "random battles, until all rewards are won"),
        (
            ["random", "cole", "--losses", "4"],
            "random battles, until all rewards are won or 4 in a row are lost",
        ),
        (["random", "cole", "--wins", "20"], "random battles, until 20 battles are won"),
        (
            ["step-up", "cole", "--wins", "1", "--losses", "3"],
            "step-up battles, until 1 battle is won or 3 in a row are lost",
        ),
        (
            ["step-up", "cole", "--resume-after", "3"],
            "step-up battles, until all are won, resumes 3 min after another login",
        ),
    ],
)
def test_it_says_how_it_will_play_solo_battles(
    run: Run, phone: Instance, monkeypatch: pytest.MonkeyPatch, arguments: list[str], intro: str
) -> None:
    """The user can check what they asked for."""
    monkeypatch.setattr("ptcgp_auto.cli.play", lambda *_: None)

    code, lines, _ = run(*arguments)

    assert lines == [f"{phone.name}, {intro}", "0 battles in 0 min"]
    assert code == 0


@pytest.mark.parametrize(
    ("command", "game"), [("step-up", SoloGame(1, [False] * 5)), ("random", RandomGame(5))]
)
def test_a_deck_that_does_not_exist_is_told(
    run: Run, monkeypatch: pytest.MonkeyPatch, command: str, game: SoloGame
) -> None:
    """Instead of playing with another."""

    def no_such_deck(_: Instance, __: Reader, decide: Decide, ___: Complain) -> None:
        now = 0
        while (action := decide(now, game.look(now))) != Stop():
            game.take(now, action)
            now += 1

    monkeypatch.setattr("ptcgp_auto.cli.play", no_such_deck)

    _, lines, _ = run(command, "cole", "--deck", "31")

    assert lines[1:] == ["there is no deck 31", "0 battles in 0 min"]


def test_it_stops_after_the_losses_in_a_row_asked_for(
    run: Run, phone: Instance, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a number it goes on until it wins."""
    decided: list[Action | None] = []

    def one_loss(_: Instance, __: Reader, decide: Decide, ___: Complain) -> None:
        for now, sign in enumerate([Sign.MENU, Sign.LOST, *[Sign.FIGHT] * 3]):
            decided.append(decide(now, see(sign)))

    monkeypatch.setattr("ptcgp_auto.cli.play", one_loss)

    code, lines, _ = run("step-up", "cole", "--losses", "1")

    assert lines[0] == f"{phone.name}, step-up battles, until all are won or 1 in a row is lost"
    assert lines[2:] == ["lost 1 battle in a row", "1 battle in 0 min: 1 lost"]
    assert decided[-1] == Stop()
    assert code == 0


@pytest.mark.parametrize("command", ["step-up", "random"])
def test_solo_battles_stop_at_the_wins_asked_for(
    run: Run, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    """Both commands pass them on to the bot."""
    decided: list[Action | None] = []

    def one_win(_: Instance, __: Reader, decide: Decide, ___: Complain) -> None:
        for now, sign in enumerate([Sign.MENU, Sign.WON, *[Sign.FIGHT] * 3]):
            decided.append(decide(now, see(sign)))

    monkeypatch.setattr("ptcgp_auto.cli.play", one_win)

    run(command, "cole", "--wins", "1")

    assert decided[-1] == Stop()


@pytest.mark.parametrize(
    ("arguments", "target"),
    [
        ([], "until Ctrl+C"),
        (["--wins", "1"], "stops at 1 win"),
        (["--matches", "1"], "stops at 1 match"),
        (["--matches", "20", "--wins", "5"], "stops at 5 wins or 20 matches"),
        (["--resume-after", "1"], "until Ctrl+C, resumes 1 min after another login"),
    ],
)
def test_it_says_when_it_will_stop(
    run: Run, phone: Instance, monkeypatch: pytest.MonkeyPatch, arguments: list[str], target: str
) -> None:
    """The user can check what they asked for."""
    monkeypatch.setattr("ptcgp_auto.cli.play", lambda *_: None)

    code, lines, _ = run("event", "cole", "--wait", "45", *arguments)

    assert lines == [f"{phone.name}, event, waits 45 s, {target}", "0 matches in 0 min"]
    assert code == 0


def test_it_stops_at_the_wins_asked_for(run: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    """BlueStacks stays open then, unless the user asked to close it too."""
    decided: list[Action | None] = []
    closed: list[Instance] = []

    def one_win(_: Instance, __: Reader, decide: Decide, ___: Complain) -> None:
        for now, sign in enumerate([Sign.SETUP, Sign.WON, Sign.START]):
            decided.append(decide(now, see(sign)))

    monkeypatch.setattr("ptcgp_auto.cli.play", one_win)
    monkeypatch.setattr(Instance, "close", closed.append)

    run("event", "cole", "--wins", "1")

    assert decided[-1] == Stop()
    assert not closed


def test_ctrl_c_ends_it_like_any_other_end(run: Run, monkeypatch: pytest.MonkeyPatch) -> None:
    """The user still sees the summary, and BlueStacks stays: they may want to go on playing."""

    def interrupted(_: Instance, __: Reader, decide: Decide, ___: Complain) -> None:
        for now, sign in enumerate([Sign.SETUP, Sign.WON, Sign.START]):
            decide(now, see(sign))
        raise KeyboardInterrupt

    closed: list[Instance] = []
    monkeypatch.setattr("ptcgp_auto.cli.play", interrupted)
    monkeypatch.setattr(Instance, "close", closed.append)

    code, lines, _ = run("event", "cole", "--wins", "5", "--close")

    assert lines[1:] == ["#1 won   opponent quit during turn zero", "1 match in 0 min: 1 won"]
    assert code == 0
    assert not closed


@pytest.mark.parametrize("command", ["event", "step-up", "random", "collect"])
def test_an_account_that_another_device_took_is_left_to_it(
    run: Run, phone: Instance, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    """BlueStacks closes without ``--close``, and a command chained after it doesn't start."""
    closed: list[Instance] = []

    def close(instance: Instance) -> bool:
        closed.append(instance)
        return True

    monkeypatch.setattr("ptcgp_auto.cli.play", lambda *_: "another device logged in")
    monkeypatch.setattr(Instance, "close", close)

    code, lines, _ = run(command, "cole")

    assert lines[1] == f"another device logged in, closing {phone.name}"
    assert closed == [phone]
    assert code == 1


@pytest.mark.parametrize("command", ["event", "step-up", "random", "collect"])
def test_the_account_is_taken_back_after_the_minutes_asked_for(
    run: Run, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    """The bot itself counts in seconds."""
    decided: list[Action | None] = []

    def login(_: Instance, __: Reader, decide: Decide, ___: Complain) -> None:
        for now, sign in enumerate([Sign.TITLE, Sign.TAKEN]):
            decided.append(decide(now, see(sign)))

    monkeypatch.setattr("ptcgp_auto.cli.play", login)

    run(command, "cole", "--resume-after", "3")

    assert decided[1:] == [Restart("another device logged in", 180)]


def test_a_problem_is_told_and_its_picture_kept(
    folder: Path, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    """There is none when BlueStacks never showed anything."""

    def trouble(_: Instance, __: Reader, ___: Decide, complain: Complain) -> None:
        complain("BlueStacks closed, restarting", None)
        complain("game closed, restarting", np.zeros((1600, 900, 3), np.uint8))

    monkeypatch.setattr("ptcgp_auto.cli.play", trouble)

    _, lines, _ = run("event", "cole")

    assert lines[1:3] == ["BlueStacks closed, restarting", "game closed, restarting"]
    (picture,) = (folder / "ptcgp-auto" / "problems").iterdir()
    assert picture.name.endswith(" game closed, restarting.png")


def test_a_log_that_cannot_be_written_is_no_reason_to_end(
    folder: Path, run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user may have it open in a program that locks it."""

    def one_match(_: Instance, __: Reader, decide: Decide, complain: Complain) -> None:
        for now, sign in enumerate([Sign.SETUP, Sign.WON, Sign.START]):
            decide(now, see(sign))
        complain("game closed, restarting", np.zeros((1600, 900, 3), np.uint8))

    monkeypatch.setattr("ptcgp_auto.cli.play", one_match)
    (folder / "ptcgp-auto").touch()

    code, lines, _ = run("event", "cole")

    assert [line.partition(":")[0] for line in lines[1:]] == [
        "#1 won   opponent quit during turn zero",
        "can't write the log",
        "game closed, restarting",
        "can't write the log",
        "1 match in 0 min",
    ]
    assert code == 0


def test_a_bluestacks_that_does_not_close_is_told(
    run: Run, phone: Instance, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user, or what they start next, must not think that it did."""
    monkeypatch.setattr("ptcgp_auto.cli.play", lambda *_: None)
    monkeypatch.setattr(Instance, "close", lambda _: False)

    code, lines, _ = run("event", "cole", "--matches", "1", "--close")

    assert lines[-1] == f"{phone.name} didn't close"
    assert code == 1


def test_a_wrong_setup_ends_it_with_a_message(run: Run) -> None:
    """It says what to put right."""
    code, lines, errors = run("event", "nobody")

    assert not lines
    assert "say which instance to use" in errors
    assert code == 1


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["--close"], "--close needs --matches or --wins"),
        (["--matches", "0"], "Must be >= 1"),
        (["--wins", "-1"], "Must be >= 1"),
        (["--wait", "-1"], "Must be >= 0"),
        (["--resume-after", "0"], "Must be >= 1"),
    ],
)
def test_a_wrong_request_is_refused(run: Run, arguments: list[str], message: str) -> None:
    """Before anything is started."""
    code, lines, errors = run("event", "cole", *arguments)

    assert message in errors
    assert not lines
    assert code != 0


@pytest.mark.parametrize(
    ("command", "option"),
    [
        *product(["step-up", "random"], ["--wins", "--losses", "--deck", "--resume-after"]),
        ("collect", "--resume-after"),
    ],
)
def test_none_at_all_cannot_be_asked_for(run: Run, command: str, option: str) -> None:
    """No losses would stop it before the first battle, and the decks count from 1."""
    code, lines, errors = run(command, "cole", option, "0")

    assert "Must be >= 1" in errors
    assert not lines
    assert code != 0
