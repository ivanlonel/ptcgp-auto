"""Play: look at the phone, ask the bot what to do about it, and do that."""

import time
from typing import TYPE_CHECKING

from ptcgp_auto.bluestacks import PhoneError, SetupError
from ptcgp_auto.bot import Drag, Restart, Stop, Tap, Trouble

if TYPE_CHECKING:
    from collections.abc import Callable

    from ptcgp_auto.bluestacks import Instance
    from ptcgp_auto.bot import Action
    from ptcgp_auto.screen import Image, Reader, Seen

__all__ = ["play"]


def play(
    phone: Instance,
    reader: Reader,
    decide: Callable[[float, Seen | Trouble], Action | None],
    complain: Callable[[str, Image | None], None],
    pause: float = 1,
) -> str:
    """
    Start the game, and play until the bot says to stop. Whatever goes wrong meanwhile is its job.

    :param phone: The phone to play on.
    :param reader: What reads the game's screen.
    :param decide: The bot's decision, by the time and what is seen then.
    :param complain: What to do about a problem, by what to tell the user about it and, if the game
        is started again, the last screen since it last was.
    :param pause: The time between two looks, in seconds.
    :return: Why the bot stopped, unless what was asked for is done.
    :raise SetupError: When the game isn't installed.
    """
    try:
        phone.start_game()
    except PhoneError as error:
        complain(str(error), None)
    screen = None
    while True:
        now = time.monotonic()
        seen: Seen | Trouble
        try:
            screen = phone.screenshot()
            seen = reader.read(screen)
            if not seen.signs and not phone.game_in_front():
                seen = Trouble.GAME_CLOSED
        except PhoneError:
            seen = Trouble.NO_ANSWER if phone.is_open() else Trouble.BLUESTACKS_CLOSED
        try:
            match decide(now, seen):
                case Stop(reason):
                    return reason
                case Tap(at):
                    phone.tap(at)
                case Drag(start, end, seconds):
                    phone.drag(start, end, seconds)
                case Restart() as restart:
                    complain(restart.story, screen)
                    screen = None
                    time.sleep(restart.delay)
                    if restart.bluestacks and not phone.close():
                        complain(f"{phone.name} didn't close", None)
                    phone.restart_game()  # which opens BlueStacks if it is closed
                case None:
                    pass
        # No reason to end: the next look shows it too. A game being updated seems to be missing.
        except (PhoneError, SetupError) as error:
            complain(str(error), None)
        time.sleep(max(0, now + pause - time.monotonic()))
