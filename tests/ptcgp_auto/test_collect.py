"""Tests for collecting the rewards of missions, and the gifts."""

from typing import TYPE_CHECKING, Final

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ptcgp_auto.bot import Drag, Restart, Stop, Tap, Trouble
from ptcgp_auto.collect import Collector
from ptcgp_auto.screen import Seen, Sign
from tests.ptcgp_auto._collect import CollectGame
from tests.ptcgp_auto._game import AT, see

if TYPE_CHECKING:
    from collections.abc import Mapping
    from collections.abc import Set as AbstractSet

ALL: Final = {"daily": 2, "event": 1, "C0": 1, "B3": 1}
"""Something to collect in every place that has missions, in the order in which the bot does."""
END: Final = "nothing is left to collect"


def play(
    game: CollectGame, limit: int = 3_000, resume_after: float | None = None, every: int = 1
) -> list[str]:
    """
    Let the bot collect until it stops. What it does comes at the end of each look.

    :param game: The game.
    :param limit: How long it may take, in seconds.
    :param resume_after: How long it leaves the account to another device, if it comes back.
    :param every: How long each look takes, in seconds.
    :return: What it told, and why it stopped if it wasn't done.
    """
    told: list[str] = []
    bot = Collector(told.append, resume_after=resume_after)
    now, seen = 0, game.look(0)
    while not isinstance(action := bot.step(now, seen), Stop):
        assert now < limit, f"it never came to an end: {told}"
        now += every
        match action:
            case Restart(delay=delay):
                now += int(delay)
                game.take(now, action)
                seen = game.look(now)
            case _:
                now += int(action.seconds) if isinstance(action, Drag) else 0
                seen = game.look(now)  # the game hasn't reacted yet
                game.take(now, action)
    return [*told, action.reason] if action.reason else told


@pytest.fixture(name="bot")
def bot_fixture() -> Collector:
    """
    Make a bot that tells nobody anything.

    :return: The bot.
    """
    return Collector(lambda _: None)


def test_it_collects_the_missions_first_and_then_the_gifts() -> None:
    """It takes every reward there is, registers the new card and thanks whoever sent one."""
    game = CollectGame(ALL, ["items", "card", "new card"])

    told = play(game)

    assert game.done == [*ALL, "gifts", "registered", "thanked"]
    assert told == [
        *["took the rewards of missions"] * len(ALL),
        "took the gifts",
        "registered a new card",
        "sent thanks",
        END,
    ]


@pytest.mark.parametrize(
    "page",
    [
        *["title", "news", "home", "friends' tab", "event", "list", "group", "collections"],
        "expansions",
        *["gifts", "box", "card", "new card", "dex", "friends", "thanked"],
        *["pack", "pack card", "pack cards", "saved"],
    ],
)
def test_it_starts_on_any_page(page: str) -> None:
    """The user may have left the game anywhere."""
    game = CollectGame(ALL, ["items", "card"], page)

    assert play(game)[-1] == END
    assert not any(game.missions.values())
    assert not game.gifts
    assert not game.delays


def test_with_nothing_to_collect_it_looks_and_stops() -> None:
    """It says so, and nothing else."""
    game = CollectGame({})

    assert play(game, limit=120) == [END]
    assert not game.done


def test_a_page_that_loads_slowly_is_not_empty() -> None:
    """Until then it shows nothing but its ✕, which the missions once did for 6 seconds."""
    game = CollectGame(ALL, ["items"])
    game.loading = 9

    play(game, limit=500)

    assert game.done == [*ALL, "gifts"]


def test_a_card_alone_comes_without_a_box() -> None:
    """The box lists only items, so the page of the card is what shows that the claim worked."""
    game = CollectGame({}, ["card"])

    assert play(game) == ["took the gifts", "sent thanks", END]


def test_a_pack_among_the_gifts_is_opened() -> None:
    """The game opens it as soon as it is claimed, and waits until its cards were looked at."""
    game = CollectGame({}, ["items", "pack", "new card"])

    told = play(game)

    assert game.done == ["gifts", "opened", "registered", "thanked"]
    assert told == [
        *["took the gifts", "opened a pack", "registered a new card", "sent thanks"],
        END,
    ]


def test_a_pile_of_packs_is_no_reason_to_restart() -> None:
    """Each is a step further, however long all of them take."""
    game = CollectGame({}, ["pack"] * 30)

    play(game)

    assert game.done == ["gifts", *["opened"] * 30]
    assert not game.delays


def test_a_game_that_closed_on_a_pack_goes_on_after_the_restart() -> None:
    """It says twice that nothing was lost, and again after each start until that is read."""
    game = CollectGame({"daily": 1}, page="pack", closes={1})

    assert play(game)[-1] == END
    assert game.done == ["daily"]
    assert game.delays == [0]


def test_several_friends_are_thanked_at_once() -> None:
    """Yesterday's card may still be there, and the game asks once for all who sent one."""
    game = CollectGame({}, ["card", "card", "new card"])

    play(game)

    assert game.done == ["gifts", "registered", "thanked"]


def test_a_mission_that_a_card_completes_is_collected_too() -> None:
    """So it looks at everything again until there is nothing new."""
    game = CollectGame({"daily": 1}, ["card"])
    game.completes = "event"

    play(game)

    assert game.done == ["daily", "gifts", "thanked", "event"]


@pytest.mark.parametrize(("missions", "page"), [(ALL, "title"), ({"event": 1}, "list")])
def test_a_group_further_down_the_list_is_collected_too(
    missions: Mapping[str, int], page: str
) -> None:
    """The list doesn't show it, but the game opens it when the missions are opened again."""
    game = CollectGame(missions, page=page)
    game.hidden = {"event"}

    play(game)

    assert {*game.done} == {*missions}


@pytest.mark.parametrize(
    "due",
    [
        *[["C1"], ["B0"], ["B6"], ["B7"], ["A0"], ["A9"], ["several0"]],
        *[["C0", "C1"], ["B1", "B2"], ["several0", "C1", "B4", "A5"]],
    ],
    ids="+".join,
)
@pytest.mark.parametrize("hop", range(3))
def test_the_themed_collections_of_any_expansion_are_collected(due: list[str], hop: int) -> None:
    """They open with the newest expansion. The others are in a list, by series, which scrolls."""
    game = CollectGame(dict.fromkeys(due, 1))
    game.hop = hop

    assert play(game, limit=200)[-1] == END
    assert sorted(game.done) == sorted(due)
    assert not game.delays


def test_the_expansion_that_is_open_comes_before_the_others(bot: Collector) -> None:
    """The red dot of the others shows a moment before the button of this one is lit."""
    others, own = see(Sign.MORE, Sign.BACK), see(Sign.COMPLETE_ALL, Sign.MORE, Sign.BACK)

    done = [action for now in range(5) if (action := bot.step(now, own if now > 1 else others))]

    assert done == [Tap(AT[Sign.COMPLETE_ALL])]


@pytest.mark.parametrize("due", ["several0", "C1", "A9"])
def test_the_themed_collections_of_an_older_expansion_may_be_open(due: str) -> None:
    """Their list opens with the same series, and the red dot of a newer one is out of view."""
    game = CollectGame({due: 1}, page="collections")
    game.group = game.expansion = "B0"

    assert play(game, limit=1_000)[-1] == END
    assert game.done == [due]


@pytest.mark.parametrize("hop", range(3))
def test_a_mark_that_hops_is_seen_all_the_same(hop: int) -> None:
    """It does so every 3 seconds, and a single look can miss it for that long."""
    game = CollectGame(ALL)
    game.hop = hop

    play(game)

    assert game.done == [*ALL]


@pytest.mark.parametrize("every", [2, 4, 5])
@pytest.mark.parametrize("hop", range(3))
def test_a_slow_computer_collects_everything_too(every: int, hop: int) -> None:
    """Its next look begins as the tap lands, and still shows the page from before."""
    game = CollectGame(ALL, ["items", "pack", "card", "new card"])
    game.hop = hop

    play(game, every=every)

    assert game.done == [*ALL, "gifts", "opened", "registered", "thanked"]
    assert not game.delays


def test_a_list_that_is_slow_to_go_gets_time(bot: Collector) -> None:
    """The next page has its ↩ where the list has its ✕, which would close that page at once."""
    marked = Seen(see(Sign.MISSION_LIST).signs, places={Sign.DUE: ((855, 1467),)})
    bot.step(0, see(Sign.GIFTS))

    done = {now: action for now in range(1, 17) if (action := bot.step(now, marked))}

    assert done == {8: Tap((815, 1507)), 16: Tap(AT[Sign.MISSION_LIST])}


@pytest.mark.parametrize("news", [{"daily": -1}, {"C0": -1}, {"B3": -1}, {"daily": -1, "B3": -1}])
def test_a_mark_with_nothing_to_take_is_looked_at_and_gone(news: Mapping[str, int]) -> None:
    """The list keeps it until the missions are opened again, so only then is it sure."""
    assert play(CollectGame(news), limit=600) == [END]


def test_mere_news_does_not_hide_a_reward() -> None:
    """The first marks among the expansions may all have nothing to take."""
    game = CollectGame({"C1": -1, "B0": -1, "B1": -1, "B2": 1})

    assert play(game)[-1] == END
    assert game.done == ["B2"]
    assert not game.delays


def test_news_further_down_the_list_does_not_hide_a_reward() -> None:
    """The game opens the group with the news, so the list after it can't tell of the next one."""
    game = CollectGame({"daily": -1, "event": 1})
    game.hidden = {"daily", "event"}

    play(game)

    assert game.done == ["event"]


@pytest.mark.parametrize(
    "marked", [{"daily": -2}, {"C0": -2}, {"B3": -2}, {"B4": 1}], ids=lambda marked: str(*marked)
)
def test_a_mark_that_stays_is_no_reason_to_go_on(marked: Mapping[str, int]) -> None:
    """It tries, collects everything else, and says that something is left."""
    game = CollectGame({**marked, "event": 1}, ["items"])
    game.hidden = {"B4"}

    told = play(game, limit=1_500)

    assert game.done == ["event", "gifts"]
    assert told[-1] == f"{END}, except what the list of missions still marks"
    assert not game.delays


def test_missions_on_a_page_it_does_not_know_are_no_reason_to_go_on() -> None:
    """An event may bring one, and the game opens it each time. The gifts don't have to wait."""
    game = CollectGame({"daily": 1, "event": 1}, ["items"])
    game.strange = {"event"}

    told = play(game, limit=600)

    assert game.done == ["daily", "gifts"]
    assert told[-1] == f"{END}, except what the list of missions still marks"
    assert not game.delays


def test_what_is_marked_is_tried_again_once_there_is_something_new() -> None:
    """The mark was there before the card came, for something the bot couldn't find."""
    game = CollectGame({"B3": 1}, ["card"])
    game.hidden, game.completes = {"B3"}, "C0"

    play(game)

    assert game.done == ["gifts", "thanked", "C0"]


def test_no_single_lost_tap_costs_anything() -> None:
    """Whichever it is, the bot sees that nothing has happened, and does it again."""
    missions = {"event": 2, "C0": 1, "B3": 1}
    failed: dict[int, list[str]] = {}
    for lost in range(300):
        game = CollectGame(missions, ["pack", "new card"], page="list")
        game.mute = {lost}
        play(game)
        if game.done != [*missions, "gifts", "opened", "registered", "thanked"]:
            failed[lost] = game.done

    assert not failed


def test_a_button_gets_time_to_react(bot: Collector) -> None:
    """A second tap could land on whatever comes next."""
    done = [now for now in range(6) if bot.step(now, see(Sign.THANKS))]

    assert done == [0, 2, 4]


@pytest.mark.parametrize(("ribbon", "button"), [(596, 1030), (487, 1139), (270, 1356)])
def test_a_box_is_closed_wherever_its_button_is(bot: Collector, ribbon: int, button: int) -> None:
    """The more it lists, the higher its ribbon is and the lower its *OK*."""
    assert bot.step(0, Seen({Sign.ITEMS: (74, ribbon)})) == Tap((450, button))


def test_a_month_of_gifts_is_no_reason_to_restart() -> None:
    """Each new card is a step further, however long all of them take."""
    game = CollectGame({}, ["new card"] * 30)

    play(game)

    assert game.done == ["gifts", *["registered"] * 30, "thanked"]
    assert not game.delays


@pytest.mark.parametrize("sign", [Sign.RESUME, Sign.RESUME_SOLO])
def test_an_interrupted_battle_is_given_up(bot: Collector, sign: Sign) -> None:
    """The bot is here to collect, and nobody would play it."""
    assert bot.step(0, see(sign)) == Tap((255, 1065))


@pytest.mark.parametrize(
    "sign",
    [
        *[Sign.CONTINUE, Sign.EMBLEM, Sign.NEXT, Sign.FORFEIT, Sign.RETRY, Sign.OK],
        *[Sign.THANKS, Sign.TITLE, Sign.REVEAL, Sign.SAVED],
    ],
)
def test_a_button_in_the_way_is_tapped(bot: Collector, sign: Sign) -> None:
    """Whatever covers the way home goes away."""
    assert bot.step(0, see(sign)) == Tap(AT[sign])


def test_an_error_is_answered_ever_more_slowly(bot: Collector) -> None:
    """The connection may be gone for a while."""
    done = [now for now in range(60) if bot.step(now, see(Sign.RETRY))]

    assert done == [0, 5, 15, 35]


def test_a_lost_connection_is_waited_out_but_not_forever(bot: Collector) -> None:
    """The game reconnects by itself, or it has to be started again."""
    lost = see(Sign.OFFLINE, Sign.GIFTS)

    done = [(now, action) for now in range(400) if (action := bot.step(now, lost))]

    assert done == [(360, Restart("no progress for 6 min"))]


@pytest.mark.parametrize("page", ["title", "home"])
def test_another_device_that_logs_in_gets_the_account(page: str) -> None:
    """The user may want to play there."""
    game = CollectGame(ALL, page=page)
    game.logs_out = "event"

    assert play(game)[-1] == "another device logged in"
    assert game.done == ["daily", "event"]


def test_it_goes_on_after_another_device_has_logged_in() -> None:
    """It comes back for what is left."""
    game = CollectGame(ALL, ["items"])
    game.logs_out = "event"

    play(game, resume_after=180)

    assert game.delays == [180]
    assert game.done == [*ALL, "gifts"]


def test_it_looks_at_the_missions_again_after_another_device_has_logged_in() -> None:
    """Whoever played there may have completed some that the bot had already looked at."""
    game = CollectGame({})
    game.logs_out, game.completes = "gifts", "daily"

    play(game, resume_after=180)

    assert game.done == ["daily"]


def test_a_crash_does_not_show_that_the_last_tap_worked() -> None:
    """The news after the start have the same ✕ as the page that follows the thanks."""
    told: list[str] = []
    bot = Collector(told.append)
    bot.step(0, see(Sign.THANKS))

    assert isinstance(bot.step(100, Trouble.GAME_CLOSED), Restart)
    for now in range(200, 203):
        bot.step(now, see(Sign.CLOSE))

    assert not told


@given(
    closes=st.sets(st.integers(0, 300), max_size=3),
    mute=st.sets(st.integers(0, 300), max_size=60),
    blind=st.sets(st.integers(0, 300), max_size=60),
)
def test_it_collects_all_or_says_that_it_did_not_whatever_goes_wrong(
    closes: AbstractSet[int], mute: AbstractSet[int], blind: AbstractSet[int]
) -> None:
    """The game may close at any time, and any tap or look may be lost."""
    game = CollectGame(ALL, ["items", "pack", "card", "new card"], closes=closes)
    game.mute, game.blind = mute, blind

    told = play(game, limit=6_000)

    assert told[-1].startswith(END)
    assert any(game.missions.values()) == (told[-1] != END)
    assert not game.gifts
