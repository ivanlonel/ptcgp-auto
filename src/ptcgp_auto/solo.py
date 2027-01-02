"""Win the solo battles with the game's own auto-battle. It has no clock and no phone."""

from dataclasses import dataclass, field
from math import inf
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel

from ptcgp_auto.bot import REACTION, STUCK, Drag, Result, Stop, Tap, Watch
from ptcgp_auto.screen import Seen, Sign

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from ptcgp_auto.bot import Action, Trouble
    from ptcgp_auto.screen import Point

__all__ = [
    "RANDOM",
    "SCROLL",
    "STEP_UP",
    "URGENT",
    "Battle",
    "Series",
    "Solo",
]

SCROLL: Final = Drag((600, 1200), (600, 800), 2)
"""Half a screen. A quicker swipe goes on by itself, and skips some."""
STILL: Final = 3
"""How many scrolls in a row have to change nothing at the end of a list: one can get lost."""
SCROLLING: Final = 4
"""How long that takes, until all stands still, in seconds."""
DECK: Final = (450, 1030)
"""Where a battle's page shows the deck."""
OWN: Final = (243, 1371)
"""What shows the player's own decks. If a rental one is offered, those for rent show first."""
TAPS: Final = 2
"""How many times to tap that: nothing shows whether it worked."""
TILE: Final = (300, 50)
"""How far, at most, a deck's tick is right of its tag, and how far above or below it."""
BATTLE: Final = 1800
"""How long a battle may take, in seconds: 50 turns of 24, and some more."""

URGENT: Final = (
    Sign.RETRY,
    Sign.OK,
    Sign.RESUME,
    Sign.RESUME_SOLO,
    Sign.FORFEIT,
    Sign.SAVED,
    Sign.OFFLINE,
)
"""What covers everything else, on any page, in the order in which to answer it."""
ORDER: Final = (
    *URGENT,
    Sign.DECKS,
    Sign.FIGHT,
    Sign.NEXT,
    Sign.CONTINUE,
    Sign.EMBLEM,
    Sign.CLOSE,
    Sign.MANUAL,
    Sign.MENU,
    Sign.TITLE,
)
"""Which sign to answer first when there are several: what covers the others, on any page."""
MENUS: Final = (Sign.SOLO, Sign.BATTLE_TAB, Sign.BATTLE_MENU)
"""What leads to the lists, in the same order. The list itself comes before them."""
SETTLING: Final[Mapping[Sign, float]] = {
    Sign.OFFLINE: inf,  # goes away by itself
    Sign.MENU: inf,  # the game is playing
    Sign.CLOSE: REACTION,  # shows before the rest of its pop-up does
    Sign.FIGHT: REACTION,  # so may this, before the deck's tag
    Sign.DECKS: REACTION,  # and this
    Sign.STEPS: 5,  # may still be loading
    Sign.RANDOMS: 5,  # so may this
    Sign.BATTLE_MENU: 10,  # is all that shows while a page loads
}
"""How long to let a sign be before answering it, in seconds, when not at once."""
RETURNING: Final = 15
"""How long to let a list be that only flashes by after a battle, usually for 3 seconds."""
UNSEEN: Final = 8
"""After how many looks without a number a deck has none."""
HIGHEST: Final = 620
"""Where a list begins, and a little: a battle above that can't be tapped."""
LAST: Final = 1190
"""
How low the tick of a list's last battle is at least. None is at the top of a list.

A list too short to scroll would never get there, but none has been seen.
"""


@dataclass(frozen=True, slots=True)
class Series:  # pylint: disable=too-many-instance-attributes  # one per difference
    """A list of solo battles."""

    button: Sign
    """What leads to it."""
    title: Sign
    """What is above it."""
    open: Sign
    """What shows on each battle that is left to play, some way below its middle."""
    name: str
    """What to call its battles, when telling the user about them."""
    goal: str
    """What the bot plays them for."""
    done: str
    """What to say once there is nothing left to play."""
    in_order: bool
    """Whether a battle opens once the one before it is won."""
    recommends: bool
    """Whether the game recommends decks for its battles."""


STEP_UP: Final = Series(
    Sign.STEP_UP,
    Sign.STEPS,
    Sign.OPEN,
    "step-up battles",
    "all are won",
    "all battles are won",
    in_order=True,
    recommends=True,
)
"""The step-up battles: each is to be won once."""
RANDOM: Final = Series(
    Sign.RANDOM,
    Sign.RANDOMS,
    Sign.UNFINISHED,
    "random battles",
    "all rewards are won",
    "all rewards are won",
    in_order=False,
    recommends=False,
)
"""The random battles: each level pays for its first win, and for the points of all its battles."""


class Battle(BaseModel):
    """What the log keeps of a solo battle."""

    result: Result
    """How it ended."""
    seconds: float | None = None
    """How long it took, if its end was seen."""

    @property
    def story(self) -> str:
        """How it went, in a few words."""
        return (
            "never saw the result" if self.seconds is None else f"in {self.seconds / 60:.0f} min"
        )


@dataclass(slots=True)
class _Scroll:
    """Goes down a list until nothing moves any more."""

    before: Seen | None = None
    """What was seen before the last step."""
    still: int = 0
    """How many steps in a row have changed nothing."""

    def step(self, seen: Seen) -> Drag | None:
        """
        Go on.

        :param seen: What is seen.
        :return: The move, or ``None`` at the end.
        """
        same = self.before is not None and seen.shows_the_same(self.before)
        self.before, self.still = seen, self.still + 1 if same else 0
        return None if self.still >= STILL else SCROLL


@dataclass(slots=True)
class _Choice:
    """Chooses the deck for the next try."""

    settled: bool = False
    """Whether the deck that is offered is to play."""
    lost: bool = False
    """Whether the deck that is offered has just lost."""
    again: bool = False
    """Whether no other came after that one, so that they are looked at from the top again."""
    passed: bool = False
    """Whether the chosen deck has been seen, on the way down the decks."""
    target: Point | None = None
    """The tag of the deck that was tapped."""
    scroll: _Scroll = field(default_factory=_Scroll)
    """The way down the decks."""

    def suits(self, seen: Seen) -> bool:
        """
        Tell whether the deck on a battle's page may play.

        :param seen: What is seen.
        :return: Whether it may.
        """
        return self.settled or (not self.lost and Sign.SUITED in seen.signs)

    def open(self, _: Seen) -> Tap:
        """
        Open the decks. They always open at the top.

        :return: The tap.
        """
        self.passed, self.target, self.scroll = False, None, _Scroll()
        return Tap(DECK)

    def step(self, seen: Seen) -> Action | None:
        """
        Go on among the decks.

        :param seen: What is seen.
        :return: What to do, or ``None`` to wait.
        """
        chosen = seen.signs.get(Sign.CHOSEN)
        self.passed |= chosen is not None
        self.target = self.target or self._next(seen, chosen)
        if self.target is not None and chosen is not None and _on(self.target, chosen):
            self.settled = True
        if self.settled:
            return _tap(seen, Sign.CHOOSE)
        if self.target is not None:
            x, y = self.target
            return Tap((x, y + 60))
        if (step := self.scroll.step(seen)) or Sign.CANCEL not in seen.signs:
            return step
        # At the end. The one that lost may have others above it, but only the first time.
        self.settled, self.again = self.again or not self.lost, True
        return Tap(seen.signs[Sign.CANCEL])

    def _next(self, seen: Seen, chosen: Point | None) -> Point | None:
        """
        Find the next deck that may play.

        :param seen: What is seen.
        :param chosen: The tick of the chosen deck, if it shows.
        :return: Its tag, if there is one.
        """
        tags = seen.places.get(Sign.RECOMMENDED, ())
        if self.lost and not self.again:
            if not self.passed:
                return None
            if chosen is not None:
                tags = tuple(tag for tag in tags if _order(tag) > _order(chosen))
        return next(iter(tags), None)


@dataclass(slots=True)
class _Named:
    """Takes the deck with a number."""

    number: int
    """Its number."""
    tell: Callable[[str], None]
    """What to do with the news that there is none."""
    unseen: int = 0
    """How many looks in a row the page has shown no number. A rental deck has none."""
    from_top: bool = False
    """Whether the bot opened the decks. If the user did, they may be scrolled."""
    passes: int = 0
    """How many times all decks were looked at, from the first one to the last."""
    tapped: bool = False
    """Whether it was tapped among the decks. If that was lost, the battle's page shows it."""
    scroll: _Scroll = field(default_factory=_Scroll)
    """The way down the decks."""

    def suits(self, seen: Seen) -> bool:
        """
        Tell whether the deck on a battle's page is the one.

        :param seen: What is seen.
        :return: Whether it is.
        """
        self.unseen = 0 if seen.decks else self.unseen + 1
        return self.number in seen.decks

    def open(self, _: Seen) -> Tap | None:
        """
        Open the decks. They always open at the top.

        :return: The tap, or ``None`` while something may cover the number.
        """
        if 0 < self.unseen < UNSEEN:
            return None
        self.unseen, self.from_top, self.tapped, self.scroll = 0, True, False, _Scroll()
        return Tap(DECK)

    def step(self, seen: Seen) -> Action | None:
        """
        Go on among the decks.

        :param seen: What is seen.
        :return: What to do, or ``None`` to wait.
        """
        if self.tapped:
            return _tap(seen, Sign.CHOOSE)
        if self.number in seen.decks:
            self.tapped = True
            return Tap(seen.decks[self.number])
        if (step := self.scroll.step(seen)) or not seen.decks:
            return step
        self.passes, self.from_top = self.passes + self.from_top, False
        if self.passes <= 1:  # a look may have missed it
            return _tap(seen, Sign.CANCEL)
        self.tell(f"there is no deck {self.number}")
        return Stop()


class Solo:  # pylint: disable=too-many-instance-attributes  # one per thing to remember
    """Plays a list of solo battles until nothing is left to win, or for a number of wins."""

    def __init__(
        self,
        series: Series,
        report: Callable[[Battle], None],
        tell: Callable[[str], None],
        losses: float = inf,
        deck: int | None = None,
        *,
        wins: float = inf,
        resume_after: float | None = None,
    ) -> None:
        """
        Get ready for the first battle.

        :param series: Which list to play.
        :param report: What to do with a battle once it is over.
        :param tell: What to do with what it has to say, such as the reason for stopping.
        :param losses: After how many losses in a row to stop.
        :param deck: The number of the deck to play with, if the user wants a certain one.
        :param wins: After how many wins to stop. Until then it plays the last battle again and
            again once nothing is left to win.
        :param resume_after: How long to leave the account to another device that logs in, in
            seconds, if the bot is to come back at all.
        """
        self._series: Final = series
        self._order: Final = (*ORDER, series.title, series.button, *MENUS)
        self._report: Final = report
        self._tell: Final = tell
        self._losses: Final = losses
        self._deck: Final = deck
        self._left = wins
        """How many wins are still to come."""
        self._row = 0
        self._opened = False
        self._again = False
        """Whether it plays the last battle on, with nothing left to win."""
        self._from_top = False
        self._passes = 0
        self._returning = False
        self._own = 0
        self._began: float | None = None
        self._over: float | None = None
        self._result = Result.UNKNOWN
        self._choice = self._choose()
        self._list = _Scroll()
        self._watch: Final = Watch(STUCK, resume_after)
        self._top: tuple[Sign | None, float] = None, 0
        self._ready = -inf

    def _choose(self, *, lost: bool = False) -> _Choice | _Named:
        """
        Get ready to choose the deck for the next battle.

        :param lost: Whether the one that is offered has just lost.
        :return: What chooses it.
        """
        if self._deck is not None:
            return _Named(self._deck, self._tell)
        return _Choice(settled=not self._series.recommends, lost=lost)

    def step(self, now: float, seen: Seen | Trouble) -> Action | None:
        """
        Decide what to do.

        :param now: The time, in seconds.
        :param seen: What is seen, or why nothing is.
        :return: What to do, or ``None`` to wait.
        """
        if isinstance(seen, Seen):
            self._note(now, seen)
        if order := self._watch.check(now, seen):
            self._watch.patience, self._opened = STUCK, False
            return order
        if not isinstance(seen, Seen):
            self._top = None, now
            return None
        sign = next((sign for sign in self._order if sign in seen.signs), None)
        if sign is not self._top[0]:
            self._top, self._own = (sign, now), 0
            self._list, self._choice.scroll = _Scroll(), _Scroll()
        if sign is None or now < self._ready:
            return None
        returning = self._returning and sign is self._series.title
        if now - self._top[1] < (RETURNING if returning else SETTLING.get(sign, 0)):
            return None
        if sign is self._series.button:
            self._from_top, self._opened = True, False
        action = self._answer(now, sign, seen)
        if action is not None:
            self._ready = now + (SCROLLING if isinstance(action, Drag) else REACTION)
        return action

    def _note(self, now: float, seen: Seen) -> None:
        """
        Note what a look says of the battle.

        :param now: The time.
        :param seen: What is seen.
        """
        signs = seen.signs.keys()
        if signs & {Sign.STEPS, Sign.RANDOMS, Sign.FIGHT, Sign.TAKEN}:
            self._finish()
        elif Sign.MENU in signs:
            self._watch.patience = BATTLE
            if self._began is None:
                self._began = now
                self._progress(now)
        elif self._began is not None and self._over is None and signs & {Sign.WON, Sign.LOST}:
            self._over = now
            self._result = Result.WON if Sign.WON in signs else Result.LOST
            self._watch.patience = STUCK
            self._progress(now)

    def _progress(self, now: float) -> None:
        """
        Note that it goes on.

        :param now: The time.
        """
        self._watch.progress = now
        self._watch.relax()

    def _finish(self) -> None:
        """Report the battle that was going on, if there was one."""
        if self._began is None:
            return
        seconds = None if self._over is None else round(self._over - self._began, 1)
        result = self._result
        self._began, self._over, self._result = None, None, Result.UNKNOWN
        self._watch.patience = STUCK
        if result is not Result.UNKNOWN:
            self._row = self._row + 1 if result is Result.LOST else 0
        self._left -= result is Result.WON
        # The game opens the battle's page again, but for a win in the step-up battles.
        self._returning = not self._series.in_order or result is not Result.WON
        # A random level may have nothing left to win now.
        self._opened &= self._returning if self._series.in_order else self._again
        self._choice = self._choose(lost=result is Result.LOST)
        self._report(Battle(result=result, seconds=seconds))

    def _answer(self, now: float, sign: Sign, seen: Seen) -> Action | None:
        """
        Answer the sign that matters most.

        :param now: The time.
        :param sign: The sign.
        :param seen: What is seen.
        :return: What to do, or ``None`` to wait.
        """
        match sign:
            case Sign.FIGHT | self._series.title if self._left <= 0 or self._row >= self._losses:
                if self._left > 0:
                    self._tell(f"lost {self._row} battle{'s' * (self._row > 1)} in a row")
                return Stop()
            case Sign.FIGHT:
                return self._fight(seen)
            case Sign.DECKS:
                self._own += 1
                # Twice, as one tap can get lost. More of them change nothing.
                return Tap(OWN) if self._own <= TAPS else self._choice.step(seen)
            case self._series.title:
                return self._climb(seen)
            case Sign.RETRY | Sign.OK if not self._watch.errors.take(now):
                return None
            case _:
                return _tap(seen, sign)

    def _fight(self, seen: Seen) -> Tap | None:
        """
        Start the battle, once the deck is right and the game will play it.

        :param seen: What is seen.
        :return: The tap that brings it closer, if there is one.
        """
        self._returning = False
        if not self._opened:
            return _tap(seen, Sign.CLOSE)  # the user may have left the page of a won one open
        self._passes = 0
        if not self._choice.suits(seen):
            return self._choice.open(seen)
        return _tap(seen, Sign.FIGHT if Sign.AUTO_ON in seen.signs else Sign.AUTO_OFF)

    def _climb(self, seen: Seen) -> Action | None:
        """
        Go to the open battle.

        :param seen: What is seen of the list.
        :return: What to do, or ``None`` to wait.
        """
        if self._series.open in seen.signs:
            self._opened, self._again = True, False
            return Tap((SCROLL.start[0], max(seen.signs[self._series.open][1] - 100, HIGHEST)))
        if not self._series.in_order and Sign.DONE not in seen.signs:
            return None  # each level shows one or the other once it has loaded
        if step := self._list.step(seen):
            return step
        self._passes, self._from_top = self._passes + self._from_top, False
        # In a list without an order, a look may have missed a level that no longer shows.
        if Sign.DONE in seen.signs and (self._passes > 1 or self._series.in_order):
            if self._left == inf:
                self._tell(self._series.done)
                return Stop()
            if (last := seen.places[Sign.DONE][-1][1]) >= LAST:  # or the swipes were lost
                if not self._again:
                    self._tell(f"{self._series.done}, playing on")
                self._opened = self._again = True
                return Tap((SCROLL.start[0], last - 100))
        return _tap(seen, Sign.BATTLE_MENU)  # and back, to its top


def _tap(seen: Seen, sign: Sign) -> Tap | None:
    """
    Tap a sign.

    :param seen: What is seen.
    :param sign: The sign.
    :return: The tap, or ``None`` while the sign doesn't show.
    """
    return Tap(seen.signs[sign]) if sign in seen.signs else None


def _order(point: Point) -> int:
    """
    Tell how far on a place is in reading order.

    :param point: The place.
    :return: A number that grows from deck to deck, though a row isn't quite level.
    """
    x, y = point
    return x + 4 * y


def _on(tag: Point, tick: Point) -> bool:
    """
    Tell whether a tag and a tick are on the same deck, on its upper corners.

    :param tag: The tag.
    :param tick: The tick.
    :return: Whether they are.
    """
    (x, y), (tick_x, tick_y), (width, height) = tag, tick, TILE
    return 0 < tick_x - x < width and abs(tick_y - y) < height
