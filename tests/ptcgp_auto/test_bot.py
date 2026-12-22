"""Tests for deciding what to do: the bot is told what is seen, and when."""

from itertools import chain, pairwise
from typing import TYPE_CHECKING, Final

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ptcgp_auto.bot import Bot, Drag, Match, Restart, Result, Stop, Tap, Trouble
from ptcgp_auto.screen import Sign
from tests.ptcgp_auto._game import AT, Game, Opponent, see

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Seen

NOTHING: Final = see()
EVENT: Final = see(Sign.START, Sign.BATTLE_MENU)
TURN_ZERO: Final = see(Sign.SETUP, Sign.MENU)
TURN_ZERO_SECOND: Final = see(Sign.SETUP, Sign.SECOND, Sign.MENU)
WAITING: Final = see(Sign.MENU)
THEIR_TURN: Final = see(Sign.MENU, Sign.CLOCK)
OUR_TURN: Final = see(Sign.END_TURN, Sign.MENU, Sign.CLOCK)
BENCHED: Final = see(Sign.END_TURN, Sign.MENU, Sign.CLOCK, benched=True)
WON: Final = see(Sign.WON, Sign.NEXT)
LOST: Final = see(Sign.LOST, Sign.NEXT)

type Look = tuple[float, Seen | Trouble]


def tap(sign: Sign) -> Tap:
    """
    Name the action of tapping a sign.

    :param sign: The sign.
    :return: The action.
    """
    return Tap(AT[sign])


def during(start: int, end: int, seen: Seen | Trouble) -> Iterator[Look]:
    """
    See the same thing for a while.

    :param start: The first second.
    :param end: The second after the last.
    :param seen: What is seen.
    :yield: Each second, and what is seen then.
    """
    for now in range(start, end):
        yield now, seen


def tell(bot: Bot, *looks: Iterable[Look]) -> dict[float, Action]:
    """
    Tell the bot what is seen, one second after another.

    :param bot: The bot.
    :param looks: The seconds, and what is seen in each.
    :return: What it did, by the second it did it.
    """
    done = {now: bot.step(now, seen) for now, seen in chain(*looks)}
    return {now: action for now, action in done.items() if action is not None}


@pytest.fixture(name="played")
def played_fixture() -> list[Match]:
    """
    Keep the matches the bot reports.

    :return: The matches, none at first.
    """
    return []


@pytest.fixture(name="bot")
def bot_fixture(played: list[Match]) -> Bot:
    """
    Make a bot that waits 70 seconds and never stops.

    :param played: Where it reports its matches.
    :return: The bot.
    """
    return Bot(played.append)


@pytest.mark.parametrize(
    "sign",
    [
        Sign.TITLE,
        Sign.BATTLE_TAB,
        Sign.VERSUS,
        Sign.EVENT,
        Sign.START,
        Sign.RESUME,
        Sign.RETRY,
        Sign.OK,
        Sign.BATTLE,
        Sign.CONTINUE,
        Sign.EMBLEM,
        Sign.NEXT,
        Sign.THANKS,
    ],
)
def test_a_button_on_the_way_is_tapped(bot: Bot, sign: Sign) -> None:
    """Whatever screen it finds the game on, it gets from there to the next match."""
    assert bot.step(0, see(sign)) == tap(sign)


@pytest.mark.parametrize(
    ("seen", "expected"),
    [
        (see(Sign.EVENT, Sign.BATTLE_MENU), Sign.EVENT),
        (see(Sign.VERSUS, Sign.BATTLE_MENU), Sign.VERSUS),
        (EVENT, Sign.START),
        (see(Sign.THANKS, Sign.CLOSE, Sign.WON), Sign.THANKS),
        (see(Sign.BATTLE, Sign.SETUP, Sign.MENU), Sign.BATTLE),
        (see(Sign.TITLE, Sign.RESUME), Sign.RESUME),
    ],
)
def test_the_button_that_matters_comes_first(bot: Bot, seen: Seen, expected: Sign) -> None:
    """A pop-up covers what is behind it, and the thanks would be lost by closing them."""
    assert bot.step(0, seen) == tap(expected)


def test_an_interrupted_solo_battle_is_given_up(bot: Bot) -> None:
    """
    It would stand in the way of the matches, and the bot plays no cards.

    The game asks again until it gets an answer. *No* is left of the *Yes* that the solo bot taps.
    """
    assert bot.step(0, see(Sign.RESUME_SOLO)) == Tap((255, 1065))


def test_a_pop_up_is_closed_once_it_has_nothing_else_to_offer(bot: Bot) -> None:
    """Its ✕ shows before its buttons do, and closing it then would skip the thanks."""
    done = tell(
        bot,
        during(0, 1, see(Sign.CLOSE, Sign.WON)),
        during(1, 2, see(Sign.THANKS, Sign.CLOSE, Sign.WON)),
        during(2, 5, see(Sign.CLOSE, Sign.WON)),
    )

    assert done == {1: tap(Sign.THANKS), 4: tap(Sign.CLOSE)}


def test_a_pop_up_over_a_menu_is_closed_first(bot: Bot) -> None:
    """The button behind it can show, but doesn't work."""
    assert tell(bot, during(0, 3, see(Sign.START, Sign.CLOSE))) == {2: tap(Sign.CLOSE)}


def test_a_button_gets_time_to_react(bot: Bot) -> None:
    """Tapping each second could hit what comes next; never tapping again could miss it."""
    assert list(tell(bot, during(0, 5, EVENT))) == [0, 2, 4]


def test_the_last_page_leaves_by_itself(bot: Bot) -> None:
    """*Próximo* shows again for a moment once the thanks are closed, and needs no tap then."""
    done = tell(
        bot,
        during(0, 1, WON),
        during(1, 3, see(Sign.THANKS, Sign.CLOSE)),
        during(3, 6, see(Sign.CLOSE)),
        during(6, 9, WON),
    )

    assert done == {0: tap(Sign.NEXT), 1: tap(Sign.THANKS), 5: tap(Sign.CLOSE)}


def test_a_page_beside_the_way_is_left_after_a_while(bot: Bot) -> None:
    """The battle menu's tab is all there is on its other pages, and also while one loads."""
    alone = see(Sign.BATTLE_MENU)

    done = tell(bot, during(0, 9, alone), during(9, 11, EVENT), during(11, 22, alone))

    assert done == {9: tap(Sign.START), 21: tap(Sign.BATTLE_MENU)}


def test_the_cards_are_tried_until_one_lands(bot: Bot) -> None:
    """Only a Basic Pokémon can go down, and only then can turn zero be ended."""
    done = tell(
        bot,
        during(0, 9, TURN_ZERO),
        during(9, 10, see(Sign.BATTLE, Sign.SETUP, Sign.MENU)),
        during(10, 13, TURN_ZERO),
        during(13, 20, WAITING),
    )

    assert done == {
        0: Drag((235, 1540), (450, 935)),
        4: Drag((310, 1540), (450, 935)),
        8: Drag((383, 1540), (450, 935)),
        9: tap(Sign.BATTLE),
    }


def test_the_hand_is_tried_again_from_its_start(bot: Bot) -> None:
    """A card can fail to land when the game is slow, so one round isn't always enough."""
    done = tell(bot, during(0, 24, TURN_ZERO))

    assert [action.start[0] for action in done.values() if isinstance(action, Drag)] == [
        235,
        310,
        383,
        455,
        590,
        235,
    ]


def test_it_surrenders_once_the_wait_is_over(bot: Bot) -> None:
    """The wait starts with our first turn, however long the opponent took before."""
    done = tell(
        bot,
        during(0, 1, see(Sign.BATTLE, Sign.SETUP, Sign.SECOND, Sign.MENU)),
        during(1, 60, WAITING),
        during(60, 156, THEIR_TURN),
        during(156, 227, OUR_TURN),
        during(227, 228, see(Sign.SURRENDER, Sign.END_TURN, Sign.CLOCK)),
        during(228, 229, see(Sign.CONFIRM, Sign.MENU, Sign.CLOCK)),
        during(229, 232, OUR_TURN),
        during(232, 233, LOST),
    )

    assert done == {
        0: tap(Sign.BATTLE),
        226: tap(Sign.MENU),
        227: tap(Sign.SURRENDER),
        228: tap(Sign.CONFIRM),
        232: tap(Sign.NEXT),
    }


def test_a_surrender_takes_a_moment(bot: Bot) -> None:
    """The board shows until the match ends. If it stays, the surrender didn't get through."""
    tell(bot, during(0, 71, OUR_TURN), during(71, 72, see(Sign.CONFIRM, Sign.MENU)))

    assert tell(bot, during(72, 82, OUR_TURN)) == {81: tap(Sign.MENU)}


def test_the_wait_goes_on_into_the_opponents_next_turn(played: list[Match]) -> None:
    """Our turn ends after 90 seconds, so a longer wait ends in theirs."""
    bot = Bot(played.append, wait=95)

    done = tell(bot, during(0, 90, OUR_TURN), during(90, 96, THEIR_TURN))

    assert done == {95: tap(Sign.MENU)}


@pytest.mark.parametrize("panel", [Sign.SURRENDER, Sign.CONFIRM])
def test_a_menu_opened_by_someone_else_changes_nothing(bot: Bot, panel: Sign) -> None:
    """The user can open it too, and the bot must not surrender early for that."""
    done = tell(bot, during(0, 5, OUR_TURN), during(5, 71, see(panel, Sign.MENU, Sign.CLOCK)))

    assert done == {70: tap(panel)}


@pytest.mark.parametrize(("turn", "surrenders"), [(84, 104), (85, 175)])
def test_an_opponent_who_ends_their_turn_early_is_really_playing(
    bot: Bot, turn: int, surrenders: int
) -> None:
    """
    Somebody who only waits for us lets all of their first turn's 90 seconds pass.

    The bot may see it begin a little late, and mustn't give up on them for that.
    """
    done = tell(
        bot,
        during(18, 19, TURN_ZERO_SECOND),
        during(19, 20, WAITING),
        during(20, 20 + turn, THEIR_TURN),
        during(20 + turn, 181, OUR_TURN),
    )

    assert next(now for now in done if now > 18) == surrenders


def test_our_own_first_turn_says_nothing_of_the_opponent(bot: Bot) -> None:
    """When we play first, there is no turn of theirs to be ended early."""
    done = tell(bot, during(0, 1, TURN_ZERO), during(1, 7, THEIR_TURN), during(7, 78, OUR_TURN))

    assert done == {0: Drag((235, 1540), (450, 935)), 77: tap(Sign.MENU)}


@pytest.mark.parametrize("gap", [NOTHING, see(Sign.OFFLINE), see(Sign.RESUME), Trouble.NO_ANSWER])
def test_a_turn_that_began_unseen_is_not_timed(
    bot: Bot, played: list[Match], gap: Seen | Trouble
) -> None:
    """What looks like a short turn may be the end of a long one."""
    done = tell(
        bot,
        during(0, 1, TURN_ZERO_SECOND),
        during(1, 31, gap),
        during(31, 60, THEIR_TURN),
        during(60, 131, OUR_TURN),
        during(131, 132, EVENT),
    )

    assert [now for now, action in done.items() if action == tap(Sign.MENU)] == [130]
    assert [match.their_turn for match in played] == [None]


@pytest.mark.parametrize(
    ("benched", "surrenders"), [([5, 6], 6), ([5, 7, 9], 70)], ids=["stays", "flickers"]
)
def test_an_opponent_with_a_bench_is_really_playing(
    bot: Bot, benched: list[int], surrenders: int
) -> None:
    """Somebody who only waits puts one Pokémon down. A single glimpse can be an animation."""
    looks = [(now, BENCHED if now in benched else OUR_TURN) for now in range(71)]

    assert min(tell(bot, looks)) == surrenders


def test_an_unstable_connection_is_waited_for(bot: Bot) -> None:
    """The game ignores taps then, and comes back by itself."""
    lost = see(Sign.OFFLINE, Sign.MENU, Sign.CLOCK)

    done = tell(bot, during(0, 60, OUR_TURN), during(60, 80, lost), during(80, 81, OUR_TURN))

    assert done == {80: tap(Sign.MENU)}


def test_an_interrupted_match_goes_on(bot: Bot) -> None:
    """The game closes by itself now and then, and the wait doesn't start anew for that."""
    done = tell(
        bot,
        during(0, 30, OUR_TURN),
        during(30, 31, Trouble.GAME_CLOSED),
        during(31, 60, NOTHING),
        during(60, 61, see(Sign.TITLE)),
        during(61, 62, see(Sign.RESUME)),
        during(62, 71, OUR_TURN),
    )

    assert done == {
        30: Restart("game closed"),
        60: tap(Sign.TITLE),
        61: tap(Sign.RESUME),
        70: tap(Sign.MENU),
    }


@pytest.mark.parametrize(
    ("looks", "match", "story"),
    [
        (
            [during(0, 40, TURN_ZERO), during(40, 41, WON)],
            Match(result=Result.WON, played_first=True, turn_zero=40),
            "opponent quit during turn zero",
        ),
        (
            [
                during(0, 9, TURN_ZERO_SECOND),
                during(9, 10, TURN_ZERO),
                during(10, 35, THEIR_TURN),
                during(35, 36, WON),
            ],
            Match(result=Result.WON, played_first=False, turn_zero=10, their_turn=25),
            "opponent quit during their first turn",
        ),
        (
            [
                during(0, 10, TURN_ZERO),
                during(10, 16, THEIR_TURN),
                during(16, 39, OUR_TURN),
                during(39, 41, see(Sign.CONTINUE)),
                during(41, 50, WON),
            ],
            Match(result=Result.WON, played_first=True, turn_zero=10, waited=23),
            "opponent quit 23 s into our turn",
        ),
        (
            [
                during(0, 10, TURN_ZERO_SECOND),
                during(10, 106, THEIR_TURN),
                during(106, 177, OUR_TURN),
                during(177, 178, see(Sign.CONFIRM, Sign.MENU, Sign.CLOCK)),
                during(178, 180, LOST),
            ],
            Match(
                result=Result.LOST,
                played_first=False,
                turn_zero=10,
                their_turn=96,
                waited=70,
                surrendered=True,
            ),
            "waited 70 s, surrendered",
        ),
        (
            [
                during(0, 10, TURN_ZERO),
                during(10, 16, THEIR_TURN),
                during(16, 18, BENCHED),
                during(18, 19, see(Sign.CONFIRM, Sign.MENU, Sign.CLOCK)),
                during(19, 20, LOST),
            ],
            Match(
                result=Result.LOST,
                played_first=True,
                turn_zero=10,
                waited=1,
                really_playing=True,
                surrendered=True,
            ),
            "opponent was really playing, surrendered",
        ),
        (
            [during(0, 9, OUR_TURN), during(9, 10, LOST)],
            Match(result=Result.LOST, waited=9),
            "lost without surrendering",
        ),
        (
            [during(0, 9, THEIR_TURN), during(9, 10, WON)],
            Match(result=Result.WON),
            "opponent quit",
        ),
        (
            [during(0, 9, OUR_TURN)],
            Match(result=Result.UNKNOWN, waited=8),
            "never saw the result",
        ),
    ],
    ids=[
        "quit in turn zero",
        "quit in their turn",
        "quit in our turn",
        "waited",
        "really playing",
        "lost otherwise",
        "joined late",
        "unseen",
    ],
)
def test_a_match_is_reported_once_it_is_left(
    bot: Bot, played: list[Match], looks: list[Iterable[Look]], match: Match, story: str
) -> None:
    """The log is what tells the user whether the wait is well chosen."""
    tell(bot, *looks)

    assert not played

    tell(bot, during(200, 205, EVENT))

    assert played == [match]
    assert played[0].story == story


def test_no_match_no_report(bot: Bot, played: list[Match]) -> None:
    """The result of a match somebody else played isn't the bot's."""
    tell(bot, during(0, 4, WON), during(4, 5, EVENT))

    assert not played


def test_its_own_match_counts_even_if_only_its_end_was_seen(bot: Bot, played: list[Match]) -> None:
    """The game can close while a match loads, and the opponent give up before it is back."""
    tell(
        bot,
        during(0, 2, EVENT),
        during(2, 9, see(Sign.SEARCHING)),
        during(9, 40, Trouble.GAME_CLOSED),
        during(40, 41, see(Sign.RESUME)),
        during(48, 52, WON),
        during(60, 61, EVENT),
    )

    assert played == [Match(result=Result.WON)]


def test_a_search_is_no_match_yet(bot: Bot, played: list[Match]) -> None:
    """It can end without one, and a page that has no result can say *Tap to continue* too."""
    searching, page = see(Sign.SEARCHING), see(Sign.CONTINUE)

    tell(bot, during(0, 9, searching), during(9, 10, page), during(10, 11, EVENT))

    assert not played


def test_a_match_nobody_left_is_reported_too(bot: Bot, played: list[Match]) -> None:
    """If the user starts the next one, the bot must not surrender it for the last one's wait."""
    tell(bot, during(-60, 0, OUR_TURN), during(0, 3, LOST))

    done = tell(bot, during(3, 20, TURN_ZERO))

    assert [match.result for match in played] == [Result.LOST]
    assert all(isinstance(action, Drag) for action in done.values())


def test_the_opponent_is_thanked_three_times_at_most(bot: Bot) -> None:
    """When the thanks don't get through, the box is closed without them."""
    box = see(Sign.THANKS, Sign.CLOSE)

    done = tell(bot, during(0, 8, box))

    assert done == {
        0: tap(Sign.THANKS),
        2: tap(Sign.THANKS),
        4: tap(Sign.THANKS),
        7: tap(Sign.CLOSE),
    }


def finish(bot: Bot, start: int, result: Seen) -> dict[float, Action]:
    """
    Play a match that ends in turn zero.

    :param bot: The bot.
    :param start: When it starts.
    :param result: How it ends.
    :return: What the bot does on the event's screen after it.
    """
    tell(bot, during(start, start + 1, TURN_ZERO), during(start + 1, start + 2, result))
    return tell(bot, during(start + 20, start + 21, EVENT))


def test_it_stops_after_the_matches_asked_for() -> None:
    """A match whose result it never saw counts too: it was played."""
    bot = Bot(lambda _: None, matches=2)

    assert finish(bot, 0, WON) == {20: tap(Sign.START)}
    assert finish(bot, 100, NOTHING) == {120: Stop()}


def test_it_stops_after_the_wins_asked_for() -> None:
    """Neither a loss nor a match whose result it never saw is a win."""
    bot = Bot(lambda _: None, wins=2)

    assert finish(bot, 0, WON) == {20: tap(Sign.START)}
    assert finish(bot, 100, LOST) == {120: tap(Sign.START)}
    assert finish(bot, 200, NOTHING) == {220: tap(Sign.START)}
    assert finish(bot, 300, WON) == {320: Stop()}


@pytest.mark.parametrize("sign", [Sign.RETRY, Sign.OK])
def test_an_error_is_answered_more_and_more_slowly(bot: Bot, sign: Sign) -> None:
    """When the server is down for hours, hammering it helps nobody."""
    times = [
        now for now, action in tell(bot, during(0, 5000, see(sign))).items() if action == tap(sign)
    ]
    gaps = [later - earlier for earlier, later in pairwise(times)]

    assert gaps[:8] == [5, 10, 20, 40, 80, 160, 320, 600]
    assert set(gaps[8:]) == {600}


def test_an_error_after_a_match_is_answered_at_once(bot: Bot) -> None:
    """A match that started shows that the connection is back."""
    tell(bot, during(0, 400, see(Sign.RETRY)))
    tell(bot, during(400, 401, TURN_ZERO))

    assert tell(bot, during(401, 402, see(Sign.RETRY))) == {401: tap(Sign.RETRY)}


def test_a_screen_it_does_not_know_restarts_the_game(bot: Bot) -> None:
    """Anything can pop up, and starting again gets past most of it."""
    done = tell(bot, during(0, 10, WAITING), during(10, 71, NOTHING))

    assert done == {69: Restart("nothing it knows for 60 s")}


def test_a_game_that_starts_gets_more_time(bot: Bot) -> None:
    """On a slow computer it takes more than a minute to show its title, each time."""
    assert list(tell(bot, during(0, 400, NOTHING))) == [180, 361]


def test_a_phone_that_does_not_answer_is_started_again(bot: Bot) -> None:
    """Android can freeze as well."""
    done = tell(bot, during(0, 1, WAITING), during(1, 70, Trouble.NO_ANSWER))

    assert done == {60: Restart("BlueStacks doesn't answer")}


@pytest.mark.parametrize("trouble", [Trouble.GAME_CLOSED, Trouble.BLUESTACKS_CLOSED])
def test_what_has_closed_is_opened_again(bot: Bot, trouble: Trouble) -> None:
    """At once, and then more and more slowly, but it never gives up."""
    tell(bot, during(0, 100, WAITING))

    times = [
        now
        for now, action in tell(bot, during(100, 5000, trouble)).items()
        if action == Restart(trouble.value)
    ]
    gaps = [later - earlier for earlier, later in pairwise(times)]

    assert times[0] == 100
    assert gaps[:5] == [60, 120, 240, 480, 600]
    assert set(gaps[5:]) == {600}


def test_a_game_that_was_just_started_may_not_be_there_yet(bot: Bot) -> None:
    """Android shows its launcher for a few seconds more."""
    assert min(tell(bot, during(1000, 1030, Trouble.GAME_CLOSED))) == 1015


def test_a_game_that_closes_in_the_next_match_is_opened_at_once(bot: Bot) -> None:
    """The waits between restarts are for a game that doesn't start, not for a rare crash."""
    tell(bot, during(0, 20, WAITING), during(20, 100, Trouble.GAME_CLOSED))
    tell(bot, during(100, 101, TURN_ZERO), during(101, 102, WON), during(102, 103, EVENT))
    tell(bot, during(103, 120, TURN_ZERO))

    assert tell(bot, during(120, 121, Trouble.GAME_CLOSED)) == {120: Restart("game closed")}


@pytest.mark.parametrize("stuck", [EVENT, see(Sign.SEARCHING), see(Sign.CLOSE), WAITING])
def test_a_game_that_gets_nowhere_is_started_again(bot: Bot, stuck: Seen) -> None:
    """Every screen on the way can hang: 6 minutes are more than any of them takes."""
    done = tell(bot, during(1000, 1900, stuck))

    restarts = {now: action for now, action in done.items() if isinstance(action, Restart)}
    assert restarts == dict.fromkeys([1430, 1861], Restart("no progress for 7 min"))


def test_a_match_that_goes_on_is_progress(bot: Bot) -> None:
    """A slow match with a long wait is no reason to restart."""
    done = tell(
        bot,
        during(0, 200, see(Sign.SEARCHING)),
        during(200, 290, TURN_ZERO_SECOND),
        during(290, 390, THEIR_TURN),
        during(390, 460, OUR_TURN),
        during(460, 700, WON),
    )

    assert not any(isinstance(action, Restart) for action in done.values())


opponents: Final = st.builds(
    Opponent,
    first=st.booleans(),
    ready=st.integers(0, 85),
    turn=st.integers(5, 90),
    benched=st.booleans(),
    quits=st.none() | st.integers(1, 300),
)


@given(
    opponent=opponents,
    basic=st.integers(0, 4),
    closes=st.sets(st.integers(1, 600), max_size=3),
    wait=st.integers(0, 200),
)
def test_every_match_comes_to_its_end(
    opponent: Opponent, basic: int, closes: set[int], wait: int
) -> None:
    """Whatever the opponent does, and whenever the game closes, the bot plays the match out."""
    played: list[Match] = []
    bot, game = Bot(played.append, wait=wait, matches=1), Game(opponent, basic, closes)

    for now in range(3000):
        action = bot.step(now, game.look(now))
        if action == Stop():
            break
        game.take(now, action)
    else:
        pytest.fail("it never came to an end")

    result = Result.WON if game.won else Result.LOST
    assert [match.result for match in played] == [result if game.shown else Result.UNKNOWN]
    assert game.thanked or not game.shown or any(now >= game.over for now in closes)
    if game.surrendered:
        assert game.turn >= 0
        assert (
            opponent.benched
            or (opponent.first and opponent.turn < 90)
            or (game.over - game.turn >= wait)
        )


@given(opponent=opponents.filter(lambda them: them.quits is None), basic=st.integers(0, 4))
def test_it_never_waits_much_longer_than_told(opponent: Opponent, basic: int) -> None:
    """An opponent who doesn't quit costs the wait, and nobody who is really playing even that."""
    bot, game = Bot(lambda _: None, matches=1), Game(opponent, basic, set())

    for now in range(1000):
        action = bot.step(now, game.look(now))
        if action == Stop():
            break
        game.take(now, action)

    playing = opponent.benched or (opponent.first and opponent.turn < 79)
    assert game.surrendered
    assert game.over - game.turn <= (10 if playing else 80)
