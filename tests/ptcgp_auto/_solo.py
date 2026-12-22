"""Stand in for the game's solo battles: their list, the decks, and battles it plays by itself."""

from typing import TYPE_CHECKING, Final

import pytest

from ptcgp_auto.bot import Drag, Restart, Tap, Trouble
from ptcgp_auto.screen import Seen, Sign
from tests.ptcgp_auto._game import AT, see

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Point

__all__ = ["SoloGame"]

MENUS: Final = {
    "title": [Sign.TITLE],
    "home": [Sign.BATTLE_TAB],
    "battle menu": [Sign.VERSUS, Sign.SOLO, Sign.BATTLE_MENU],
    "solo menu": [Sign.STEP_UP, Sign.BATTLE_MENU],
    "interrupted": [Sign.RESUME_SOLO],
    "splash": [Sign.CONTINUE],
}
LEADS: Final = {
    Sign.TITLE: ("home", 5),
    Sign.BATTLE_TAB: ("battle menu", 1),
    Sign.BATTLE_MENU: ("battle menu", 1),
    Sign.SOLO: ("solo menu", 1),
    Sign.STEP_UP: ("list", 1),
    Sign.CONTINUE: ("rewards", 1),
    Sign.CANCEL: ("page", 1),
    Sign.CLOSE: ("list", 1),
}
"""Where a tap leads, and how many seconds nothing shows on the way."""
ROW: Final = 600
"""How far one row of decks is below the other, in pixels."""
CARD: Final = 334
"""How far one battle is below the other."""


class SoloGame:  # pylint: disable=too-many-instance-attributes  # one per thing that happens in it
    """The game, from any page of its menus until every battle of the list is won."""

    def __init__(
        self,
        battles: int,
        tagged: Sequence[bool],
        losses: Iterable[int] = (),
        closes: AbstractSet[int] = frozenset(),
        page: str = "title",
    ) -> None:
        """
        Open the game.

        :param battles: How many battles the list has.
        :param tagged: Whether the game recommends each of the player's decks. The last is offered.
        :param losses: Which battles are lost, counted from 0 as they are played.
        :param closes: When the game closes by itself.
        :param page: What it shows first.
        """
        self.battles, self.tagged = battles, tagged
        self.losses, self.closes = set(losses), closes
        self.page, self.shows, self.scroll = page, 0, 0
        self.deck = self.marked = len(tagged) - 1
        self.won, self.auto, self.ends, self.left = 0, False, -1, 0
        self.victory, self.opened, self.deaf = False, 0, 0
        self.played: list[tuple[int, int]] = []
        """The battle and the deck of each one that was played, both counted from 0."""
        self.shown: list[bool] = []
        """Whether each result the game showed was a win."""

    def look(self, now: int) -> Seen | Trouble:
        """
        Show the screen.

        :param now: The time.
        :return: What is on it.
        """
        if now in self.closes:
            self.page, self.left = "closed", now
        if self.page == "closed":
            return Trouble.GAME_CLOSED
        self.pass_time(now)
        return Seen({}) if now < self.shows else self.show()

    def show(self) -> Seen:
        """
        Show the page that is open.

        :return: What is on it.
        """
        match self.page:
            case "list" | "list flashing by":
                return self.scrolled([Sign.STEPS, Sign.BATTLE_MENU], self.cards())
            case "decks":
                return self.scrolled([Sign.DECKS, Sign.CANCEL, Sign.CHOOSE], self.tiles())
            case "page":
                signs = [Sign.FIGHT, Sign.CLOSE, Sign.AUTO_ON if self.auto else Sign.AUTO_OFF]
                signs += [Sign.SUITED] if self.tagged[self.deck] else []
            case "battle":
                signs = [Sign.MENU] if self.auto else [Sign.MENU, Sign.MANUAL]
            case "rewards":
                signs = [Sign.WON if self.victory else Sign.LOST, Sign.NEXT]
            case page:
                signs = MENUS[page]
        return see(*signs)

    def scrolled(self, signs: Iterable[Sign], places: Mapping[Sign, list[Point]]) -> Seen:
        """
        Show a page that scrolls.

        :param signs: The signs that stay where they are.
        :param places: Where the others are, on the screen or off it.
        :return: What is seen of it.
        """
        spots = {sign: tuple(points) for sign, points in places.items() if points}
        first = {sign: points[0] for sign, points in spots.items()}
        fixed = {sign: AT[sign] for sign in signs}
        return Seen(fixed | first, places=spots, scene=bytes([self.scroll // 10 % 256] * 240))

    def cards(self) -> dict[Sign, list[Point]]:
        """
        Lay the list out.

        :return: Where the open battle and the ones that were won show.
        """
        top = 636 - self.scroll
        done = [(776, top + CARD * card + 233) for card in range(self.won)]
        opened = [(793, top + CARD * self.won + 246)] if self.won < self.battles else []
        return {
            Sign.DONE: [(x, y) for x, y in done if 649 <= y <= 1431],
            Sign.OPEN: [(x, y) for x, y in opened if 722 <= y <= 1378],
        }

    def tiles(self) -> dict[Sign, list[Point]]:
        """
        Lay the decks out, two in a row, after the place for a new one.

        :return: Where their tags and the tick of the chosen one show.
        """
        tops = [
            (429 * (slot % 2), 350 + ROW * (slot // 2) - self.scroll)
            for slot in range(1, len(self.tagged) + 1)
        ]
        tags = [(x + 160, y) for (x, y), tag in zip(tops, self.tagged, strict=True) if tag]
        x, y = tops[self.marked]
        return {
            Sign.RECOMMENDED: [(x, y) for x, y in tags if 331 <= y <= 1227],
            Sign.CHOSEN: [(x + 419, y + 12)] if 336 <= y + 12 <= 1302 else [],
        }

    def pass_time(self, now: int) -> None:
        """
        Let happen what needs no tap.

        :param now: The time.
        """
        if self.page == "list flashing by" and now >= self.shows + 3:
            self.page, self.auto, self.shows = "page", False, now + 1
        going_on = self.ends >= 0
        if self.page == "battle" and self.auto and now >= self.ends >= 0:
            self.end(won=len(self.played) - 1 not in self.losses)
            self.page, self.shows = "splash", now + 3
        elif going_on and self.page != "battle" and now - self.left > 120:
            self.ends = -1

    def end(self, *, won: bool) -> None:
        """
        End the battle.

        :param won: Whether it was won.
        """
        self.ends, self.victory = -1, won
        self.won += won

    def take(self, now: int, action: Action | None) -> None:
        """
        Take what the bot does.

        :param now: The time.
        :param action: What it does, if anything.
        """
        match action:
            case Restart():
                self.page, self.shows, self.left = "title", now + 40, now
            case Drag() if self.deaf:
                self.deaf -= 1
            case Drag((_, start), (_, end), seconds):
                assert seconds >= 2, "a quick swipe skips half a screen"
                rows = (len(self.tagged) + 2) // 2
                size = CARD * self.battles + 180 if "list" in self.page else ROW * rows
                self.scroll = max(0, min(self.scroll + start - end + 150, size - 860))
            case Tap(point):
                shown = self.look(now)
                assert isinstance(shown, Seen)
                signs = [sign for sign, place in AT.items() if place == point]
                assert not signs or signs[0] in shown.signs, f"{signs[0]} isn't there"
                self.tap(now, signs[0] if signs else None, point)
            case _:
                pass

    def tap(self, now: int, sign: Sign | None, point: Point) -> None:
        """
        Take a tap.

        :param now: The time.
        :param sign: The sign it is on, if it is on one that stays where it is.
        :param point: Where it is.
        """
        x, y = point
        match self.page, sign:
            case "list", None:
                card = (y + self.scroll - 636) // CARD
                assert card <= self.won, "that battle is locked"
                assert 600 <= y <= 1330, "something covers that place"
                self.page, self.auto, self.shows = "page", False, now + 1
            case "page", None:
                assert 820 <= y <= 1240, "the deck isn't there"
                self.opened += 1
                self.page, self.scroll, self.marked = "decks", 0, self.deck
            case "decks", None:
                assert 318 <= y <= 1320, "something covers that place"
                self.marked = 2 * ((y + self.scroll - 350) // ROW) + x // 450 - 1
            case "page", Sign.FIGHT:
                assert self.auto, "nobody would play it"
                self.played.append((self.won, self.deck))
                self.page, self.shows, self.ends = "battle", now + 13, now + 200
            case "page", Sign.AUTO_OFF:
                self.auto = True
            case "battle", Sign.MANUAL:
                self.auto = True
            case "decks", Sign.CHOOSE:
                self.deck, self.page, self.shows = self.marked, "page", now + 1
            case _, Sign.TITLE if self.ends >= 0:
                self.page, self.shows = "interrupted", now + 3
            case _, Sign.RESUME_SOLO:
                self.page, self.shows = ("battle", now + 8) if self.ends >= 0 else ("home", now)
            case "rewards", Sign.NEXT:
                self.shown.append(self.victory)
                self.shows = now + 1
                self.page = "list" if self.victory else "list flashing by"
                self.scroll = CARD * self.won if self.victory and self.won < self.battles else 0
            case _, Sign() if sign in LEADS:
                self.page, wait = LEADS[sign]
                self.shows, self.scroll = now + wait, 0
            case _:
                pytest.fail(f"{sign} is of no use on the {self.page}")
