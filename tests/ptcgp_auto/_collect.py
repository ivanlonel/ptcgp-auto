"""Stand in for the game's missions and gifts: their pages, and what happens on them."""

from typing import TYPE_CHECKING, Final

import pytest

from ptcgp_auto.bot import Drag, Restart, Tap, Trouble
from ptcgp_auto.screen import Seen, Sign
from tests.ptcgp_auto._game import AT, see, touched

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from collections.abc import Set as AbstractSet

    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Point

__all__ = ["CollectGame"]

PAGES: Final = {
    "title": [Sign.TITLE],
    "news": [Sign.CLOSE],
    "home": [Sign.GIFTS, Sign.BATTLE_TAB],
    "friends' tab": [Sign.BATTLE_TAB],
    "event": [Sign.START, Sign.BATTLE_MENU],
    "list": [Sign.MISSION_LIST, Sign.CLOSE],
    "group": [Sign.MISSION_GROUP, Sign.CLOSE],
    "group just taken": [Sign.COMPLETE_ALL, Sign.MISSION_GROUP, Sign.CLOSE],
    "collections": [Sign.BACK],
    "expansions": [Sign.CLOSE],
    "gifts": [Sign.CLAIM_ALL, Sign.CLOSE],
    "gifts just taken": [Sign.CLAIM_ALL, Sign.CLOSE],
    "no gifts": [Sign.NO_GIFTS, Sign.CLOSE],
    "no gifts yet": [Sign.NO_GIFTS, Sign.CLOSE],
    "card": [Sign.CONTINUE],
    "all cards": [Sign.BATTLE_TAB],
    "new card": [Sign.REGISTER],
    "dex": [Sign.NEXT],
    "pack": [Sign.PACK],
    "pack card": [Sign.REVEAL],
    "last card gone": [Sign.REVEAL],
    "pack cards": [Sign.NEXT],
    "saved": [Sign.SAVED],
    "friends": [Sign.THANKS, Sign.CLOSE],
    "thanked": [Sign.CLOSE],
    "logged out": [Sign.TAKEN],
}
LEADS: Final = {
    ("news", Sign.CLOSE): "home",
    ("list", Sign.MISSION_LIST): "home",
    ("list", Sign.CLOSE): "home",
    ("group", Sign.MISSION_GROUP): "list",
    ("group", Sign.CLOSE): "home",
    ("collections", Sign.BACK): "list",
    ("expansions", Sign.CLOSE): "collections",
    ("gifts", Sign.NO_GIFTS): "home",
    ("gifts", Sign.CLOSE): "home",
}
"""Where a tap leads that takes nothing."""
PASSING: Final = {
    "group just taken": 2,
    "gifts just taken": 2,
    "no gifts yet": 1,
    "all cards": 2,
    "last card gone": 1,
}
"""The pages that go by themselves, and after how many seconds."""
OPENING: Final = ("pack", *["pack card"] * 5, "last card gone", "pack cards")
"""What the game shows of each pack, from the line to follow to all its cards at once."""
PALE: Final = (Sign.COMPLETE_ALL, Sign.CLAIM_ALL)
"""What isn't seen yet while its page fades in, as it could be a button that is out of use."""
GROUPS: Final = {"daily": (422, 343), "event": (850, 343)}
"""Where the list has the *!* of each group of missions."""
COLLECTIONS: Final = (855, 1467)
"""Where it has the one of all themed collections."""
SERIES: Final = {"several": 1, "C": 2, "B": 8, "A": 10}
"""How many expansions each series has. The first of C is the newest one."""
NEWEST: Final = "C0"
"""What the themed collections open with."""
CARD: Final = 365
"""How far one expansion is below the other."""


class CollectGame:  # pylint: disable=too-many-instance-attributes  # one per thing that happens in it
    """The game, from any page of its menus until nothing is left to collect."""

    def __init__(
        self,
        missions: Mapping[str, int],
        gifts: Iterable[str] = (),
        page: str = "title",
        closes: AbstractSet[int] = frozenset(),
    ) -> None:
        """
        Open the game.

        :param missions: How often *Completar Tudo* has to be tapped in each group, and for each
            expansion, such as "B7": once if only the rewards are left to take, twice if they
            aren't completed yet, -1 if the mark is only there until somebody looks, and -2 if it
            stays without reason.
        :param gifts: What was sent: "items", a "pack", a "card" or a "new card". Friends send the
            cards.
        :param page: What it shows first.
        :param closes: When the game closes by itself.
        """
        self.missions, self.gifts, self.page, self.closes = dict(missions), [*gifts], page, closes
        self.shows, self.loaded, self.deaf = 0, 0, 0
        self.queue: list[str] = []
        """The pages that follow by themselves, or once each is answered."""
        self.group = NEWEST if page == "collections" else "daily"
        """Which group of missions is open, or which expansion."""
        self.expansion = self.group if page == "collections" else NEWEST
        """What the themed collections open with: the last one, until the missions are closed."""
        self.series = 1
        """Which series of expansions is open."""
        self.high = False
        """Whether their list was drawn up."""
        self.scrolled = dict.fromkeys(SERIES, 0)
        """How far down each series is in it."""
        self.still = 0
        """When the list stands still again. Its marks move until then."""
        self.looked: set[str] = set()
        """What was looked at. If it had nothing to take, its mark is gone the next time."""
        self.hop = 0
        """When a mark hops, of every three seconds: it isn't seen then."""
        self.ribbon_at = 596
        """How far down the box with the received items has its ribbon."""
        self.loading = 3
        """How long the pages of the missions and gifts take to load, in seconds."""
        self.completes = ""
        """The group of missions that the next card completes, or whoever else plays, if any."""
        self.hidden: AbstractSet[str] = frozenset()
        """The groups that are too far down the list to be seen."""
        self.strange: AbstractSet[str] = frozenset()
        """The groups whose page shows nothing the bot knows but its ✕."""
        self.saved = 2 * (page == "saved")
        """How many boxes tell, after the start, of what came before the game closed."""
        self.mute: AbstractSet[int] = frozenset()
        """When a tap is lost."""
        self.blind: AbstractSet[int] = frozenset()
        """When a look shows nothing."""
        self.logs_out = ""
        """After which step, or on which page, another device logs in, once."""
        self.done: list[str] = []
        """What was taken, registered and answered, in order."""
        self.delays: list[float] = []
        """How long the bot waited before each restart."""

    def look(self, now: int) -> Seen | Trouble:
        """
        Show the screen to the bot.

        :param now: The time.
        :return: What it sees.
        """
        if now in self.closes:
            self.close("closed")
        if self.page == "closed":
            return Trouble.GAME_CLOSED
        return Seen({}) if now in self.blind else self.show(now)

    def show(self, now: int) -> Seen:
        """
        Show the screen, while the game is open.

        :param now: The time.
        :return: What is on it.
        """
        while self.page in PASSING and now >= self.shows + PASSING[self.page]:
            self.follow(self.shows + PASSING[self.page], 1)
        if now < self.shows:
            return Seen({})
        if self.page == "box":
            return Seen({Sign.ITEMS: (74, self.ribbon_at)})
        signs = [*PAGES[self.page]]
        if now < self.loaded:
            return see(Sign.BACK if self.page == "collections" else Sign.CLOSE)
        if self.page == "group" and self.group in self.strange:
            return see(Sign.CLOSE)
        if self.page in {"group", "collections"}:
            self.looked.add(self.group)
            signs += [Sign.COMPLETE_ALL] * (self.missions.get(self.group, 0) > 0)
        if self.page == "collections" and {*self.themed()} - {self.group}:
            signs.append(Sign.MORE)
        if self.page == "gifts" and not self.gifts:
            signs = PAGES["no gifts"]
        fades_in = now == max(self.shows, self.loaded)
        fixed = dict(see(*[sign for sign in signs if not (fades_in and sign in PALE)]).signs)
        places = {Sign.DUE: [] if fades_in or now % 3 == self.hop else self.marks(now)}
        if self.page == "expansions":
            fixed[Sign.EXPANSIONS] = (450, 160 if self.high else 560)
            places[Sign.SERIES] = self.dots()
        spots = {sign: tuple(points) for sign, points in places.items() if points}
        return Seen({**fixed, **{sign: at[0] for sign, at in spots.items()}}, places=spots)

    def themed(self) -> list[str]:
        """
        Find the expansions that are marked.

        :return: Their names.
        """
        return [name for name, left in self.missions.items() if left and name not in GROUPS]

    def marks(self, now: int) -> list[Point]:
        """
        Lay the marks out.

        :param now: The time.
        :return: Where each shows on the open page.
        """
        if self.page == "expansions":
            series = [*SERIES][self.series]
            first = self.top() - self.scrolled[series] + 8 + (now < self.still) * 330
            due = {*self.themed()} - self.hidden
            numbers = [n for n in range(SERIES[series]) if f"{series}{n}" in due]
            heights = [first + CARD * number for number in numbers]
            return [(841, y) for y in heights if self.top() - 26 <= y <= 1302]
        if self.page != "list":
            return []
        shown = [
            group for group in GROUPS if self.missions.get(group) and group not in self.hidden
        ]
        return [*[GROUPS[group] for group in shown], *[COLLECTIONS] * bool(self.themed())]

    def top(self) -> int:
        """
        Tell where the list of expansions begins, before it is scrolled.

        :return: How far down the first one is.
        """
        return 255 if self.high else 655

    def tabs(self) -> list[int]:
        """
        Lay the tabs of the series out. The open one is in the middle, unless it is at an end.

        :return: Where the middle of each is, from the left of the screen or before it.
        """
        middle = min(max(self.series, 0.764), len(SERIES) - 1.764)
        return [round(449 + 326 * (number - middle)) for number in range(len(SERIES))]

    def dots(self) -> list[Point]:
        """
        Lay the red dots of the series out.

        :return: Where each shows that isn't off the screen.
        """
        due = [any(name.startswith(series) for name in self.themed()) for series in SERIES]
        dots = [(x + 135, 1351) for x, marked in zip(self.tabs(), due, strict=True) if marked]
        return [(x, y) for x, y in dots if 9 <= x <= 891]

    def take(self, now: int, action: Action | None) -> None:
        """
        Take what the bot does.

        :param now: The time.
        :param action: What it does, if anything.
        """
        match action:
            case Restart(delay=delay):
                self.delays.append(delay)
                self.close("title")
                self.shows = now + 40
            case _ if self.page == "closed" or now in self.mute:
                pass
            case Drag((_, start), (_, end), seconds) if self.page == "expansions":
                assert seconds >= 2, "a quick swipe skips some"
                series, size = [*SERIES.items()][self.series]
                down = min(self.scrolled[series] + start - end + 180, max(0, size * CARD - 1060))
                self.scrolled[series], self.high, self.still = down * self.high, True, now + 1
            case Drag((left, start), (right, end), seconds) if self.page == "pack":
                assert left < 115, "the line begins further left"
                past = seconds * (right - 785) / (right - left)
                assert past > 0.1, "the game can miss that the line was followed to its end"
                assert {start, end} <= {*range(916, 937)}, "the line isn't there"
                self.done.append("opened")
                self.follow(now, 2)
            case Drag((_, start), (_, end)):
                assert self.page == "new card", "nothing is to be dragged here"
                assert start - end > 500, "that doesn't take the card up"
                self.done.append("registered")
                self.follow(now, 8)
            case Tap(point) if point == AT[Sign.REVEAL] and self.page in OPENING[-2:]:
                pass  # the last card is gone, and nothing is there
            case Tap(point):
                if sign := touched(point, self.show(now)):
                    self.tap(now, sign)
                else:
                    self.touch(now, point)
            case _:
                pass

    def tap(self, now: int, sign: Sign) -> None:
        """
        Take a tap on a sign.

        :param now: The time.
        :param sign: The sign.
        """
        match self.page, sign:
            case "title" | "saved", _:
                self.saved -= self.page == "saved"
                self.go(now, "saved" if self.saved else "home", 5)
                self.deaf = now + 15
            case "home", _ if now < self.deaf:
                pass
            case "home", Sign.GIFTS:
                self.open(now, "gifts")
            case "group" | "collections", Sign.COMPLETE_ALL:
                self.complete(now)
            case "collections", Sign.MORE if now == max(self.shows, self.loaded):
                pass  # it is only just coming up
            case "collections", Sign.MORE:
                self.series = next(i for i, name in enumerate(SERIES) if name in self.group)
                self.high, self.scrolled = False, dict.fromkeys(SERIES, 0)
                self.go(now, "expansions", 1)
            case "gifts", Sign.CLAIM_ALL:
                self.claim(now)
            case "friends", Sign.THANKS:
                self.done.append("thanked")
                self.go(now, "thanked", 1)
            case "card" | "dex" | "thanked" | "pack card" | "pack cards", _:
                self.follow(now, 2)
            case page, _ if (page, sign) in LEADS:
                self.go(now, LEADS[page, sign], 1)
            case _:
                pytest.fail(f"{sign} is not to be tapped on the page {self.page!r}")

    def touch(self, now: int, point: Point) -> None:
        """
        Take a tap on something that isn't a sign.

        :param now: The time.
        :param point: Where it is.
        """
        x, y = point
        match self.page:
            case "home" if now < self.deaf:
                pass
            case "home":
                assert 640 < x < 870, "the missions aren't there"
                assert 1350 < y < 1450, "the missions aren't there"
                seen = [group for group in self.looked if self.missions.get(group) == -1]
                self.missions |= dict.fromkeys(seen, 0)
                self.expansion = NEWEST
                due = [group for group in GROUPS if self.missions.get(group)]
                self.group = due[0] if due else ""
                self.open(now, "group" if due else "list")
            case "list" if 550 < x < 860 and 1460 < y < 1550:
                self.group = self.expansion
                self.open(now, "collections")
            case "list":
                (self.group,) = [
                    group
                    for group, (right, top) in GROUPS.items()
                    if right - 390 < x < right and top < y < top + 310
                ]
                self.open(now, "group")
            case "expansions" if y > 1335:
                assert 1340 < y < 1395, "the tabs aren't there"
                (self.series,) = [i for i, tab in enumerate(self.tabs()) if abs(tab - x) < 150]
            case "expansions":
                assert 50 < x < 850, "nothing is there"
                assert self.top() - 40 < y < 1316, "something covers that place"
                series = [*SERIES][self.series]
                number = (y - self.top() + self.scrolled[series]) // CARD
                self.group = self.expansion = f"{series}{number}"
                assert self.missions.get(self.group), "that one has no mark"
                self.go(now, "collections", 1)
            case "box":
                assert 280 < x < 620, "the button isn't there"
                assert abs(y - (1626 - self.ribbon_at)) < 30, "the button isn't there"
                self.follow(now, 1)
            case "friends' tab" | "event":
                assert point == (113, 1543), "that isn't the way home"
                self.go(now, "home", 1)
            case _:
                pytest.fail(f"nothing is at {point} on the page {self.page!r}")

    def complete(self, now: int) -> None:
        """
        Complete the missions of a group, or take their rewards once they are.

        :param now: The time.
        """
        self.missions[self.group] -= 1
        if self.missions[self.group]:
            self.loaded = now + 4
            return
        self.done.append(self.group)
        self.queue = [*["group just taken"] * (self.page == "group"), self.page]
        self.go(now, "box", 1)

    def claim(self, now: int) -> None:
        """
        Claim all gifts.

        :param now: The time.
        """
        packs = self.gifts.count("pack")
        cards = [gift for gift in self.gifts if gift not in {"items", "pack"}]
        new = cards.count("new card")
        self.queue = [
            *["box"] * bool({"items", "pack"} & {*self.gifts}),
            *OPENING * packs,
            *["card"] * len(cards),
            *["all cards"] * bool(cards),
            *["new card", "dex"] * new,
            *["box"] * bool(new),
            "gifts just taken",
            "no gifts yet",
            *["friends"] * bool(cards),
            "gifts",
        ]
        self.gifts = []
        self.done.append("gifts")
        if cards:
            self.play_on()
        self.follow(now, 2)

    def close(self, page: str) -> None:
        """
        Close the game. If a pack was open, it has given its cards, and says so at the next start.

        :param page: What shows instead.
        """
        self.saved = 2 if self.page in OPENING else self.saved
        self.page, self.queue = page, []

    def play_on(self) -> None:
        """Complete what was to be completed by something else than the bot, if anything was."""
        if self.completes:
            self.missions[self.completes], self.completes = 2, ""

    def open(self, now: int, page: str) -> None:
        """
        Open a page that has to load.

        :param now: The time.
        :param page: The page.
        """
        self.go(now, page, 1)
        self.loaded = self.shows + self.loading

    def follow(self, now: int, wait: int) -> None:
        """
        Go on to the page that comes next.

        :param now: The time.
        :param wait: How many seconds nothing shows on the way.
        """
        self.go(now, self.queue.pop(0) if self.queue else "home", wait)

    def go(self, now: int, page: str, wait: int) -> None:
        """
        Go to a page.

        :param now: The time.
        :param page: The page.
        :param wait: How many seconds nothing shows on the way.
        """
        self.page, self.shows = page, now + wait
        if self.logs_out in {page, *self.done}:
            self.page, self.logs_out, self.queue = "logged out", "", []
            self.play_on()
