"""Tests for reading the game's screen, on real screens blanked but for the areas the bot reads."""

import shutil
from pathlib import Path
from typing import Final

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from numpy.testing import assert_array_equal

from ptcgp_auto.screen import LANGUAGES, Image, Reader, Sign, decode, encode

SCREENS: Final = Path(__file__).parent / "screens"
SIGNS: Final = {
    "authentication": {Sign.OK},
    "battle_auto": {Sign.MENU},
    "battle_manual": {Sign.MENU, Sign.MANUAL, Sign.SECOND},
    "battle_menu": {Sign.VERSUS, Sign.SOLO, Sign.BATTLE_MENU},
    "card": {Sign.CONTINUE},
    "collections": {Sign.BACK},
    "collections_more": {Sign.BACK, Sign.MORE},
    "confirm": {Sign.CONFIRM, Sign.MENU, Sign.CLOCK},
    "decks": {Sign.DECKS, Sign.CANCEL, Sign.CHOOSE, Sign.RECOMMENDED},
    "decks_chosen": {Sign.DECKS, Sign.CANCEL, Sign.CHOOSE, Sign.RECOMMENDED, Sign.CHOSEN},
    "decks_further": {Sign.DECKS, Sign.CANCEL, Sign.CHOOSE},
    "decks_middle": {Sign.DECKS, Sign.CANCEL, Sign.CHOOSE},
    "decks_top": {Sign.DECKS, Sign.CANCEL, Sign.CHOOSE, Sign.CHOSEN},
    "emblem": {Sign.EMBLEM},
    "event": {Sign.START, Sign.BATTLE_MENU},
    "expansions": {Sign.EXPANSIONS, Sign.DUE, Sign.SERIES, Sign.CLOSE},
    "expansions_high": {Sign.EXPANSIONS, Sign.DUE, Sign.SERIES, Sign.CLOSE},
    "expansions_other": {Sign.EXPANSIONS, Sign.SERIES, Sign.CLOSE},
    "fight": {Sign.FIGHT, Sign.AUTO_OFF, Sign.CLOSE},
    "fight_auto": {Sign.FIGHT, Sign.AUTO_ON, Sign.SUITED, Sign.CLOSE},
    "forfeit": {Sign.FORFEIT},
    "friends": {Sign.THANKS, Sign.CLOSE},
    "gifts": {Sign.CLAIM_ALL, Sign.CLOSE},
    "gifts_none": {Sign.NO_GIFTS, Sign.CLOSE},
    "going_first": {Sign.SETUP, Sign.MENU},
    "going_second": {Sign.SETUP, Sign.SECOND, Sign.MENU},
    "home": {Sign.BATTLE_TAB, Sign.GIFTS},
    "interrupted": {Sign.RESUME},
    "interrupted_solo": {Sign.RESUME_SOLO},
    "items": {Sign.ITEMS},
    "items_many": {Sign.ITEMS},
    "items_sent": {Sign.ITEMS},
    "lost": {Sign.LOST},
    "missions": {Sign.COMPLETE_ALL, Sign.MISSION_GROUP, Sign.CLOSE},
    "missions_done": {Sign.MISSION_GROUP, Sign.CLOSE},
    "missions_list": {Sign.MISSION_LIST, Sign.CLOSE},
    "missions_list_collections": {Sign.MISSION_LIST, Sign.DUE, Sign.CLOSE},
    "missions_list_due": {Sign.MISSION_LIST, Sign.DUE, Sign.SERIES, Sign.CLOSE},
    "missions_list_event": {Sign.MISSION_LIST, Sign.DUE, Sign.SERIES, Sign.CLOSE},
    "missions_list_loading": {Sign.DUE, Sign.CLOSE},
    "moves_left": {Sign.END_ANYWAY, Sign.MENU, Sign.MANUAL},
    "moves_left_three": {Sign.END_ANYWAY, Sign.MENU, Sign.MANUAL},
    "no_connection": {Sign.RETRY},
    "no_connection_at_launch": {Sign.RETRY},
    "opponent_benched": {Sign.END_TURN, Sign.MENU, Sign.CLOCK},
    "our_turn": {Sign.END_TURN, Sign.MENU, Sign.CLOCK},
    "pack": {Sign.PACK},
    "pack_card": {Sign.REVEAL},
    "randoms": {Sign.RANDOMS, Sign.UNFINISHED, Sign.DONE, Sign.BATTLE_MENU},
    "randoms_end": {Sign.RANDOMS, Sign.UNFINISHED, Sign.BATTLE_MENU},
    "randoms_event": {Sign.RANDOMS, Sign.DONE, Sign.BATTLE_MENU},
    "randoms_event_end": {Sign.RANDOMS, Sign.DONE, Sign.BATTLE_MENU},
    "randoms_finished": {Sign.RANDOMS, Sign.DONE, Sign.BATTLE_MENU},
    "randoms_won": {Sign.RANDOMS, Sign.DONE, Sign.BATTLE_MENU},
    "ready": {Sign.BATTLE, Sign.SETUP, Sign.SECOND, Sign.MENU},
    "ready_dark_sleeve": {Sign.BATTLE, Sign.SETUP, Sign.SECOND, Sign.MENU},
    "register": {Sign.REGISTER},
    "registered": {Sign.NEXT},
    "saved_cards": {Sign.SAVED},
    "saved_items": {Sign.SAVED},
    "searching": {Sign.SEARCHING},
    "solo_menu": {Sign.STEP_UP, Sign.RANDOM, Sign.BATTLE_MENU},
    "splash": {Sign.CONTINUE},
    "steps": {Sign.STEPS, Sign.OPEN, Sign.UNFINISHED, Sign.DONE, Sign.BATTLE_MENU},
    "steps_won": {Sign.STEPS, Sign.UNFINISHED, Sign.DONE, Sign.BATTLE_MENU},
    "surrender": {Sign.SURRENDER, Sign.END_TURN, Sign.CLOCK},
    "taken": {Sign.TAKEN},
    "thanked": {Sign.CLOSE, Sign.WON},
    "thanks": {Sign.THANKS, Sign.CLOSE, Sign.WON},
    "their_turn": {Sign.MENU, Sign.CLOCK},
    "their_turn_blue_mat": {Sign.MENU, Sign.CLOCK},
    "title": {Sign.TITLE},
    "unstable": {Sign.OFFLINE, Sign.CLOCK},
    "versus_menu": {Sign.EVENT, Sign.BATTLE_MENU},
    "waiting": {Sign.MENU},
    "won": {Sign.WON, Sign.CONTINUE},
    "won_next": {Sign.WON, Sign.NEXT},
}
"""What a person sees on each test screen."""
READER: Final = Reader()
UNTIMED: Final = settings(deadline=None)
"""For reading many screens: a busy computer can need longer for one than Hypothesis allows."""


def screen(name: str, language: str = "pt-BR") -> Image:
    """
    Load a test screen.

    :param name: Its name.
    :param language: The game's language.
    :return: The screen.
    """
    return decode((SCREENS / language / f"{name}.png").read_bytes())


@pytest.mark.parametrize("language", {folder.name for folder in LANGUAGES.iterdir()} - {"common"})
def test_a_screen_shows_its_signs_and_no_other(language: str) -> None:
    """In every language, each screen the bot meets is told from all the others."""
    reader = Reader(language)
    names = {path.stem for path in (SCREENS / language).iterdir()}

    seen = {name: set(reader.read(screen(name, language)).signs) for name in names}

    assert seen == {name: SIGNS[name] for name in names}
    assert set().union(*seen.values()) == set(Sign), "a sign that is on none could be misplaced"


@pytest.mark.parametrize(
    ("name", "sign", "point"),
    [
        ("thanks", Sign.THANKS, (449, 1288)),
        ("interrupted", Sign.RESUME, (645, 1065)),
        ("interrupted_solo", Sign.RESUME_SOLO, (645, 1065)),
        ("forfeit", Sign.FORFEIT, (450, 1065)),
        ("title", Sign.TITLE, (450, 1368)),
        ("moves_left", Sign.END_ANYWAY, (646, 1046)),
        ("moves_left_three", Sign.END_ANYWAY, (646, 1142)),
        ("missions_done", Sign.MISSION_GROUP, (100, 1508)),
        ("missions_list", Sign.MISSION_LIST, (450, 1508)),
        ("gifts_none", Sign.NO_GIFTS, (450, 1508)),
        ("card", Sign.CONTINUE, (450, 1517)),
        ("registered", Sign.NEXT, (450, 1438)),
        ("collections_more", Sign.MORE, (728, 575)),
        ("pack_card", Sign.REVEAL, (450, 800)),
        ("saved_cards", Sign.SAVED, (450, 1065)),
        ("saved_items", Sign.SAVED, (450, 1065)),
    ],
    ids=[
        "a button",
        "a question",
        "a question in a solo battle",
        "a message",
        "the title",
        "a box with one line",
        "a box with three lines",
        "a page of missions, to their list",
        "the list of missions, back home",
        "the gifts, back home",
        "a card",
        "a card that is new",
        "all expansions with themed collections",
        "a card from a pack",
        "a message about cards",
        "a message about items, which is a little higher",
    ],
)
def test_a_tap_goes_where_it_works(name: str, sign: Sign, point: tuple[int, int]) -> None:
    """
    The middle of a button is safe.

    A question or a message is known by its text but answered on a button, and a tap on the title's
    logo isn't sure to start the game. The more lines a box has, the lower its button is.
    """
    assert READER.read(screen(name)).signs[sign] == point


@UNTIMED
@given(dx=st.integers(-12, 12), dy=st.integers(-12, 12))
def test_a_sign_a_little_off_its_place_is_tapped_where_it_is(dx: int, dy: int) -> None:
    """The game shifts some buttons by a few pixels as they come in."""
    shifted = np.roll(screen("thanks"), (dy, dx), axis=(0, 1))

    assert READER.read(shifted).signs[Sign.THANKS] == (449 + dx, 1288 + dy)


@pytest.mark.parametrize(("name", "dy"), [("splash", -4), ("card", 4)])
def test_a_text_with_two_places_is_found_a_little_off_both(name: str, dy: int) -> None:
    """It is 19 pixels lower under a card than on a result, and one sign stands for both."""
    assert Sign.CONTINUE in READER.read(np.roll(screen(name), dy, axis=0)).signs


def test_every_section_of_the_list_of_missions_shows_what_is_due() -> None:
    """An event puts its own on top, which moves the others down."""
    seen = READER.read(screen("missions_list_event"))

    assert Sign.MISSION_LIST in seen.signs
    assert seen.places[Sign.DUE] == ((422, 343), (422, 804))


def test_a_sign_elsewhere_is_not_that_sign() -> None:
    """The same words in another place belong to another screen."""
    shifted = np.roll(screen("thanks"), 60, axis=0)

    assert Sign.THANKS not in READER.read(shifted).signs


def test_a_button_that_says_something_else_is_not_that_button() -> None:
    """The same button with another text, which begins alike, does something else."""
    other = screen("event")
    other[:, 458:] = other[1222, 365]

    assert Sign.START not in READER.read(other).signs


def test_every_place_of_a_sign_that_scrolls_is_found() -> None:
    """They come in reading order, also when a row isn't quite level."""
    decks = screen("decks_chosen")
    tag = decks[700:750, 60:260].copy()
    decks[300:900, 60:860] = 0
    for y, x in ((848, 60), (850, 489), (352, 489), (350, 60)):
        decks[y : y + 50, x : x + 200] = tag

    seen = READER.read(decks)

    places = [(x // 429, round(y, -2)) for x, y in seen.places[Sign.RECOMMENDED]]
    assert places == [(0, 400), (1, 400), (0, 900), (1, 900)]
    assert seen.signs[Sign.RECOMMENDED] == seen.places[Sign.RECOMMENDED][0]


def test_only_signs_that_scroll_have_several_places() -> None:
    """A button that stays where it is has one."""
    assert READER.read(screen("decks")).places.keys() == {Sign.RECOMMENDED}


def test_a_locked_battle_is_not_open() -> None:
    """The game shows the rewards of a locked one pale, with half their contrast."""
    pale = screen("steps") // 2 + 120

    seen = READER.read(pale)

    assert Sign.STEPS in seen.signs
    assert Sign.OPEN not in seen.signs


@pytest.mark.parametrize(
    ("name", "levels"),
    [
        ("randoms", [1199]),
        ("randoms_end", [958]),
        ("randoms_finished", []),
        ("randoms_won", []),
        ("randoms_event", []),
        ("randoms_event_end", []),
    ],
    ids=[
        "1/1 and 1/2",
        "0/4, and 0/5 too low",
        "1/1 and 2/2",
        "4/4 and 5/5",
        "1/1, and 2/2 above an event's notice",
        "4/4, and 5/5 half behind an event's notice",
    ],
)
def test_a_level_with_a_full_counter_is_finished(name: str, levels: list[int]) -> None:
    """The tick isn't enough: the game shows it once the level was won."""
    places = READER.read(screen(name)).places.get(Sign.UNFINISHED, ())

    assert [y for _, y in places] == pytest.approx(levels, abs=3)


def test_a_level_that_was_never_won_is_not_finished() -> None:
    """The points of lost battles can fill its counter, but the first win still pays."""
    unwon = screen("randoms_finished")
    unwon[:1000, 600:] = 0

    assert [y for _, y in READER.read(unwon).places[Sign.UNFINISHED]] == pytest.approx(
        [866], abs=3
    )


def test_a_tick_shows_beside_the_handle_of_the_list() -> None:
    """For some seconds after a scroll the game shows one, which can hide the end of a tick."""
    scrolled = screen("randoms_finished")
    scrolled[:, 785:] = 245

    assert Sign.UNFINISHED not in READER.read(scrolled).signs


def test_the_last_level_can_be_unfinished_behind_the_notice_of_an_event() -> None:
    """It can't be scrolled any higher, and the notice never goes away."""
    counter = np.s_[1190:1250, 446:484]
    left = screen("randoms_event_end")
    left[counter] = left[counter][:, ::-1].copy()  # makes a 2 of the first 5

    assert READER.read(left).places[Sign.UNFINISHED] == ((405, 1216),)


def test_a_level_behind_the_notice_of_an_event_is_left_for_another_look() -> None:
    """Its counter shines through, but its tick can't be told."""
    lower = screen("randoms_finished")
    lower[660:1360] = lower[600:1300].copy()
    lower[1226:1306, 600:] = 245

    assert Sign.UNFINISHED not in READER.read(lower).signs


def test_a_level_in_the_shadow_above_the_list_is_left_for_another_look() -> None:
    """Its tick can't be seen there, so it may be finished."""
    shaded = screen("randoms_end")
    shaded[598:1180] = shaded[898:1480].copy()  # the counter that was at 967 is now at 667
    shaded[1180:1480] = 245

    places = READER.read(shaded).places.get(Sign.UNFINISHED, ())

    assert [y for _, y in places] == pytest.approx([992], abs=3)


def test_a_level_whose_counter_has_not_loaded_is_not_finished() -> None:
    """Two numbers that aren't there are not the same."""
    loading = screen("randoms_finished")
    loading[:, 440:560] = 245

    assert len(READER.read(loading).places[Sign.UNFINISHED]) == 2


@pytest.mark.parametrize(
    ("name", "numbers"),
    [
        ("decks_top", {1, 2, 3}),
        ("decks_middle", {4, 5, 6, 7}),
        ("decks_further", {8, 9, 10, 11}),
        ("decks_chosen", {26, 27}),
        ("fight", {17}),
        ("fight_auto", {6}),
        ("event", set()),
    ],
)
def test_the_numbers_of_the_decks_are_read(name: str, numbers: set[int]) -> None:
    """Among the player's decks, and on a battle's page, where they are smaller."""
    assert READER.read(screen(name)).decks.keys() == numbers


@UNTIMED
@given(shift=st.integers(-500, 500))
def test_a_deck_is_never_taken_for_another(shift: int) -> None:
    """Wherever the decks have scrolled to: a number that is cut off isn't read at all."""
    decks = screen("decks_middle")
    decks[318:1320] = np.roll(decks[318:1320], shift, axis=0)

    seen = READER.read(decks).decks

    assert seen.keys() <= {4, 5, 6, 7}
    assert all((x > 450) == number % 2 for number, (x, _) in seen.items())


@pytest.mark.parametrize(("shift", "same"), [(0, True), (60, False), (-60, False)])
def test_a_list_that_scrolled_is_told_from_one_at_its_end(shift: int, *, same: bool) -> None:
    """A drag at the end of a list changes nothing but, at most, a shade."""
    before, after = screen("steps_won"), screen("steps_won") + 1
    after[620:1300] = np.roll(after[620:1300], shift, axis=0)

    assert READER.read(before).shows_the_same(READER.read(after)) is same


def test_a_counter_is_read_above_the_notice_of_an_event() -> None:
    """For a moment of each pulse, one of its numbers shows through the notice, not the other."""
    seen = screen("randoms_event_end")
    seen[1226:1236, 446:484] = seen[1216:1226, 446:484]

    assert Sign.UNFINISHED not in READER.read(seen).signs


def test_a_list_at_its_end_is_told_while_the_notice_of_an_event_pulses() -> None:
    """It gets paler and darker every other second, whether or not the list scrolls below it."""
    darker, paler = screen("randoms_event_end"), screen("randoms_event_end")
    paler[1226:1306] = paler[1226:1306] // 2 + 120

    assert READER.read(darker).shows_the_same(READER.read(paler))


@pytest.mark.parametrize(
    ("name", "benched"),
    [("our_turn", False), ("their_turn_blue_mat", False), ("opponent_benched", True)],
)
def test_the_opponents_bench_is_seen(name: str, *, benched: bool) -> None:
    """A Pokémon on the opponent's bench shows by its health bar, not by any bright colour."""
    assert READER.read(screen(name)).benched is benched


@UNTIMED
@given(colour=st.tuples(*[st.integers(0, 255)] * 3))
def test_a_plain_screen_shows_nothing(colour: tuple[int, int, int]) -> None:
    """A fade to one colour is no sign, whatever the colour."""
    assert not READER.read(np.full((1600, 900, 3), colour, np.uint8)).signs


@UNTIMED
@given(seed=st.integers(0, 2**32 - 1))
def test_noise_shows_nothing(seed: int) -> None:
    """A picture of anything else is no sign."""
    noise = np.random.default_rng(seed).integers(0, 256, (1600, 900, 3), np.uint8)

    assert not READER.read(noise).signs


def test_a_screen_on_its_side_shows_nothing() -> None:
    """Another app can turn the screen: that isn't the game, and it must not stop the bot."""
    seen = READER.read(np.rot90(screen("event")))

    assert not seen.signs
    assert not seen.benched


def test_a_language_without_a_sign_is_refused(tmp_path: Path) -> None:
    """A new language says at once which of its pictures is missing."""
    shutil.copytree(LANGUAGES, tmp_path, dirs_exist_ok=True)
    places = tmp_path / "pt-BR" / "signs.toml"
    text = places.read_text(encoding="utf-8")
    places.write_text(text.replace("[thanks]", "[won_twice]"), encoding="utf-8")

    with pytest.raises(ValueError, match="won_twice"):
        Reader(languages=tmp_path)

    places.write_text(text[: text.index("[thanks]")], encoding="utf-8")

    with pytest.raises(ValueError, match="thanks, title, versus, won"):
        Reader(languages=tmp_path)


@pytest.mark.parametrize("content", [b"", b"not a picture"])
def test_a_broken_picture_is_refused(tmp_path: Path, content: bytes) -> None:
    """A file that isn't a picture is named, instead of a sign that is never seen."""
    shutil.copytree(LANGUAGES, tmp_path, dirs_exist_ok=True)
    (tmp_path / "pt-BR" / "thanks.png").write_bytes(content)

    with pytest.raises(ValueError, match=r"thanks\.png"):
        Reader(languages=tmp_path)


@pytest.mark.parametrize("until", ["[780, 1400]", "[828, 705]", "[901, 1400]"])
def test_a_place_too_small_for_its_picture_is_refused(tmp_path: Path, until: str) -> None:
    """A sign that scrolls would never be found there."""
    shutil.copytree(LANGUAGES, tmp_path, dirs_exist_ok=True)
    places = tmp_path / "pt-BR" / "signs.toml"
    text = places.read_text(encoding="utf-8")
    places.write_text(text.replace("[828, 1400]", until), encoding="utf-8")

    with pytest.raises(ValueError, match=r"open\.png"):
        Reader(languages=tmp_path)


@pytest.mark.parametrize("place", ["[1264, 392]", "[392, 1590]"])
def test_a_place_off_the_screen_is_refused(tmp_path: Path, place: str) -> None:
    """Swapped coordinates are named, instead of an error at every look."""
    shutil.copytree(LANGUAGES, tmp_path, dirs_exist_ok=True)
    places = tmp_path / "pt-BR" / "signs.toml"
    text = places.read_text(encoding="utf-8")
    places.write_text(text.replace("[392, 1264]", place), encoding="utf-8")

    with pytest.raises(ValueError, match=r"thanks\.png"):
        Reader(languages=tmp_path)


def test_a_screenshot_survives_being_written(tmp_path: Path) -> None:
    """It is read back as it was, wherever it is: OpenCV itself can't write below *João*."""
    folder = tmp_path / "João"
    folder.mkdir()
    (folder / "screen.png").write_bytes(encode(screen("thanks")))

    assert_array_equal(decode((folder / "screen.png").read_bytes()), screen("thanks"))
