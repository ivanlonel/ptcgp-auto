"""Collect the rewards of missions, and the gifts. It has no clock and no phone."""

from collections import Counter, deque
from math import inf
from typing import TYPE_CHECKING, Final

from ptcgp_auto.bot import NO, REACTION, STUCK, Drag, Stop, Tap, Watch
from ptcgp_auto.screen import Seen, Sign
from ptcgp_auto.solo import SCROLL, URGENT

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from ptcgp_auto.bot import Action, Trouble
    from ptcgp_auto.screen import Point

__all__ = ["Collector"]

HOME: Final = (113, 1543)
"""Where the bottom bar has the house, which leads to the home screen."""
MISSIONS: Final = (803, 1400)
"""Where the home screen has the button of the missions."""
NEXT_SERIES: Final = (775, 1367)
"""Where the list of expansions has the tab of a series that is further on."""
LOWEST: Final = 1270
"""How far down a marked expansion can be in the list, or the tabs hide where to tap for it."""
BOX: Final = 1626
"""How far down the ribbon of a box and its *OK* are together: it grows from the middle."""
MIDDLE: Final = 450
"""How far from the left that *OK* is, while the ribbon is known by its left tail."""
REGISTER: Final = Drag((450, 1100), (450, 300))
"""What takes a new card up."""
OPEN: Final = Drag((90, 926), (890, 926), 1)
"""
What follows the line on a pack, and goes on past its end, at 785, for a tenth of a second.

If the finger is gone sooner, the game can miss that it got there, and the pack closes again.
"""
TRIES: Final = 5
"""How often to open what has the same mark, or a page of missions that the bot doesn't know, if it
has nothing to take: each time, the mark can have meant other news, or a tap got lost."""

ORDER: Final = (
    *URGENT,
    Sign.ITEMS,
    Sign.CONTINUE,
    Sign.EMBLEM,
    Sign.PACK,
    Sign.REVEAL,
    Sign.REGISTER,
    Sign.NEXT,
    Sign.THANKS,
    Sign.COMPLETE_ALL,
    Sign.CLAIM_ALL,
    Sign.NO_GIFTS,
    Sign.MISSION_LIST,
    Sign.MISSION_GROUP,
    Sign.EXPANSIONS,
    Sign.MORE,
    Sign.BACK,
    Sign.CLOSE,
    Sign.GIFTS,
    Sign.BATTLE_TAB,
    Sign.BATTLE_MENU,
    Sign.TITLE,
)
"""Which sign to answer first when there are several: what covers the others."""
SETTLING: Final[Mapping[Sign, float]] = {
    Sign.OFFLINE: inf,  # goes away by itself
    Sign.COMPLETE_ALL: REACTION,  # still shows for a moment once all is taken
    Sign.CLAIM_ALL: REACTION,  # so does this
    Sign.NO_GIFTS: 5,  # shows before the question whether to thank those who sent some
    Sign.MISSION_LIST: 6,  # so that two looks show its marks even if they are 5 seconds apart
    Sign.MISSION_GROUP: 5,  # shows before its button is lit
    Sign.MORE: REACTION,  # shows before the page's own button is lit
    Sign.BACK: 10,  # is all that shows while a page loads
    Sign.CLOSE: 10,  # so is this
    Sign.BATTLE_TAB: 10,  # shows for a moment after the received cards, too
}
"""How long to let a sign be before answering it, in seconds, when not at once."""
STEPS: Final[Mapping[Sign, int]] = {Sign.MORE: 1, Sign.EXPANSIONS: 25}
"""
How many steps a search among the expansions may have taken for these signs to be answered.

It takes up to 20, and starts only once each time the themed collections are opened.
"""
RECEIVED: Final = frozenset({Sign.ITEMS, Sign.CONTINUE})
"""What shows that something was received: a box with items, or a card, which has no box."""
ELSEWHERE: Final[Mapping[Sign, Point]] = {
    Sign.RESUME: NO,
    Sign.RESUME_SOLO: NO,
    Sign.BATTLE_TAB: HOME,
    Sign.BATTLE_MENU: HOME,
}
"""Where to tap for a sign, when that isn't its own place."""
DEEDS: Final[Mapping[Sign, tuple[AbstractSet[Sign], str]]] = {
    Sign.COMPLETE_ALL: (RECEIVED, "took the rewards of missions"),
    Sign.CLAIM_ALL: (RECEIVED, "took the gifts"),
    Sign.PACK: (frozenset({Sign.REVEAL}), "opened a pack"),
    Sign.REGISTER: (frozenset({Sign.NEXT}), "registered new cards"),
    Sign.THANKS: (frozenset({Sign.CLOSE}), "sent thanks"),
}
"""What the answer to a sign does, after what shows next if it has worked."""


class Collector:  # pylint: disable=too-many-instance-attributes  # one per thing to remember
    """Collects the rewards of all missions that are completed, then all gifts."""

    def __init__(self, tell: Callable[[str], None], *, resume_after: float | None = None) -> None:
        """
        Get ready.

        :param tell: What to do with the news of what was collected.
        :param resume_after: How long to leave the account to another device that logs in, in
            seconds, if the bot is to come back at all.
        """
        self._tell: Final = tell
        self._missions = False
        """Whether the missions have shown nothing new since the bot last started over."""
        self._gifts = False
        """Whether the gifts haven't either."""
        self._fresh = False
        """Whether it has collected and opened nothing since it opened the missions at home."""
        self._marked = False
        """Whether the list of missions still marks something that has nothing to take."""
        self._tried: Final[Counter[Point]] = Counter()
        """How often it has opened what is marked there, since it last received something."""
        self._looks: Final[deque[Sequence[Point]]] = deque(maxlen=2)
        """The marks in the last two looks."""
        self._steps = 0
        """How many steps the search for a marked expansion has taken."""
        self._deed: tuple[AbstractSet[Sign], str] = frozenset(), ""
        """What its last answer does, after what shows next if it has worked."""
        self._skip = False
        """Whether to ignore the next look, as it may still show what was there before."""
        self._watch: Final = Watch(STUCK, resume_after)
        self._top: tuple[Sign | None, float] = None, 0

    def step(self, now: float, seen: Seen | Trouble) -> Action | None:
        """
        Decide what to do.

        :param now: The time, in seconds.
        :param seen: What is seen, or why nothing is.
        :return: What to do, or ``None`` to wait.
        """
        if order := self._watch.check(now, seen):
            self._start_over()
            return order
        if self._skip:
            self._skip = False
            return None
        if not isinstance(seen, Seen):
            seen = Seen({})
        signs = (sign for sign in ORDER if sign in seen.signs)
        sign = next((sign for sign in signs if self._steps < STEPS.get(sign, inf)), None)
        if sign is not self._top[0]:
            self._top = sign, now
            if sign in self._deed[0]:
                self._progress(now)
        self._looks.append(seen.places.get(Sign.DUE, ()))
        if sign is None or now - self._top[1] < SETTLING.get(sign, 0):
            return None
        action = self._answer(now, sign, seen)
        if action is not None:
            self._skip, self._top = True, (None, now)
            self._deed = DEEDS.get(sign, self._deed)
            self._steps += sign in STEPS
        return action

    def _start_over(self) -> None:
        """Look at the missions and the gifts again, as there may be something new."""
        self._missions = self._gifts = self._fresh = False
        self._deed = frozenset(), ""
        self._steps = 0

    def _progress(self, now: float) -> None:
        """
        Tell what has worked. There may be more to collect because of it, wherever nothing was.

        :param now: The time.
        """
        self._tell(self._deed[1])
        self._start_over()
        self._tried.clear()
        self._watch.progress = now
        self._watch.relax()

    def _answer(self, now: float, sign: Sign, seen: Seen) -> Action | None:
        """
        Answer the sign that matters most.

        :param now: The time.
        :param sign: The sign.
        :param seen: What is seen.
        :return: What to do, or ``None`` to wait.
        """
        place = ELSEWHERE.get(sign, seen.signs[sign])
        match sign:
            case Sign.RETRY | Sign.OK if not self._watch.errors.take(now):
                return None
            case Sign.ITEMS:
                place = MIDDLE, BOX - place[1]
            case Sign.PACK:
                return OPEN
            case Sign.REGISTER:
                return REGISTER
            case Sign.MISSION_LIST:
                place = self._next(now) or place
            case Sign.MISSION_GROUP if self._fresh:
                self._count(now, place)  # the game has opened it for its mark
            case Sign.EXPANSIONS:
                return self._search(seen)
            case Sign.NO_GIFTS:
                self._gifts = True
            case Sign.CLOSE if self._fresh and not self._count(now, place):
                # The game opens these missions each time, and nothing the bot knows is there.
                self._missions = self._marked = True
            case Sign.GIFTS if not self._missions:
                self._fresh = True
                place = MISSIONS
            case Sign.GIFTS if self._gifts:
                left = ", except what the list of missions still marks" if self._marked else ""
                self._tell(f"nothing is left to collect{left}")
                return Stop()
            case _:
                pass
        return Tap(place)

    def _next(self, now: float) -> Point | None:
        """
        Find the next group in the list of missions that has something to collect.

        Only a list that was just opened from the home screen can be trusted: a mark can mean mere
        news, and stays until then. If a group further down the list had something to collect, the
        game would have opened it instead of the list.

        :param now: The time.
        :return: Where to tap for it, or ``None`` to leave the list.
        """
        self._steps = 0
        if self._fresh:
            marks = self._marks()
            for place, (x, y) in marks.items():
                if self._count(now, place):
                    return x - 40, y + 40
            self._missions, self._marked = True, bool(marks)
        return None

    def _count(self, now: float, place: Point) -> bool:
        """
        Count that something is opened for its mark. From then on the list can't be trusted.

        :param now: The time.
        :param place: What stands for it.
        :return: Whether it may be opened, as it wasn't too often before.
        """
        if self._tried[place] >= TRIES:
            return False
        self._tried[place] += 1
        self._fresh = False
        self._watch.progress = now
        return True

    def _search(self, seen: Seen) -> Tap | Drag:
        """
        Get closer to a marked expansion: open its series, then go down until it shows.

        :param seen: What is seen of the list of expansions.
        :return: What to do.
        """
        for x, y in self._marks().values():
            if y < LOWEST:
                return Tap((x - 40, y + 40))
        dots = seen.places.get(Sign.SERIES)
        if not dots:
            return Tap(NEXT_SERIES)
        if self._steps % 2:  # every other time, as the tap can get lost: an open one just stays
            x, y = dots[0]
            return Tap((x - 9, y + 16))
        return SCROLL

    def _marks(self) -> dict[Point, Point]:
        """
        Find the marks in the last two looks. They hop every 3 seconds, and one look can miss them.

        :return: Where each is, after the part of the screen it is in, which stays the same.
        """
        return {(x // 450, y // 100): (x, y) for look in self._looks for x, y in look}
