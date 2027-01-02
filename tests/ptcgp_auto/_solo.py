"""Stand in for the game's solo battles: their lists, the decks, and battles it plays by itself."""

from dataclasses import replace
from typing import TYPE_CHECKING, ClassVar, Final, override

import pytest

from ptcgp_auto.bot import Drag, Restart, Tap, Trouble
from ptcgp_auto.screen import Seen, Sign
from tests.ptcgp_auto._game import AT, see, touched

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Point

__all__ = ["RandomGame", "SoloGame"]

MENUS: Final = {
    "title": [Sign.TITLE],
    "home": [Sign.BATTLE_TAB],
    "battle menu": [Sign.VERSUS, Sign.SOLO, Sign.BATTLE_MENU],
    "solo menu": [Sign.STEP_UP, Sign.RANDOM, Sign.BATTLE_MENU],
    "interrupted": [Sign.RESUME_SOLO],
    "splash": [Sign.CONTINUE],
    "taken": [Sign.TAKEN],
}
LEADS: Final = {
    Sign.TITLE: ("home", 5),
    Sign.BATTLE_TAB: ("battle menu", 1),
    Sign.BATTLE_MENU: ("battle menu", 1),
    Sign.SOLO: ("solo menu", 1),
    Sign.CONTINUE: ("rewards", 1),
    Sign.CANCEL: ("page", 1),
    Sign.CLOSE: ("list", 1),
}
"""Where a tap leads, and how many seconds nothing shows on the way."""
ROW: Final = 600
"""How far one row of decks is below the other, in pixels."""
CARD: Final = 334
"""How far one battle is below the other."""
LEVELS: Final = ((3,), (3, 5), (3, 5, 10, 15), (10, 20, 30, 40, 50))
"""How many points each reward of a level of random battles takes."""


class SoloGame:  # pylint: disable=too-many-instance-attributes  # one per thing that happens in it
    """The game, from any page of its menus until every battle of the list is won."""

    TITLES: ClassVar[Mapping[str, Sign]] = {"list": Sign.STEPS, "other list": Sign.RANDOMS}
    BUTTONS: ClassVar[Mapping[Sign, str]] = {Sign.STEP_UP: "list", Sign.RANDOM: "other list"}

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
        self.victory, self.opened, self.deaf, self.numb = False, 0, 0, 0
        self.card, self.flash = 0, 3
        self.picked = 0
        """How often a battle was chosen from the list."""
        self.rental, self.own = False, True
        self.blind: AbstractSet[int] = frozenset()
        """When a look misses the flags of the levels and the numbers of the decks."""
        self.mute: AbstractSet[int] = frozenset()
        """When a tap is lost."""
        self.logins: AbstractSet[int] = frozenset()
        """Which battles another device's login costs their result, counted from 1 as played."""
        self.broken = False
        """Whether it closes whenever a battle loads, until BlueStacks is opened again."""
        self.delays: list[float] = []
        """How long the bot waited before each restart."""
        self.late = 0
        """How many seconds a page shows without its numbers and levels."""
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
        if now in self.closes or (self.broken and self.page == "battle"):
            self.page, self.left = "closed", now
        if self.page == "closed":
            return Trouble.GAME_CLOSED
        self.pass_time(now)
        if now < self.shows:
            return Seen({})
        seen = self.show()
        late = now < self.shows + self.late
        if now not in self.blind and not late:
            return seen
        signs, places = dict(seen.signs), dict(seen.places)
        for sign in [Sign.UNFINISHED, Sign.DONE] if late else [Sign.UNFINISHED]:
            signs.pop(sign, None)
            places.pop(sign, None)
        return replace(seen, signs=signs, places=places, decks={})

    def show(self) -> Seen:
        """
        Show the page that is open.

        :return: What is on it.
        """
        match self.page:
            case "list" | "list flashing by":
                return self.scrolled([self.TITLES["list"], Sign.BATTLE_MENU], self.cards())
            case "other list":
                signs = [self.TITLES["other list"], Sign.BATTLE_MENU]
            case "decks":
                seen = self.scrolled(
                    [Sign.DECKS, Sign.CANCEL, Sign.CHOOSE], self.tiles() if self.own else {}
                )
                return replace(seen, decks=self.numbers() if self.own else {})
            case "page":
                signs = [Sign.FIGHT, Sign.CLOSE, Sign.AUTO_ON if self.auto else Sign.AUTO_OFF]
                if self.rental:
                    return see(*signs)
                signs += [Sign.SUITED] if self.tagged[self.deck] else []
                return replace(see(*signs), decks={self.deck + 1: (358, 870)})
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
        done = [(721, top + CARD * card + 211) for card in range(self.won)]
        opened = [(793, top + CARD * self.won + 246)] if self.won < self.battles else []
        return {
            Sign.DONE: [(x, y) for x, y in done if 627 <= y <= 1453],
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
        x, y = tops[self.marked] if self.marked >= 0 else (0, 0)
        return {
            Sign.RECOMMENDED: [(x, y) for x, y in tags if 331 <= y <= 1227],
            Sign.CHOSEN: [(x + 419, y + 12)] if 336 <= y + 12 <= 1302 else [],
        }

    def numbers(self) -> dict[int, Point]:
        """
        Lay the decks' numbers out.

        :return: Where the numbers show that can be read whole.
        """
        spots = {
            slot: (429 * (slot % 2) + 115, 419 + ROW * (slot // 2) - self.scroll)
            for slot in range(1, len(self.tagged) + 1)
        }
        return {number: (x, y) for number, (x, y) in spots.items() if 362 <= y <= 1276}

    def pass_time(self, now: int) -> None:
        """
        Let happen what needs no tap.

        :param now: The time.
        """
        if self.page == "list flashing by" and now >= self.shows + self.flash:
            self.page, self.auto, self.shows = "page", False, now + 1
        going_on = self.ends >= 0
        if self.page == "battle" and self.auto and now >= self.ends >= 0:
            if len(self.played) in self.logins:
                self.page, self.ends = "taken", -1
            else:
                self.end(won=len(self.played) - 1 not in self.losses)
                self.page = "splash"
            self.shows = now + 3
        elif going_on and self.page != "battle" and now - self.left > 120:
            self.ends = -1

    def end(self, *, won: bool) -> None:
        """
        End the battle.

        :param won: Whether it was won.
        """
        self.ends, self.victory = -1, won
        self.won += won and self.card == self.won

    def take(self, now: int, action: Action | None) -> None:
        """
        Take what the bot does.

        :param now: The time.
        :param action: What it does, if anything.
        """
        match action:
            case Restart(delay=delay, bluestacks=bluestacks):
                self.delays.append(delay)
                self.broken &= not bluestacks
                self.page, self.shows, self.left = "title", now + 40, now
            case Drag() if self.deaf:
                self.deaf -= 1
            case Drag((_, start), (_, end), seconds):
                assert seconds >= 2, "a quick swipe skips half a screen"
                rows = (len(self.tagged) + 2) // 2
                size = CARD * self.battles + 180 if "list" in self.page else ROW * rows
                self.scroll = max(0, min(self.scroll + start - end + 150, size - 860))
            case Tap(point) if now not in self.mute:
                self.tap(now, touched(point, self.look(now)), point)
            case _:
                pass

    def tap(self, now: int, sign: Sign | None, point: Point) -> None:
        """
        Take a tap.

        :param now: The time.
        :param sign: The sign it is on, if it is on one that stays where it is.
        :param point: Where it is.
        """
        match self.page, sign:
            case _, None:
                self.touch(now, point)
            case "page", Sign.FIGHT:
                assert self.auto, "nobody would play it"
                self.played.append((self.card, self.deck))
                self.page, self.shows, self.ends = "battle", now + 13, now + 200
            case ("page", Sign.AUTO_OFF) | ("battle", Sign.MANUAL):
                self.auto = True
            case "decks", Sign.CHOOSE:
                if self.marked >= 0:
                    self.deck, self.rental = self.marked, False
                self.page, self.shows = "page", now + 1
            case _, Sign.TITLE if self.ends >= 0:
                self.page, self.shows = "interrupted", now + 3
            case _, Sign.RESUME_SOLO:
                self.page, self.shows = ("battle", now + 8) if self.ends >= 0 else ("home", now)
            case "rewards", Sign.NEXT:
                self.shown.append(self.victory)
                self.shows = now + 1
                self.leave_result()
            case _, Sign() if sign in self.BUTTONS:
                self.page, self.shows, self.scroll = self.BUTTONS[sign], now + 1, 0
            case _, Sign() if sign in LEADS:
                self.page, wait = LEADS[sign]
                self.shows = now + wait
                if sign is not Sign.CLOSE:  # the list is still where it was
                    self.scroll = 0
            case _:
                pytest.fail(f"{sign} is of no use on the {self.page}")

    def touch(self, now: int, point: Point) -> None:
        """
        Take a tap on something that scrolls, or on the deck of a battle's page.

        :param now: The time.
        :param point: Where it is.
        """
        x, y = point
        match self.page:
            case "list":
                self.card = (y + self.scroll - 636) // CARD
                assert self.card <= self.won, "that battle is locked"
                assert 600 <= y <= 1330, "something covers that place"
                self.picked += 1
                self.page, self.auto, self.shows = "page", False, now + 1
            case "page":
                assert 820 <= y <= 1240, "the deck isn't there"
                self.opened += 1
                self.page, self.scroll, self.own = "decks", 0, not self.rental
                self.marked = -1 if self.rental else self.deck
            case "decks" if point == (243, 1371):
                self.own = True
            case "decks":
                assert 318 <= y <= 1320, "something covers that place"
                if self.numb:
                    self.numb -= 1
                else:
                    self.marked = 2 * ((y + self.scroll - 350) // ROW) + x // 450 - 1
            case _:
                pytest.fail(f"nothing is at {point} on the {self.page}")

    def leave_result(self) -> None:
        """Go where the game goes after a battle."""
        self.page = "list" if self.victory else "list flashing by"
        self.scroll = CARD * self.won if self.victory and self.won < self.battles else 0


class RandomGame(SoloGame):
    """The game's random battles, until every level has paid all its rewards."""

    TITLES: ClassVar[Mapping[str, Sign]] = {"list": Sign.RANDOMS, "other list": Sign.STEPS}
    BUTTONS: ClassVar[Mapping[Sign, str]] = {Sign.STEP_UP: "other list", Sign.RANDOM: "list"}

    def __init__(
        self,
        decks: int = 3,
        losses: Iterable[int] = (),
        closes: AbstractSet[int] = frozenset(),
        page: str = "title",
        lost_points: int = 1,
    ) -> None:
        """
        Open the game.

        :param decks: How many decks the player has. The game recommends none.
        :param losses: Which battles are lost, counted from 0 as they are played.
        :param closes: When the game closes by itself.
        :param page: What it shows first.
        :param lost_points: How many points the player still gets in a lost battle.
        """
        super().__init__(len(LEVELS), [False] * decks, losses, closes, page)
        self.lost_points = lost_points
        self.won = len(LEVELS)  # so that none is locked
        self.points, self.first = [0] * len(LEVELS), [False] * len(LEVELS)
        self.doubled = False
        """Whether the tap that opens the list comes twice, and so lands on a level, too."""

    def finished(self, level: int) -> bool:
        """
        Tell whether a level has paid all its rewards.

        :param level: The level, counted from 0.
        :return: Whether it has.
        """
        return self.first[level] and self.points[level] >= LEVELS[level][-1]

    @override
    def cards(self) -> dict[Sign, list[Point]]:
        tops = [636 - self.scroll + CARD * level for level in range(len(LEVELS))]
        flags = [(405, top + 230) for level, top in enumerate(tops) if not self.finished(level)]
        ticks = [(721, top + 211) for top, first in zip(tops, self.first, strict=True) if first]
        return {
            Sign.DONE: [(x, y) for x, y in ticks if 627 <= y <= 1453],
            Sign.UNFINISHED: [(x, y) for x, y in flags if 683 <= y <= 1221],
        }

    @override
    def tap(self, now: int, sign: Sign | None, point: Point) -> None:
        super().tap(now, sign, point)
        if self.doubled and sign is Sign.RANDOM:
            self.touch(now, (235, 1245))

    @override
    def end(self, *, won: bool) -> None:
        super().end(won=won)
        self.won = len(LEVELS)
        self.points[self.card] += 3 if won else self.lost_points
        self.first[self.card] |= won

    @override
    def leave_result(self) -> None:
        self.page, self.scroll = "list flashing by", 0
