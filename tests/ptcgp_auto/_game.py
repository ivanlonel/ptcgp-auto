"""Stand in for the game itself: what it shows each second, and how it takes a tap."""

from typing import TYPE_CHECKING, Final, NamedTuple

from ptcgp_auto.bot import Drag, Restart, Tap, Trouble
from ptcgp_auto.screen import Seen, Sign

if TYPE_CHECKING:
    from collections.abc import Set as AbstractSet

    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Point

__all__ = ["AT", "Game", "Opponent", "see", "touched"]

AT: Final[dict[Sign, Point]] = {sign: (number, 0) for number, sign in enumerate(Sign)}
"""Where each sign is, as far as the bot can tell."""
CARDS: Final = (235, 310, 383, 455, 590)
"""Where the cards of the opening hand are, from the left of the screen."""
LEADS: Final = {
    Sign.TITLE: ("home", 5),
    Sign.BATTLE_TAB: ("battle menu", 1),
    Sign.VERSUS: ("versus menu", 1),
    Sign.EVENT: ("event", 3),
    Sign.START: ("searching", 1),
    Sign.CONTINUE: ("next", 1),
    Sign.THANKS: ("thanked", 1),
    Sign.CLOSE: ("leaving", 1),
}
"""Where a tap leads, and how many seconds nothing shows on the way."""
MENUS: Final = {
    "title": [Sign.TITLE],
    "home": [Sign.BATTLE_TAB],
    "battle menu": [Sign.VERSUS, Sign.BATTLE_MENU],
    "versus menu": [Sign.EVENT, Sign.BATTLE_MENU],
    "event": [Sign.START, Sign.BATTLE_MENU],
    "searching": [Sign.SEARCHING],
    "interrupted": [Sign.RESUME],
}
RESULTS: Final = {
    "result": [Sign.CONTINUE],
    "next": [Sign.NEXT],
    "thanks": [Sign.THANKS, Sign.CLOSE],
    "thanked": [Sign.CLOSE],
    "leaving": [Sign.NEXT],
}


class Opponent(NamedTuple):
    """What the opponent does, in seconds since the last thing that is said to have happened."""

    first: bool
    """Whether they play first."""
    ready: int
    """When they put their Pokémon down, in turn zero."""
    turn: int
    """How long their first turn takes."""
    benched: bool
    """Whether they put one on the bench as well."""
    quits: int | None
    """When they give up, counted from turn zero, if they do."""


def see(*signs: Sign, benched: bool = False) -> Seen:
    """
    Show some signs.

    :param signs: The signs.
    :param benched: Whether the opponent has a Pokémon on the bench.
    :return: What is seen.
    """
    return Seen({sign: AT[sign] for sign in signs}, benched=benched)


def touched(point: Point, shown: Seen | Trouble) -> Sign | None:
    """
    Tell which sign a tap is on. It has to be on the screen.

    :param point: Where the tap is.
    :param shown: What the screen shows.
    :return: The sign, or ``None`` if it is on none that stays where it is.
    """
    assert isinstance(shown, Seen)
    sign = next((sign for sign, place in AT.items() if place == point), None)
    assert sign is None or sign in shown.signs, f"{sign} isn't there"
    return sign


class Game:  # pylint: disable=too-many-instance-attributes  # one per thing that happens in it
    """The game, from the event's screen through a match and back to it, as often as asked."""

    def __init__(
        self, opponent: Opponent, basic: int, closes: AbstractSet[int], *, asks: bool
    ) -> None:
        """
        Open the game on the event's screen.

        :param opponent: What the opponent does.
        :param basic: Which card of the hand is a Basic Pokémon.
        :param closes: When the game closes by itself.
        :param asks: Whether it asks before it ends the bot's turn, as it does with moves left.
        """
        self.opponent, self.basic, self.closes, self.asks = opponent, basic, closes, asks
        self.page, self.shows, self.left = "event", 0, 0
        self.panel: list[Sign] = []
        self.begin(-1)

    def begin(self, now: int) -> None:
        """
        Begin a match.

        :param now: When turn zero begins, or -1 for not at all.
        """
        self.began, self.placed, self.battle, self.turn, self.over = now, -1, -1, -1, -1
        self.won = self.shown = self.thanked = self.surrendered = False
        self.asking = self.passed = False

    @property
    def going_on(self) -> bool:
        """Whether the match has begun and not ended."""
        return self.began >= 0 > self.over

    def look(self, now: int) -> Seen | Trouble:
        """
        Show the screen.

        :param now: The time.
        :return: What is on it.
        """
        self.pass_time(now)
        if now in self.closes:
            self.page, self.left, self.asking = "closed", now, False
        if self.page == "closed":
            return Trouble.GAME_CLOSED
        if now < self.shows:
            return see()
        if self.page in RESULTS:
            self.shown = True
            # A pop-up shows its ✕ first.
            page = "thanked" if self.page == "thanks" and now == self.shows else self.page
            return see(Sign.WON if self.won else Sign.LOST, *RESULTS[page])
        if self.page == "match":
            return self.board(now)
        return see(*MENUS[self.page])

    def pass_time(self, now: int) -> None:
        """
        Let happen what needs no tap.

        :param now: The time.
        """
        them = self.opponent
        if self.page == "searching" and now >= self.shows + 3:
            self.page, self.shows = "match", now + 17
            self.begin(self.shows)
        if self.page == "leaving" and now > self.shows:
            self.page, self.shows = "event", now + 4
        if not self.going_on:
            return
        if self.battle < 0 <= self.placed:
            self.battle = max(self.placed, self.began + them.ready) + 2
        if self.turn < 0 <= self.battle:
            self.turn = self.battle + 6 + (them.turn if them.first else 0)
        away = self.page != "match" and now - self.left > 120
        if away or (them.quits is not None and now >= self.began + them.quits):
            self.end(now, won=not away)

    def end(self, now: int, *, won: bool) -> None:
        """
        End the match.

        :param now: The time.
        :param won: Whether the bot won.
        """
        self.over, self.won, self.panel = now, won, []
        if self.page == "match":
            self.page, self.shows = "result", now + 4

    def board(self, now: int) -> Seen:
        """
        Show the match.

        :param now: The time.
        :return: What is on the screen.
        """
        if self.placed < 0 or now < self.placed:
            second = [Sign.SECOND] if self.opponent.first else []
            return see(Sign.SETUP, Sign.MENU, *second, *self.panel)
        if self.battle < 0 or now < self.battle:
            return see(Sign.MENU)
        ours = self.turn <= now and (now - self.turn) % 100 < 90
        button = [Sign.END_ANYWAY if self.asking else Sign.END_TURN] if ours else []
        return see(
            Sign.CLOCK, *(self.panel or [Sign.MENU]), *button, benched=self.opponent.benched
        )

    def take(self, now: int, action: Action | None) -> None:
        """
        Take what the bot does.

        :param now: The time.
        :param action: What it does, if anything.
        """
        match action:
            case Restart():
                self.page, self.shows = "title", now + 40
            case Drag((x, _), _) if CARDS[self.basic] == x and self.placed < 0:
                self.panel = [Sign.BATTLE]
            case Tap(point):
                self.tap(now, next(sign for sign, place in AT.items() if place == point))
            case _:
                pass

    def tap(self, now: int, sign: Sign) -> None:
        """
        Take a tap on a sign, which has to be on the screen.

        :param now: The time.
        :param sign: The sign.
        """
        shown = self.look(now)
        assert isinstance(shown, Seen)
        assert sign in shown.signs
        match sign:
            case Sign.TITLE if self.going_on:
                self.page, self.shows = "interrupted", now + 3
            case Sign.RESUME:
                self.page, self.shows = ("match", now + 8) if self.going_on else ("home", now + 3)
            case Sign.NEXT:
                self.page, self.shows = "thanks", now + 1
            case Sign.BATTLE:
                self.placed, self.panel = now + 1, []
            case Sign.END_TURN if self.asks:
                self.asking = True
            case Sign.END_TURN | Sign.END_ANYWAY:
                self.asking, self.passed = False, True
                self.turn = now + 6 + self.opponent.turn
            case Sign.MENU if self.asking:  # a tap beside the question closes it
                self.asking = False
            case Sign.MENU:
                self.panel = [Sign.SURRENDER]
            case Sign.SURRENDER:
                self.panel = [Sign.CONFIRM, Sign.MENU]
            case Sign.CONFIRM:
                self.surrendered = True
                self.end(now, won=False)
            case _:
                self.page, wait = LEADS[sign]
                self.shows = now + wait
                self.thanked |= sign is Sign.THANKS
