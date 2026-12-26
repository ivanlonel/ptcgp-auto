"""Decide what to do about what the game shows. It has no clock and no phone: it is told both."""

from dataclasses import dataclass, field
from enum import StrEnum
from math import inf
from typing import TYPE_CHECKING, Final

from pydantic import BaseModel

from ptcgp_auto.screen import Seen, Sign

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from ptcgp_auto.screen import Point

__all__ = [
    "REACTION",
    "STUCK",
    "Action",
    "Bot",
    "Drag",
    "Match",
    "Pace",
    "Restart",
    "Result",
    "Stop",
    "Tap",
    "Trouble",
    "Watch",
]

ACTIVE: Final = (450, 935)
"""Where the first Pokémon goes in turn zero: the Active Spot."""
HAND: Final = ((235, 1540), (310, 1540), (383, 1540), (455, 1540), (590, 1540))
"""Where to take hold of each card of the opening hand."""
TURN: Final = 85
"""How long a turn takes at least when its player lets its 90 seconds pass."""
CARD: Final = 4
"""How long the game takes to accept a card, or to give it back, in seconds."""
REACTION: Final = 2
"""How long a button gets to react to a tap, in seconds."""
LEAVING: Final = 10
"""How long the game takes to leave a match or its result, in seconds. Its buttons still show."""
NO: Final = (255, 1065)
"""Where the answer *No* is, under the question whether to go on with a battle."""
THANKS: Final = 3
"""How often to try to thank the opponent."""
PUNCTUAL: Final = 5
"""How long after one look at a match the next still catches things in time, in seconds."""
SHOWING_UP: Final = 15
"""How long a game that was just started may stay out of sight, in seconds."""
STARTING: Final = 180
"""How long it gets to show something the bot knows, in seconds."""
UNKNOWN: Final = 60
"""How long the game may show nothing the bot knows, in seconds."""
STUCK: Final = 360
"""How long a match, or the way to one, may stand still besides the wait, in seconds."""
LONGEST: Final = 600
"""How long to wait at most before trying again, in seconds."""
SOON: Final = 600
"""How soon, once the bot is back, another login shows that somebody is playing, in seconds."""
LOGGED_IN: Final = "another device logged in"
"""What the bot says when it no longer has the account."""

OUR_TURN: Final = frozenset({Sign.END_ANYWAY, Sign.END_TURN})
"""The buttons that end the player's turn: the usual one can bring up the other, to confirm."""
PLAYING: Final = OUR_TURN | {
    Sign.SETUP,
    Sign.BATTLE,
    Sign.CLOCK,
    Sign.MENU,
    Sign.SURRENDER,
    Sign.CONFIRM,
}
"""The signs of a match that goes on."""
SURRENDERING: Final = frozenset({Sign.CONFIRM, Sign.SURRENDER, Sign.MENU})
"""The buttons that lead to a surrender."""
OVER: Final = frozenset({Sign.CONTINUE, Sign.EMBLEM, Sign.NEXT, Sign.THANKS, Sign.WON, Sign.LOST})
"""The signs of a match that has ended."""
ORDER: Final = (
    Sign.RESUME,
    Sign.RESUME_SOLO,
    Sign.FORFEIT,
    Sign.SAVED,
    Sign.RETRY,
    Sign.OK,
    Sign.OFFLINE,
    Sign.THANKS,
    Sign.CLOSE,
    Sign.NEXT,
    Sign.CONTINUE,
    Sign.EMBLEM,
    Sign.START,
    Sign.SEARCHING,
    Sign.BATTLE,
    Sign.SETUP,
    Sign.END_ANYWAY,
    Sign.END_TURN,
    Sign.CONFIRM,
    Sign.SURRENDER,
    Sign.MENU,
    Sign.TITLE,
    Sign.EVENT,
    Sign.VERSUS,
    Sign.BATTLE_TAB,
    Sign.BATTLE_MENU,
)
"""Which sign to answer first when there are several: what covers the others."""
SETTLING: Final[Mapping[Sign, float]] = {
    Sign.OFFLINE: inf,  # goes away by itself
    Sign.SEARCHING: inf,  # so does this
    Sign.CLOSE: REACTION,  # shows before the rest of its pop-up does
    Sign.BATTLE_MENU: 10,  # is all that shows while a page loads
}
"""How long to let a sign be before answering it, in seconds, when not at once."""


class Trouble(StrEnum):
    """Why there is nothing to see."""

    NO_ANSWER = "BlueStacks doesn't answer"
    """It is starting, or frozen."""
    GAME_CLOSED = "game closed"
    """The phone shows something else."""
    BLUESTACKS_CLOSED = "BlueStacks closed"
    """The instance has no window."""


@dataclass(frozen=True, slots=True)
class Tap:
    """Tap the screen."""

    at: Point
    """Where."""


@dataclass(frozen=True, slots=True)
class Drag:
    """Drag something across the screen."""

    start: Point
    """Where it is."""
    end: Point
    """Where to drop it."""
    seconds: float = 0.4
    """How long to take."""


@dataclass(frozen=True, slots=True)
class Restart:
    """Start the game again, and BlueStacks too if need be."""

    reason: str
    """What is wrong."""
    delay: float = 0
    """How long to wait first, in seconds."""
    bluestacks: bool = False
    """Whether to close BlueStacks and open it again, too, even if it answers."""

    @property
    def story(self) -> str:
        """What is wrong and what the bot does about it, in a few words."""
        what = " BlueStacks" if self.bluestacks else ""
        later = f" in {self.delay / 60:.0f} min" if self.delay else ""
        return f"{self.reason}, restarting{what}{later}"


@dataclass(frozen=True, slots=True)
class Stop:
    """Stop: what was asked for is done, or something came in between."""

    reason: str = ""
    """What came in between, if anything."""


type Action = Tap | Drag | Restart | Stop
"""What to do."""


class Result(StrEnum):
    """How a match ended for the bot."""

    WON = "won"
    LOST = "lost"
    UNKNOWN = "unknown"
    """The bot didn't see it, because the game closed or another device logged in just then."""


class Match(BaseModel):
    """What the log keeps of a match. All times are in seconds."""

    result: Result
    """How it ended."""
    played_first: bool | None = None
    """Whether the bot played first. Unknown when it joined after turn zero."""
    turn_zero: float | None = None
    """How long turn zero took: the opponent's time, unless they were faster than the bot."""
    their_turn: float | None = None
    """How long the opponent's first turn took, if the bot saw it begin."""
    waited: float | None = None
    """How far into our turn after that the bot got, until it surrendered or the opponent quit."""
    really_playing: bool = False
    """Whether the opponent was, so that there was nothing to wait for."""
    surrendered: bool = False
    """Whether the bot did."""

    @property
    def story(self) -> str:
        """Why it ended as it did, in a few words."""
        match self.result:
            case Result.UNKNOWN:
                story = "never saw the result"
            case Result.LOST if not self.surrendered:
                story = "lost without surrendering"
            case Result.LOST if self.really_playing:
                story = "opponent was really playing, surrendered"
            case Result.LOST:
                story = f"waited {self.waited:.0f} s, surrendered"
            case _ if self.waited is not None:
                story = f"opponent quit {self.waited:.0f} s into our turn"
            case _ if self.their_turn is not None:
                story = "opponent quit during their first turn"
            case _ if self.turn_zero is not None:
                story = "opponent quit during turn zero"
            case _:
                story = "opponent quit"
        return story


@dataclass(slots=True)
class Pace:
    """Something that is done again and again, but ever more slowly."""

    pause: float
    """How long to wait after the next time, in seconds."""
    due: float = -inf
    """When it may be done next."""

    def take(self, now: float) -> bool:
        """
        Do it, if it is time.

        :param now: The time.
        :return: Whether it is.
        """
        if now < self.due:
            return False
        self.due = now + self.pause
        self.pause = min(2 * self.pause, LONGEST)
        return True


@dataclass(slots=True)
class Watch:  # pylint: disable=too-many-instance-attributes  # one per thing to remember
    """Notices when the game is gone, lost or stuck, or when another device has the account."""

    patience: float
    """How long it may stand still, in seconds."""
    resume_after: float | None = None
    """How long to leave the account to another device, in seconds, if the bot is to come back."""
    restarts: Pace = field(default_factory=lambda: Pace(60))
    """When it may be started again."""
    errors: Pace = field(default_factory=lambda: Pace(5))
    """When an error it shows may be answered again."""
    started: float | None = None
    """When it was first looked at since it was started."""
    known: float = 0
    """When it last showed something the bot knows."""
    progress: float = 0
    """When a match last got further."""
    here: bool = False
    """Whether the bot has logged in or played since it started, or last left the account."""
    back: float = -inf
    """When the bot last came back after another device had the account."""

    def relax(self) -> None:
        """Forget past trouble, as a match goes on: what comes next has nothing to do with it."""
        self.restarts, self.errors, self.here = Pace(60), Pace(5), True

    def check(self, now: float, seen: Seen | Trouble) -> Restart | Stop | None:
        """
        Tell whether the game has to be started again, or left alone.

        :param now: The time.
        :param seen: What is seen.
        :return: The order to start it, if so and if it is time, or to stop.
        """
        signs = seen.signs if isinstance(seen, Seen) else {}
        taken = Sign.TAKEN in signs
        self.here |= Sign.TITLE in signs
        if taken and self.here:
            return self._give_way(now)
        if self.started is None:
            self.started = self.progress = now
            self.known = now + STARTING - UNKNOWN
        # A login from before the bot was here is an old one: the user wants the account here now.
        reason = LOGGED_IN if taken else self._reason(now, seen, now - self.started)
        again = self.restarts.due > -inf
        if reason is None or not self.restarts.take(now):
            return None
        self.started = None
        # If starting the game again didn't end its crashes, they may come from BlueStacks itself.
        return Restart(reason, bluestacks=again and seen is Trouble.GAME_CLOSED)

    def _give_way(self, now: float) -> Restart | Stop:
        """
        Leave the account to the device that has logged in to it.

        :param now: The time.
        :return: The order to stop, or to start the game again, which takes the account back.
        """
        if self.resume_after is None or now - self.back < SOON:
            return Stop(LOGGED_IN)
        self.here, self.started, self.back = False, None, now + self.resume_after
        return Restart(LOGGED_IN, self.resume_after)

    def _reason(self, now: float, seen: Seen | Trouble, age: float) -> str | None:
        """
        Tell what is wrong with the game.

        :param now: The time.
        :param seen: What is seen.
        :param age: How long ago it was started.
        :return: What is wrong, if anything.
        """
        if seen is Trouble.BLUESTACKS_CLOSED or (
            seen is Trouble.GAME_CLOSED and age >= SHOWING_UP
        ):
            return seen.value
        if isinstance(seen, Seen) and seen.signs:
            self.known = now
        elif now - self.known >= UNKNOWN:
            known = f"nothing it knows for {UNKNOWN} s"
            return seen.value if isinstance(seen, Trouble) else known
        if now - self.progress >= self.patience:
            return f"no progress for {self.patience / 60:.0f} min"
        return None


@dataclass(slots=True)
class _Course:  # pylint: disable=too-many-instance-attributes  # one per thing to remember
    """How the match in progress goes, or that there is none. It keeps the time of each step."""

    sought: bool = False
    """Whether the game has looked for an opponent."""
    last: float = -inf
    """When it was last seen to go on."""
    turn_zero: float | None = None
    """When turn zero was first seen."""
    plays_first: bool = True
    """Whether nothing has said that the opponent does."""
    battle: float | None = None
    """When the battle was first seen, after turn zero."""
    passing: bool = False
    """Whether the match's first turn is ours, and the bot passes it."""
    theirs: float = inf
    """When the opponent's first turn was first seen, or else the turn we passed was last seen."""
    timed: bool = False
    """Whether theirs began then, as far as the bot can tell."""
    turn: float | None = None
    """When our turn after theirs was first seen."""
    surrender: float = inf
    """When to surrender."""
    benched: int = 0
    """How many looks in a row have shown a Pokémon on the opponent's bench, in our turn."""
    really_playing: bool = False
    """Whether the opponent is."""
    surrendered: bool = False
    """Whether the bot has."""
    over: float | None = None
    """When its end was first seen."""
    result: Result = Result.UNKNOWN
    """How it ended."""
    card: int = 0
    """How many cards have been tried in turn zero."""
    card_due: float = -inf
    """When the next one may be."""
    thanks: int = 0
    """How often the opponent has been thanked."""

    @property
    def began(self) -> bool:
        """Whether there is a match."""
        return self.last > -inf or self.over is not None

    def note(self, now: float, seen: Seen, wait: float) -> bool:
        """
        Note what a look says of the match.

        :param now: The time.
        :param seen: What is seen.
        :param wait: How long to wait for the opponent, in seconds.
        :return: Whether the match has got further.
        """
        signs = seen.signs.keys()
        self.sought |= Sign.SEARCHING in signs
        ended = self.sought and signs & {Sign.WON, Sign.LOST}
        if not (self.began or signs & PLAYING or ended):
            return False
        steps = self.began, self.turn_zero, self.battle, self.turn, self.over
        self.plays_first &= Sign.SECOND not in signs
        if Sign.SETUP in signs and self.turn_zero is None:
            self.turn_zero = now
        if Sign.BATTLE in signs:
            self.card_due = now + CARD
        if Sign.CLOCK in signs and self.battle is None:
            self.battle = now
            if not self.plays_first:
                self.theirs, self.timed = now, now - self.last <= PUNCTUAL
        gone = Sign.OFFLINE in signs or now - self.last > PUNCTUAL
        if self.passing and gone and signs & PLAYING and self.last - self.theirs <= PUNCTUAL:
            self.timed = False  # the pass may not have got through
        if signs & OUR_TURN:
            self._note_our_turn(now, wait, benched=seen.benched)
        if signs & PLAYING:
            self.last = now
        if signs & OVER and self.over is None:
            self.over = now
        if Sign.WON in signs:
            self.result = Result.WON
        elif Sign.LOST in signs:
            self.result = Result.LOST
        return steps != (self.began, self.turn_zero, self.battle, self.turn, self.over)

    def _note_our_turn(self, now: float, wait: float, *, benched: bool) -> None:
        """
        Set whether to pass our turn or, by what the opponent has done, when to surrender.

        :param now: The time.
        :param wait: How long to wait for them, in seconds.
        :param benched: Whether they seem to have a Pokémon on the bench.
        """
        self.benched = self.benched + 1 if benched else 0
        # One look isn't enough: an animation can look like a health bar.
        self.really_playing |= self.benched > 1
        if self.turn is None:
            # The opponent's turn takes longer than that: if ours is back sooner, it never ended.
            same = now - self.theirs <= PUNCTUAL
            if self.plays_first and self.turn_zero is not None and same:
                self.passing = self.timed = not self.really_playing
                self.theirs = now
            else:
                self.passing = False
                self.turn, self.surrender = now, now + wait
                if self.timed:
                    self.really_playing |= now - self.theirs < TURN
        if self.really_playing:
            self.surrender = min(self.surrender, now)

    def next_card(self, now: float) -> Drag | None:
        """
        Try to put the next card of the hand down.

        ponytail: it tries them in turn, up to 16 s. The game outlines the ones that can go down
        in cyan: read that if turn zero ever has to be faster.

        :param now: The time.
        :return: The move, unless the last card may still be on its way.
        """
        if now < self.card_due:
            return None
        self.card_due = now + CARD
        self.card += 1
        return Drag(HAND[(self.card - 1) % len(HAND)], ACTIVE)

    def match(self) -> Match:
        """
        Sum the match up.

        :return: What the log keeps of it.
        """
        end = self.last if self.over is None else self.over
        theirs = self.theirs if self.timed else None
        return Match(
            result=self.result,
            played_first=None if self.turn_zero is None else self.plays_first,
            turn_zero=_lapse(self.turn_zero, self.battle, end),
            their_turn=_lapse(theirs, self.turn, end),
            waited=_lapse(self.turn, min(self.surrender, end)),
            really_playing=self.really_playing,
            surrendered=self.surrendered,
        )


class Bot:
    """Plays matches: puts a Pokémon down, waits, and surrenders if the opponent doesn't."""

    def __init__(
        self,
        report: Callable[[Match], None],
        wait: float = 70,
        matches: float = inf,
        wins: float = inf,
        *,
        resume_after: float | None = None,
    ) -> None:
        """
        Get ready for the first match.

        :param report: What to do with a match once it is over.
        :param wait: How long to wait for the opponent once their first turn is over, in seconds.
        :param matches: After how many matches to stop.
        :param wins: After how many wins to stop.
        :param resume_after: How long to leave the account to another device that logs in, in
            seconds, if the bot is to come back at all.
        """
        self._report: Final = report
        self._wait: Final = wait
        self._left: Final = {"matches": matches, "wins": wins}
        self._course = _Course()
        self._watch: Final = Watch(STUCK + wait, resume_after)
        self._tapped: Final[dict[Sign, float]] = {}
        self._top: tuple[Sign | None, float] = None, 0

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
            return order
        return self._answer(now, seen.signs) if isinstance(seen, Seen) else None

    def _note(self, now: float, seen: Seen) -> None:
        """
        Note what a look says of the matches.

        :param now: The time.
        :param seen: What is seen.
        """
        if seen.signs.keys() & {Sign.START, Sign.FORFEIT, Sign.TAKEN} or (
            Sign.SETUP in seen.signs and self._course.over is not None
        ):
            self._finish()
        if self._course.note(now, seen, self._wait):
            self._watch.progress = now
            self._watch.relax()

    def _finish(self) -> None:
        """Report the match that was going on, if there was one."""
        course, self._course = self._course, _Course()
        if course.began:
            match = course.match()
            self._left["matches"] -= 1
            self._left["wins"] -= match.result is Result.WON
            self._report(match)

    def _answer(self, now: float, signs: Mapping[Sign, Point]) -> Action | None:
        """
        Answer the sign that matters most.

        :param now: The time.
        :param signs: The signs on the screen, and where to tap for them.
        :return: What to do, or ``None`` to wait.
        """
        sign = next((sign for sign in ORDER if sign in signs and self._applies(now, sign)), None)
        if sign is not self._top[0]:
            self._top = sign, now
        if sign is None or now - self._top[1] < SETTLING.get(sign, 0):
            return None
        match sign:
            case Sign.START if min(self._left.values()) <= 0:
                return Stop()
            case Sign.SETUP:
                return self._course.next_card(now)
            case Sign.RESUME_SOLO:
                return self._tap(now, sign, NO)
            case Sign.RETRY | Sign.OK:
                return Tap(signs[sign]) if self._watch.errors.take(now) else None
            case _:
                return self._tap(now, sign, signs[sign])

    def _applies(self, now: float, sign: Sign) -> bool:
        """
        Tell whether a sign asks for an answer at all.

        :param now: The time.
        :param sign: The sign.
        :return: Whether it does.
        """
        if sign is Sign.MENU and now - self._tapped.get(Sign.CONFIRM, -inf) < LEAVING:
            return False
        if sign in OUR_TURN:
            return self._course.passing and not self._course.benched
        if sign in SURRENDERING:
            return now >= self._course.surrender
        return sign is not Sign.THANKS or self._course.thanks < THANKS

    def _tap(self, now: float, sign: Sign, point: Point) -> Tap | None:
        """
        Tap a sign, unless it was just tapped.

        :param now: The time.
        :param sign: The sign.
        :param point: Where to tap for it.
        :return: The tap, if there is one.
        """
        if now - self._tapped.get(sign, -inf) < (LEAVING if sign is Sign.NEXT else REACTION):
            return None
        self._tapped[sign] = now
        self._course.thanks += sign is Sign.THANKS
        self._course.surrendered |= sign is Sign.CONFIRM
        return Tap(point)


def _lapse(start: float | None, *ends: float | None) -> float | None:
    r"""
    Tell how long something took.

    :param start: When it began, if it did.
    :param \*ends: When it ended: the first that is known.
    :return: The seconds, to a tenth, or ``None`` when it never began.
    """
    if start is None:
        return None
    return round(next(end for end in ends if end is not None) - start, 1)
