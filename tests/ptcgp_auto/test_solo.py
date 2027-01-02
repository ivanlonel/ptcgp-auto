"""Tests for playing the solo battles: which battle, which deck, and when to stop."""

from dataclasses import replace
from math import inf
from typing import TYPE_CHECKING, Final

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ptcgp_auto.bot import Drag, Restart, Result, Stop, Tap, Trouble
from ptcgp_auto.screen import Seen, Sign
from ptcgp_auto.solo import RANDOM, STEP_UP, Battle, Solo
from tests.ptcgp_auto._game import AT, see
from tests.ptcgp_auto._solo import RandomGame, SoloGame

if TYPE_CHECKING:
    from collections.abc import Iterable
    from collections.abc import Set as AbstractSet

    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Point

OWN: Final = Tap((243, 1371))
"""What shows the player's own decks, before anything else is done there."""
UNTAGGED: Final = [False] * 5
PAGES: Final = ["title", "home", "battle menu", "solo menu", "list", "other list", "page"]
"""Where the user may have left the game."""


def decks(tag: Point) -> Seen:
    """
    Show the player's decks, one of them with the tag.

    :param tag: Where the tag is.
    :return: What is seen.
    """
    fixed = see(Sign.DECKS, Sign.CANCEL, Sign.CHOOSE).signs
    return Seen({**fixed, Sign.RECOMMENDED: tag}, places={Sign.RECOMMENDED: (tag,)})


def open_page(bot: Solo) -> None:
    """
    Let the bot open the page of the next battle, right before second 0.

    :param bot: The bot.
    """
    for now in range(-10, 0):
        bot.step(now, Seen({Sign.STEPS: (450, 91), Sign.OPEN: (793, 882)}))


def play(
    game: SoloGame,
    losses: float = inf,
    limit: int = 40_000,
    deck: int | None = None,
    resume_after: float | None = None,
    *,
    wins: float = inf,
) -> list[str]:
    """
    Let the bot play the game until it stops.

    :param game: The game.
    :param losses: After how many losses in a row it stops.
    :param limit: How long it may take, in seconds.
    :param deck: The number of the deck it is to play with, if not of its own choice.
    :param resume_after: How long it leaves the account to another device, if it comes back.
    :param wins: After how many wins it stops.
    :return: What it told, with each battle by its result.
    """
    told: list[str] = []
    series = RANDOM if isinstance(game, RandomGame) else STEP_UP

    def report(battle: Battle) -> None:
        told.append(battle.result)

    bot = Solo(series, report, told.append, losses, deck, wins=wins, resume_after=resume_after)
    now = 0
    while (action := bot.step(now, game.look(now))) != Stop():
        assert now < limit, f"it never came to an end: {told}"
        now += int(action.delay) if isinstance(action, Restart) else 0
        game.take(now, action)
        now += 1
    return told


@pytest.fixture(name="bot")
def bot_fixture() -> Solo:
    """
    Make a bot that tells nobody anything.

    :return: The bot.
    """
    return Solo(STEP_UP, lambda _: None, lambda _: None)


@pytest.mark.parametrize("page", PAGES)
def test_it_wins_the_whole_list_from_anywhere(page: str) -> None:
    """The user can start it on any screen, and it ends by itself."""
    game = SoloGame(12, [True], page=page)

    assert play(game) == ["won"] * 12 + ["all battles are won"]
    assert [battle for battle, _ in game.played] == list(range(12))


def test_a_battle_that_was_won_is_not_played_again() -> None:
    """Its page can still be opened, so the user may have left it open."""
    game = SoloGame(12, [True], page="page")
    game.won = 12

    assert play(game) == ["all battles are won"]
    assert not game.played


def test_a_lost_battle_that_it_did_not_start_is_not_tried_again() -> None:
    """The user may have been playing one that was won before."""
    game = SoloGame(12, [True], losses=[0], page="battle")
    game.won, game.auto, game.ends = 12, True, 100
    game.played.append((0, 0))

    assert play(game) == ["lost", "all battles are won"]


def test_a_page_that_opens_after_a_restart_is_closed(bot: Solo) -> None:
    """Somebody may have begun another battle on another device meanwhile."""
    open_page(bot)

    looks: list[Seen | Trouble] = [Trouble.GAME_CLOSED] * 30
    looks += [see(Sign.FIGHT, Sign.CLOSE)] * 3
    done = [bot.step(now, seen) for now, seen in enumerate(looks)]

    assert done[-1] == Tap(AT[Sign.CLOSE])


def test_a_page_that_opens_after_a_win_is_closed(bot: Solo) -> None:
    """The game shows the list then, so a stray tap opened it, maybe that of a won battle."""
    open_page(bot)

    looks = [Sign.MENU, Sign.WON, *[Sign.STEPS] * 3, *[Sign.FIGHT] * 3]
    done = [bot.step(now, see(sign, Sign.CLOSE)) for now, sign in enumerate(looks)]

    assert done[-1] == Tap(AT[Sign.CLOSE])


@pytest.mark.parametrize("deaf", [1, 2])
def test_a_swipe_that_is_lost_is_not_the_end_of_the_list(deaf: int) -> None:
    """Most battles are won by then, and only won ones show at the top."""
    game = SoloGame(12, [True])
    game.won, game.deaf = 6, deaf

    assert play(game) == ["won"] * 6 + ["all battles are won"]


def test_a_list_seen_again_after_trouble_is_not_at_its_end(bot: Solo) -> None:
    """The swipes went nowhere while the phone didn't answer."""
    won = see(Sign.STEPS, Sign.DONE, Sign.BATTLE_MENU)

    done = [bot.step(now, Trouble.NO_ANSWER if 10 <= now < 14 else won) for now in range(24)]

    assert Stop() not in done


def test_a_list_that_is_already_won_is_left_alone() -> None:
    """Nothing is played again: there is no reward for it."""
    game = SoloGame(12, [True])
    game.won = 12

    assert play(game) == ["all battles are won"]
    assert not game.played


def test_a_list_that_has_not_loaded_is_not_won(bot: Solo) -> None:
    """The game shows its title before the battles, and that must not end the bot."""
    loading = see(Sign.STEPS, Sign.BATTLE_MENU)

    done = [bot.step(now, loading) for now in range(60)]

    assert Stop() not in done


def test_a_list_is_only_at_its_end_if_a_scroll_changed_nothing(bot: Solo) -> None:
    """That it looks as it did before the last battle says nothing."""
    won = see(Sign.STEPS, Sign.DONE, Sign.BATTLE_MENU)
    battle = see(Sign.MENU)

    done = [bot.step(now, battle if 6 <= now < 9 else won) for now in range(37)]

    assert [now for now, action in enumerate(done) if action] == [5, 24, 28, 32, 36]
    assert done[32] != Stop()
    assert done[36] == Stop()


def test_the_decks_may_come_in_before_their_tags(bot: Solo) -> None:
    """They are looked at once all shows, or the one with the tag would be scrolled past."""
    assert bot.step(0, see(Sign.DECKS, Sign.CANCEL, Sign.CHOOSE)) is None


def test_the_list_is_searched_again_from_its_top(bot: Solo) -> None:
    """Whoever started the bot may have scrolled past the open battle."""
    locked = see(Sign.STEPS, Sign.BATTLE_MENU)

    done = [bot.step(now, locked) for now in range(30)]

    assert Tap(AT[Sign.BATTLE_MENU]) in done


def test_the_list_is_left_alone_while_it_only_flashes_by(bot: Solo) -> None:
    """After a loss the game opens the battle's page by itself, a few seconds later."""
    seen = Seen({Sign.STEPS: (450, 91), Sign.OPEN: (793, 882)}, places={Sign.OPEN: ((793, 882),)})

    assert [bot.step(now, seen) for now in range(5)] == [None] * 5
    assert bot.step(5, seen) == Tap((600, 782))


@pytest.mark.parametrize(
    ("tagged", "deck"),
    [
        ([True, True, True], 2),
        ([False, True, False, True, False], 1),
        ([False] * 20 + [True, False], 20),
        (UNTAGGED, 4),
    ],
    ids=["the offered one", "the first with the tag", "one far down", "none has the tag"],
)
def test_the_deck_is_one_the_game_recommends(tagged: list[bool], deck: int) -> None:
    """The offered one if it can be, and it is also kept when there is no better one."""
    game = SoloGame(1, tagged)

    play(game)

    assert game.played == [(0, deck)]
    assert game.opened == (not tagged[-1]), "it looks through them once at most"


def test_after_a_loss_the_next_recommended_deck_plays() -> None:
    """After the last comes the first again, until the battle is won."""
    tagged = [False] * 27
    for deck in (2, 3, 4, 19):
        tagged[deck] = True
    game = SoloGame(2, tagged, losses=range(5))

    assert play(game) == ["lost"] * 5 + ["won"] * 2 + ["all battles are won"]
    assert game.played == [(0, 2), (0, 3), (0, 4), (0, 19), (0, 2), (0, 3), (1, 3)]


def test_the_deck_is_looked_at_again_for_each_battle(bot: Solo) -> None:
    """The next opponent is another one, also when nobody saw how the last battle ended."""
    page = see(Sign.FIGHT, Sign.AUTO_ON, Sign.CLOSE)
    tagged = decks((160, 900))
    ticked = Seen({**tagged.signs, Sign.CHOSEN: (419, 912)}, places=tagged.places)
    open_page(bot)

    looks = [*[page] * 5, *[ticked] * 7, *[page] * 5, see(Sign.MENU), *[page] * 5]
    done = [action for now, seen in enumerate(looks) if (action := bot.step(now, seen))]

    deck = Tap((450, 1030))
    assert [action for action in done if action not in {OWN, Tap(AT[Sign.CHOOSE])}] == [
        *[deck, deck],
        *[Tap(AT[Sign.FIGHT])] * 2,
        *[deck, deck],
    ]


def test_two_decks_in_a_column_are_not_mixed_up() -> None:
    """The tick of the one that lost still shows, right above the tag of the next."""
    game = SoloGame(1, [False, False, True, False, True, False], losses=[0])

    play(game)

    assert game.played == [(0, 2), (0, 4)]


def test_the_decks_are_looked_at_anew_after_a_restart(bot: Solo) -> None:
    """They open at the top again, so what was tapped is elsewhere."""
    open_page(bot)
    page = see(Sign.FIGHT, Sign.AUTO_OFF, Sign.CLOSE)
    looks = [
        *[(now, page) for now in range(3)],
        *[(now, decks((160, 900))) for now in range(3, 12)],
        *[(now, page) for now in range(12, 16)],
        *[(now, decks((589, 400))) for now in range(16, 24)],
    ]

    done = [action for now, seen in looks if (action := bot.step(now, seen))]

    assert done[-1] == Tap((589, 460))


@pytest.mark.parametrize("tagged", [UNTAGGED, [False, False, True, False]])
def test_after_a_loss_the_same_deck_plays_if_there_is_no_other(tagged: list[bool]) -> None:
    """Luck may win the next one."""
    game = SoloGame(1, tagged, losses=[0, 1])

    assert play(game)[-1] == "all battles are won"
    assert len({deck for _, deck in game.played}) == 1


@pytest.mark.parametrize(
    ("lost", "told"),
    [
        ([0, 1, 2], ["lost", "lost", "lost", "lost 3 battles in a row"]),
        ([0, 1, 3, 4], ["lost", "lost", "won", "lost", "lost", "won", "all battles are won"]),
    ],
)
def test_it_can_stop_after_losses_in_a_row(lost: list[int], told: list[str]) -> None:
    """A win in between starts the count over."""
    assert play(SoloGame(2, [True, True], losses=lost), losses=3) == told


def test_one_loss_is_one_battle() -> None:
    """It says so without a plural."""
    game = SoloGame(1, [True], losses=[0])

    assert play(game, losses=1) == ["lost", "lost 1 battle in a row"]


def test_an_interrupted_battle_goes_on() -> None:
    """The game asks after a crash, and would count the battle as lost."""
    game = SoloGame(2, [True], closes={150})

    assert play(game) == ["won", "won", "all battles are won"]
    assert len(game.played) == 2


@pytest.mark.parametrize("game", [SoloGame(2, [True]), RandomGame()])
def test_a_game_that_closes_at_every_battle_needs_bluestacks_opened_again(game: SoloGame) -> None:
    """It happened for real: starting the game again only led to the next crash."""
    game.broken = True

    assert play(game)[-1].startswith("all ")


def test_another_device_that_logs_in_gets_the_account_after_the_battle() -> None:
    """It is played to its end, but the message comes before the page with the result."""
    told: list[str] = []
    bot = Solo(STEP_UP, lambda battle: told.append(battle.result), told.append)
    signs = [Sign.MENU, Sign.CONTINUE, Sign.TAKEN]

    done = [bot.step(now, see(sign)) for now, sign in enumerate(signs)]

    assert done == [None, Tap(AT[Sign.CONTINUE]), Stop("another device logged in")]
    assert told == [Result.UNKNOWN]


@pytest.mark.parametrize("game", [SoloGame(6, [True], losses=[2]), RandomGame(losses=[2])])
def test_it_goes_on_after_another_device_has_logged_in(game: SoloGame) -> None:
    """It plays the battle again whose result was lost, and counts each once."""
    game.logins = {1, 5}

    told = play(game, resume_after=180)

    assert game.delays == [180, 180]
    assert [told[0], told[4]] == ["unknown"] * 2
    shown = ["won" if won else "lost" for won in game.shown]
    assert [*told[1:4], *told[5:-1]] == shown
    assert told[-1].startswith("all ")


def test_a_battle_without_the_auto_battle_gets_it() -> None:
    """The user may have started it by hand, or a crash may have switched it off."""
    game = SoloGame(1, [True], page="battle")
    game.ends = 100
    game.played.append((0, 0))

    assert play(game) == ["won", "all battles are won"]


@pytest.mark.parametrize(
    "sign",
    [
        *[Sign.CONTINUE, Sign.EMBLEM, Sign.NEXT, Sign.FORFEIT, Sign.SAVED, Sign.RETRY],
        Sign.OK,
    ],
)
def test_a_button_in_the_way_is_tapped(bot: Solo, sign: Sign) -> None:
    """Whatever covers the way to the next battle goes away."""
    assert bot.step(0, see(sign)) == Tap(AT[sign])


def test_an_error_is_answered_ever_more_slowly(bot: Solo) -> None:
    """The connection may be gone for a while."""
    done = [now for now in range(60) if bot.step(now, see(Sign.RETRY))]

    assert done == [0, 5, 15, 35]


def test_a_pop_up_is_closed_but_not_the_battles_page(bot: Solo) -> None:
    """Both have the same ✕."""
    open_page(bot)
    page = see(Sign.FIGHT, Sign.AUTO_ON, Sign.SUITED, Sign.CLOSE)

    assert [bot.step(now, see(Sign.CLOSE)) for now in range(3)] == [
        None,
        None,
        Tap(AT[Sign.CLOSE]),
    ]
    assert [bot.step(now, page) for now in range(10, 13)] == [None, None, Tap(AT[Sign.FIGHT])]


def test_a_battle_may_take_its_time(bot: Solo) -> None:
    """50 turns take 20 minutes, and nothing in them tells the bot that it goes on."""
    battle = see(Sign.MENU)

    done = [now for now in range(2000) if bot.step(now, battle) is not None]

    assert done == [1800]


def test_a_menu_that_leads_nowhere_is_noticed_much_sooner(bot: Solo) -> None:
    """Six minutes are plenty outside a battle."""
    done = [bot.step(now, see(Sign.OFFLINE)) for now in range(400)]

    assert [now for now, action in enumerate(done) if action] == [360]
    assert isinstance(done[360], Restart)


def test_a_battle_says_how_long_it_took() -> None:
    """The user sees it on the screen, and the log has the seconds."""
    battles: list[Battle] = []
    bot = Solo(STEP_UP, battles.append, lambda _: None)
    for now, signs in [(10, [Sign.MENU]), (238, [Sign.WON]), (260, [Sign.STEPS])]:
        bot.step(now, see(*signs))

    assert battles == [Battle(result=Result.WON, seconds=228)]
    assert battles[0].story == "in 4 min"


def test_the_result_of_a_battle_it_never_saw_is_not_counted() -> None:
    """It belongs to whoever played it, and says nothing of the next one."""
    battles: list[Battle] = []
    bot = Solo(STEP_UP, battles.append, lambda _: None)
    signs = [Sign.LOST, Sign.NEXT, Sign.FIGHT, Sign.MENU, Sign.WON, Sign.STEPS]
    for now, sign in enumerate(signs):
        bot.step(now, see(sign))

    assert battles == [Battle(result=Result.WON, seconds=1)]


def test_a_battle_whose_result_it_never_saw_is_unknown() -> None:
    """The game may close right then. It is no win, no loss, and no end of the losses in a row."""
    told: list[str] = []
    bot = Solo(
        STEP_UP, lambda battle: told.append(f"{battle.result} {battle.story}"), told.append, 2
    )
    signs = [Sign.MENU, Sign.LOST, Sign.FIGHT, Sign.MENU, Sign.FIGHT, Sign.MENU, Sign.LOST]
    for now, sign in enumerate([*signs, *[Sign.FIGHT] * 3]):
        bot.step(now, see(sign))

    assert told == [
        "lost in 0 min",
        "unknown never saw the result",
        "lost in 0 min",
        "lost 2 battles in a row",
    ]


def test_a_long_battle_is_no_reason_to_restart(bot: Solo) -> None:
    """The time it took doesn't count against the way to the next one."""
    looks = [*[see(Sign.MENU)] * 1000, see(Sign.WON), see(Sign.STEPS), *[see(Sign.OFFLINE)] * 300]

    assert not any(bot.step(now, seen) for now, seen in enumerate(looks))


def test_the_way_back_to_a_battle_may_not_take_as_long_as_one(bot: Solo) -> None:
    """After a crash in it, a menu that leads nowhere is noticed as soon as at any other time."""
    looks: list[Seen | Trouble] = [
        see(Sign.MENU),
        *[Trouble.GAME_CLOSED] * 20,
        *[see(Sign.OFFLINE)] * 400,
    ]

    done = [now for now, seen in enumerate(looks) if bot.step(now, seen)]

    assert done == [15, 376]


@pytest.mark.parametrize("sign", [Sign.DECKS, Sign.STEPS])
def test_a_button_that_does_not_show_is_waited_for(bot: Solo, sign: Sign) -> None:
    """Something may cover it for a moment, and that must not end the bot."""
    done = [bot.step(now, see(sign)) for now in range(60)]

    assert not any(isinstance(action, Tap) for action in done if action != OWN)


def test_after_a_battle_it_is_impatient_again(bot: Solo) -> None:
    """Also when its result was never seen."""
    looks = [see(Sign.MENU), see(Sign.STEPS), *[see(Sign.OFFLINE)] * 400]

    done = [bot.step(now, seen) for now, seen in enumerate(looks)]

    assert [now for now, action in enumerate(done) if action] == [360]


def test_a_battle_shows_that_the_connection_is_back(bot: Solo) -> None:
    """The next error has nothing to do with the last one, and is answered at once."""
    for now in range(40):
        bot.step(now, see(Sign.RETRY))
    bot.step(40, see(Sign.MENU))

    assert bot.step(41, see(Sign.RETRY)) == Tap(AT[Sign.RETRY])


def test_a_battle_only_starts_when_the_switch_is_seen(bot: Solo) -> None:
    """While the page moves in, the switch may not show yet."""
    open_page(bot)
    page = see(Sign.FIGHT, Sign.SUITED, Sign.CLOSE)

    assert [bot.step(now, page) for now in range(5)] == [None] * 5


def test_a_scroll_is_slow(bot: Solo) -> None:
    """A quick swipe goes on by itself, past battles that would never be seen."""
    done: list[Action | None] = [
        bot.step(now, see(Sign.STEPS, Sign.BATTLE_MENU)) for now in range(10)
    ]

    assert [now for now, action in enumerate(done) if action] == [5, 9]
    assert done[5] == Drag((600, 1200), (600, 800), 2)


@given(
    battles=st.integers(1, 12),
    tagged=st.lists(st.booleans(), min_size=1, max_size=30),
    losses=st.sets(st.integers(0, 8), max_size=5),
    closes=st.sets(st.integers(1, 3000), max_size=4),
)
def test_every_battle_is_won_in_the_end(
    battles: int, tagged: list[bool], losses: set[int], closes: set[int]
) -> None:
    """Whatever decks there are, whichever battles are lost, and whenever the game closes."""
    game = SoloGame(battles, tagged, losses, closes)

    told = play(game)

    assert told[-1] == "all battles are won"
    assert game.won == battles
    assert told[:-1].count("won") <= battles
    assert told[:-1].count("lost") <= len(losses)
    if any(tagged):
        assert all(tagged[deck] for _, deck in game.played)
    if not closes:
        assert told.count("won") == battles


@pytest.mark.parametrize("tagged", [[False] * 27, [True] * 27], ids=["untagged", "tagged"])
@pytest.mark.parametrize("deck", [1, 2, 20, 26])
def test_the_deck_asked_for_plays(deck: int, tagged: list[bool]) -> None:
    """Whatever the game recommends, and after a loss too."""
    game = SoloGame(2, tagged, losses=[0])

    assert play(game, deck=deck) == ["lost", "won", "won", "all battles are won"]
    assert game.played == [(0, deck - 1), (0, deck - 1), (1, deck - 1)]
    assert game.opened == 1, "the game remembers it"


def test_the_deck_asked_for_may_be_the_offered_one() -> None:
    """Then there is nothing to choose."""
    game = SoloGame(1, UNTAGGED)

    play(game, deck=5)

    assert game.played == [(0, 4)]
    assert not game.opened


def test_a_deck_that_does_not_exist_ends_it() -> None:
    """With another one it would play on for hours, and not as asked."""
    game = SoloGame(1, UNTAGGED)

    assert play(game, deck=6) == ["there is no deck 6"]
    assert not game.played


@pytest.mark.parametrize("scroll", [0, 2000])
def test_the_deck_asked_for_is_found_from_among_the_decks(scroll: int) -> None:
    """The user may have left them open, and scrolled past it."""
    for game in SoloGame(1, UNTAGGED * 4), RandomGame(20):
        game.page, game.scroll = "decks", scroll

        play(game, deck=2)

        assert {deck for _, deck in game.played} == {1}


def test_one_look_that_misses_a_number_does_not_end_it() -> None:
    """The decks are looked at once more before the bot says that there is none."""
    for second in range(90):
        game = SoloGame(1, UNTAGGED * 4)
        game.blind = {second}

        assert play(game, deck=1) == ["won", "all battles are won"], second


def test_a_tap_that_is_lost_is_no_search_for_the_deck() -> None:
    """One look may still miss the number after that."""
    for lost in range(10, 22):
        for missed in range(10, 40):
            game = SoloGame(1, UNTAGGED * 4)
            game.mute, game.blind = {lost}, {missed}

            assert play(game, deck=1) == ["won", "all battles are won"], (lost, missed)


def test_the_decks_are_searched_twice_from_their_top() -> None:
    """Neither a search from further down counts, nor one twice because it took two taps to end."""
    for second in range(120):
        scrolled, stuck = SoloGame(1, UNTAGGED * 2), SoloGame(1, UNTAGGED * 2)
        scrolled.page, scrolled.scroll, scrolled.blind = "decks", 2000, {second}
        stuck.blind, stuck.mute = set(range(20, 35)), {second}

        assert play(scrolled, deck=1) == ["won", "all battles are won"], second
        assert play(stuck, deck=1) == ["won", "all battles are won"], second


def test_a_tap_on_the_deck_that_is_lost_is_made_up_for() -> None:
    """The battle's page shows which deck it is, before anything starts."""
    game = SoloGame(1, UNTAGGED)
    game.numb = 1

    play(game, deck=2)

    assert game.played == [(0, 1)]
    assert game.opened == 2


def test_decks_that_have_not_loaded_do_not_lack_one() -> None:
    """The title shows before them, and that must not end the bot."""
    bot = Solo(STEP_UP, lambda _: None, lambda _: None, deck=2)

    done = [bot.step(now, see(Sign.DECKS, Sign.CANCEL, Sign.CHOOSE)) for now in range(60)]

    assert Stop() not in done


@pytest.mark.parametrize("tagged", [[False] * 9, [False] * 8 + [True]], ids=["untagged", "tagged"])
def test_the_deck_asked_for_replaces_a_rental_one(tagged: list[bool]) -> None:
    """A rental deck has no number, and the decks open among the others for rent."""
    game = SoloGame(1, tagged)
    game.rental = True

    play(game, deck=6)

    assert game.played == [(0, 5)]


@pytest.mark.parametrize("deck", [None, 2])
def test_a_rental_deck_never_plays_whatever_goes_wrong(deck: int | None) -> None:
    """One tap may be lost, or the game close, at any time on the way."""
    for second in range(60):
        lost, closed = SoloGame(1, [False, True, False]), SoloGame(1, [False, True, False])
        lost.rental = closed.rental = True
        lost.mute, closed.closes = {second}, {second}

        play(lost, deck=deck, limit=400)
        play(closed, deck=deck, limit=500)

        assert lost.played == closed.played == [(0, 1)], second


def test_a_number_that_shows_late_does_not_open_the_decks_again() -> None:
    """The bot has just waited for one that a rental deck doesn't have."""
    game = SoloGame(1, UNTAGGED * 2)
    game.rental, game.late = True, 4

    play(game, deck=6, limit=9000)

    assert game.played == [(0, 5)]
    assert game.opened == 1


def test_a_number_that_something_covers_for_a_moment_is_waited_for() -> None:
    """The game shows that it is loading there, right after the battle was started."""
    bot = Solo(STEP_UP, lambda _: None, lambda _: None, deck=2)
    open_page(bot)
    page = see(Sign.FIGHT, Sign.AUTO_ON, Sign.CLOSE)
    shown = replace(page, decks={2: (358, 870)})

    done = [bot.step(now, shown if now % 7 == 3 else page) for now in range(60)]

    assert {action for action in done if action} == {Tap(AT[Sign.FIGHT])}


def test_a_recommended_deck_replaces_a_rental_one() -> None:
    """The user may have played with one, but the bot chooses among the user's own."""
    game = SoloGame(1, [False, True, False])
    game.rental = True

    play(game)

    assert game.played == [(0, 1)]


@pytest.mark.parametrize("page", PAGES)
def test_it_wins_all_rewards_of_the_random_battles_from_anywhere(page: str) -> None:
    """Each level until nothing is left to win in it, from the first one on."""
    game = RandomGame(page=page)

    told = play(game)

    assert told == ["won"] * (1 + 2 + 5 + 17) + ["all rewards are won"]
    levels = [level for level, _ in game.played]
    assert levels == [0] + [1] * 2 + [2] * 5 + [3] * 17


def test_a_random_level_is_played_until_it_is_won() -> None:
    """The points of lost battles count, but the first win pays, too."""
    game = RandomGame(losses=range(5))

    play(game)

    assert [level for level, _ in game.played][:7] == [0] * 6 + [1]


def test_a_random_battle_is_played_with_the_offered_deck() -> None:
    """The game recommends none, so the decks aren't even looked at. A loss changes nothing."""
    game = RandomGame(losses=[0, 3])

    play(game)

    assert {deck for _, deck in game.played} == {2}
    assert not game.opened


def test_a_random_battle_is_played_with_the_deck_asked_for() -> None:
    """After a loss, too."""
    game = RandomGame(decks=9, losses=[0, 3])

    play(game, deck=4)

    assert {deck for _, deck in game.played} == {3}


def test_random_battles_can_stop_after_losses_in_a_row() -> None:
    """Whatever their levels are."""
    game = RandomGame(losses=[1, 2])

    assert play(game, losses=2) == ["won", "lost", "lost", "lost 2 battles in a row"]


def test_random_levels_above_what_shows_are_not_forgotten() -> None:
    """The user may have scrolled down, and the last level finished before the others."""
    game = RandomGame(page="list")
    game.points, game.first = [0, 5, 15, 50], [False, True, True, True]
    game.scroll = 656

    assert play(game) == ["won", "all rewards are won"]
    assert [level for level, _ in game.played] == [0]


@pytest.mark.parametrize("level", range(4))
def test_one_look_that_misses_a_level_does_not_end_it(level: int) -> None:
    """The first two only show at the top of the list, and something may cover them there."""
    for second in range(90):
        game = RandomGame()
        game.points, game.first = [3, 5, 15, 50], [True] * 4
        game.points[level] -= 1
        game.blind = {second}

        assert play(game) == ["won", "all rewards are won"], second


@pytest.mark.parametrize("scroll", [0, 656])
def test_a_tap_that_is_lost_is_no_search_for_a_level(scroll: int) -> None:
    """Nor is a search that began further down, where the user had left the list."""
    for second in range(90):
        game = RandomGame(page="list" if scroll else "title")
        game.points, game.first = [2, 5, 15, 50], [True] * 4
        game.scroll = scroll
        game.mute, game.blind = {second}, {second} if scroll else {15}

        assert play(game) == ["won", "all rewards are won"], second


def test_a_tap_that_comes_twice_is_no_reason_to_search_for_ever() -> None:
    """On a slow computer the menu still shows after the first, and the second opens a level."""
    game = finished_game()
    game.doubled = True

    assert play(game) == ["all rewards are won"]


def test_levels_that_load_late_are_not_missed() -> None:
    """On a slow connection they may do so each time."""
    game = RandomGame()
    game.points, game.first = [2, 5, 15, 50], [True] * 4
    game.late = 7

    assert play(game) == ["won", "all rewards are won"]


def test_a_level_may_be_missed_before_and_after_a_battle() -> None:
    """Once in each search is not twice in one."""
    for second in range(235, 330):
        game = RandomGame()
        game.points, game.first = [2, 4, 15, 50], [True] * 4
        game.blind = {15, second}

        assert play(game) == ["won", "won", "all rewards are won"], second


@pytest.mark.parametrize("scroll", range(0, 660, 20))
def test_a_level_is_opened_wherever_it_shows(scroll: int) -> None:
    """The user may have left the list anywhere, with a level half covered."""
    game = RandomGame(page="list")
    game.scroll = scroll

    assert play(game, losses=1)[-1] == "all rewards are won"


@pytest.mark.parametrize("flash", [3, 6, 10])
def test_a_list_that_flashes_by_slowly_is_left_alone(flash: int) -> None:
    """A tap on it would be lost, and the level that is finished played again."""
    game = RandomGame()
    game.flash = flash

    assert len(play(game)) == 25 + 1


def test_a_level_that_a_lost_battle_finished_is_left_alone() -> None:
    """The game shows its page again, but there is nothing left to win."""
    game = RandomGame(losses=[0])
    game.points, game.first = [2, 5, 15, 50], [True] * 4

    assert play(game) == ["lost", "all rewards are won"]


@pytest.mark.parametrize("deaf", [1, 2])
def test_a_lost_swipe_is_not_the_end_of_the_random_list(deaf: int) -> None:
    """The first two levels are finished long before the others."""
    game = RandomGame()
    game.points, game.first = [3, 5, 14, 50], [True] * 4
    game.deaf = deaf

    assert play(game) == ["won", "all rewards are won"]


def test_a_random_list_that_has_not_loaded_is_not_won() -> None:
    """The game shows its title before the levels."""
    bot = Solo(RANDOM, lambda _: None, lambda _: None)

    done = [bot.step(now, see(Sign.RANDOMS, Sign.BATTLE_MENU)) for now in range(60)]

    assert Stop() not in done


@given(
    losses=st.sets(st.integers(0, 30), max_size=12),
    closes=st.sets(st.integers(1, 6000), max_size=4),
    lost_points=st.integers(0, 2),
    deck=st.none() | st.integers(1, 9),
)
def test_all_random_rewards_are_won_in_the_end(
    losses: set[int], closes: set[int], lost_points: int, deck: int | None
) -> None:
    """Whichever battles are lost, whenever the game closes, and whatever deck plays."""
    game = RandomGame(9, losses, closes, lost_points=lost_points)

    told = play(game, deck=deck)

    assert told[-1] == "all rewards are won"
    assert all(game.finished(level) for level in range(4))
    assert {number for _, number in game.played} == {8 if deck is None else deck - 1}


def test_it_plays_the_last_step_up_battle_on_for_the_wins_asked_for() -> None:
    """After a win the game shows the list, and only after a loss the battle's page again."""
    game = SoloGame(3, [True], losses=[2])
    game.won = 1

    told = play(game, wins=4)

    assert told == ["won", "won", "all battles are won, playing on", "lost", "won", "won"]
    assert [battle for battle, _ in game.played] == [1, 2, 2, 2, 2]
    assert game.picked == 4


def test_after_a_win_it_does_not_wait_for_the_battles_page() -> None:
    """The game stays on the list, also when the battle had been won before."""
    bot = Solo(STEP_UP, lambda _: None, lambda _: None, wins=2)
    won = replace(see(Sign.STEPS, Sign.DONE, Sign.BATTLE_MENU), places={Sign.DONE: ((721, 1197),)})

    looks = [*[won] * 18, see(Sign.MENU), see(Sign.WON, Sign.NEXT), *[won] * 6]
    done = [bot.step(now, seen) for now, seen in enumerate(looks)]

    assert done[17] == Tap((600, 1097))
    assert isinstance(done[-1], Drag)


def finished_game(
    losses: Iterable[int] = (), closes: AbstractSet[int] = frozenset()
) -> RandomGame:
    """
    Open a game whose random battles have paid everything.

    :param losses: Which battles are lost, counted from 0 as they are played.
    :param closes: When the game closes by itself.
    :return: The game.
    """
    game = RandomGame(losses=losses, closes=closes)
    game.points, game.first = [3, 5, 15, 50], [True] * 4
    return game


def test_it_plays_on_for_the_wins_asked_for() -> None:
    """An event can pay for every win at the last level, *Expert*, long after the game itself."""
    game = finished_game(losses=[1])

    assert play(game, wins=3) == ["all rewards are won, playing on", "won", "lost", "won", "won"]
    assert [level for level, _ in game.played] == [3] * 4
    assert game.picked == 1, "the game opens the page again by itself"


def test_it_wins_what_is_left_before_it_plays_on() -> None:
    """The game's own rewards are gone with the expansion."""
    game = finished_game()
    game.points[0] = 2

    assert play(game, wins=3) == ["won", "all rewards are won, playing on", "won", "won"]
    assert [level for level, _ in game.played] == [0, 3, 3]


def test_it_wins_a_level_that_it_missed_before_it_plays_on_again() -> None:
    """Another expansion can also bring new ones, and the list shows after a crash."""
    game = finished_game(closes={280})
    game.points[0], game.blind = 2, set(range(280))

    told = play(game, wins=3)

    playing_on = "all rewards are won, playing on"
    assert told == [playing_on, "won", "won", playing_on, "won"]
    assert [level for level, _ in game.played] == [3, 0, 3]


def test_it_goes_back_to_the_last_level_if_its_page_stays_away() -> None:
    """It goes by the list again then, and a tap that comes twice opens another level's page."""
    game = finished_game()
    game.doubled, game.flash = True, 1_000

    assert play(game, wins=3).count("won") == 3
    assert [level for level, _ in game.played] == [3] * 3


@pytest.mark.parametrize("deaf", [3, 6])
def test_it_does_not_play_on_where_a_lost_swipe_left_it(deaf: int) -> None:
    """Three in a row make the top of the list look like its end."""
    for game in (finished_game(), SoloGame(4, [True])):
        game.won, game.deaf = 4, deaf

        play(game, wins=2)

        assert [battle for battle, _ in game.played] == [3] * 2


def test_it_stops_at_the_wins_asked_for() -> None:
    """Also when there is something left to win."""
    assert play(RandomGame(losses=[0]), wins=2) == ["lost", "won", "won"]


def test_it_can_stop_after_losses_in_a_row_when_it_plays_on() -> None:
    """The wins may never come."""
    game = finished_game(losses=range(1, 9))

    told = play(game, losses=2, wins=2)

    assert told[1:] == ["won", "lost", "lost", "lost 2 battles in a row"]


@pytest.mark.parametrize("series", ["step-up", "random"])
@given(
    losses=st.sets(st.integers(0, 10), max_size=6),
    closes=st.sets(st.integers(1, 3000), max_size=4),
    wins=st.integers(1, 5),
)
def test_the_wins_asked_for_come_in_the_end(
    series: str, losses: set[int], closes: set[int], wins: int
) -> None:
    """Whichever battles are lost, and whenever the game closes."""
    game: SoloGame = finished_game(losses, closes)
    if series == "step-up":
        game = SoloGame(4, [False, True, True], losses, closes)
        game.won = 4

    assert play(game, wins=wins).count("won") == wins
    assert {level for level, _ in game.played} == {3}
