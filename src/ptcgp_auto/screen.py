"""Read the game's screen: which of the signs the bot knows are on it, and where to tap them."""

import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Final

import cv2
import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, NonNegativeInt, TypeAdapter

if TYPE_CHECKING:
    from collections.abc import Mapping

__all__ = [
    "HEALTH_BARS",
    "LANGUAGES",
    "MARGIN",
    "MATCH",
    "SCREEN",
    "Image",
    "Picture",
    "Place",
    "Point",
    "Reader",
    "Seen",
    "Sign",
    "decode",
    "encode",
]

type Image = npt.NDArray[np.uint8]
"""A screenshot, or a part of one: rows of blue, green and red."""
type Point = tuple[int, int]
"""A place on the screen, in pixels from its left and its top."""

LANGUAGES: Final = Path(__file__).parent / "languages"
"""A folder of pictures per language, and ``common``, with the icons all of them share."""
SCREEN: Final = (1600, 900, 3)
"""The shape of the only screen the pictures fit."""
MARGIN: Final = 12
"""How far, in pixels, a sign may be from its usual place."""
MATCH: Final = 0.8
"""
How much, from -1 to 1, a sign must look like its picture.

On 4,296 recorded screens a sign that was there scored more, and one that wasn't scored 0.70 at
most. Only signs fading in or out fell between.
"""
HEALTH_BARS: Final = (np.s_[182:189, 306:355], np.s_[182:189, 485:534], np.s_[182:189, 664:713])
"""Where the health of each Pokémon on the opponent's bench shows, in green while it is whole."""


class Sign(StrEnum):
    """What the bot looks for on the screen, named after its picture."""

    BATTLE = "battle"
    """The button that ends turn zero, once a Basic Pokémon is down."""
    BATTLE_MENU = "battle_menu"
    """The battle menu's icon in the bottom bar, on any of its pages. It leads to the first."""
    BATTLE_TAB = "battle_tab"
    """The battle menu's icon in the bottom bar, while another menu is open."""
    CLOCK = "clock"
    """The icon beside the player's remaining time: the battle has begun."""
    CLOSE = "close"
    """The ✕ under a pop-up."""
    CONFIRM = "confirm"
    """The button that confirms a surrender."""
    CONTINUE = "continue"
    """*Tap to continue*, on a result's first pages."""
    EMBLEM = "emblem"
    """*Tap to continue*, under a new emblem."""
    END_TURN = "end_turn"
    """The button that ends the player's turn: it is their turn."""
    EVENT = "event"
    """The button of the event matches."""
    LOST = "lost"
    """The title of a defeat."""
    MENU = "menu"
    """The ☰ of a match, from turn zero on."""
    NEXT = "next"
    """The button that leaves a result's last page."""
    OFFLINE = "offline"
    """The notice of an unstable connection, which goes away by itself."""
    OK = "ok"
    """The button under an error that ends the session."""
    RESUME = "resume"
    """The question whether to go on with an interrupted battle."""
    RETRY = "retry"
    """The button under a communication error."""
    SEARCHING = "searching"
    """The notice that the game is looking for an opponent."""
    SECOND = "second"
    """The notice, in turn zero, that the opponent plays first. It comes and goes."""
    SETUP = "setup"
    """The time left in turn zero."""
    START = "start"
    """The button that starts a match."""
    SURRENDER = "surrender"
    """The button that surrenders, in a match's menu."""
    THANKS = "thanks"
    """The button that thanks the opponent."""
    TITLE = "title"
    """The title screen."""
    VERSUS = "versus"
    """The button of the matches against people."""
    WON = "won"
    """The title of a victory."""


def decode(data: bytes) -> Image:
    """
    Turn a picture file's contents into the picture.

    :param data: The contents.
    :return: The picture.
    :raise ValueError: When it isn't one.
    """
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if image is None:
        message = "not a picture"
        raise ValueError(message)
    return image.astype(np.uint8)


def encode(image: Image) -> bytes:
    """
    Turn a picture into a PNG file's contents.

    OpenCV could write the file itself, but not below a folder with an accent in its name.

    :param image: The picture.
    :return: The contents.
    """
    return cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 9])[1].tobytes()


class Place(BaseModel):
    """What a language's ``signs.toml`` says of a picture."""

    model_config = ConfigDict(extra="forbid")

    at: tuple[NonNegativeInt, NonNegativeInt]
    """The place of its top left corner on the screen."""
    tap: tuple[NonNegativeInt, NonNegativeInt] | None = None
    """Where to tap for it, when that isn't its middle."""


@dataclass(frozen=True, slots=True)
class Picture:
    """A sign's picture, and its usual place on the screen."""

    image: Image
    """What the sign looks like."""
    place: Place
    """Where it is."""

    @property
    def area(self) -> tuple[slice, slice]:
        """The rows and columns of the screen where the sign is looked for."""
        (x, y), (height, width) = self.place.at, self.image.shape[:2]
        return (
            np.s_[max(y - MARGIN, 0) : y + height + MARGIN],
            np.s_[max(x - MARGIN, 0) : x + width + MARGIN],
        )

    def find(self, screen: Image) -> Point | None:
        """
        Look for the sign on a screen.

        :param screen: The screen.
        :return: Where to tap for the sign, or ``None`` when it isn't there.
        """
        rows, columns = self.area
        scores = cv2.matchTemplate(screen[rows, columns], self.image, cv2.TM_CCOEFF_NORMED)
        _, score, _, (x, y) = cv2.minMaxLoc(scores)
        if score < MATCH:
            return None
        height, width = self.image.shape[:2]
        return self.place.tap or (columns.start + x + width // 2, rows.start + y + height // 2)


@dataclass(frozen=True, slots=True)
class Seen:
    """What is on a screen."""

    signs: Mapping[Sign, Point]
    """Each sign that is there, and where to tap for it."""
    benched: bool = False
    """
    Whether the opponent has a Pokémon on the bench.

    Only sure while ``Sign.END_TURN`` shows: at other times the board moves, or notices cover it.
    """


class Reader:
    """Reads the game's screens in one language."""

    def __init__(self, language: str = "pt-BR", languages: Path = LANGUAGES) -> None:
        """
        Load the language's pictures.

        :param language: The name of its folder.
        :param languages: Where the languages' folders are.
        :raise OSError: When a folder or a picture is missing.
        :raise ValueError: When a sign has no picture, a picture has no sign or no place on the
            screen, or a file isn't what it should be.
        """
        self.pictures: Final = _load(languages / "common") | _load(languages / language)
        """The picture of each sign."""
        if missing := sorted(set(Sign) - self.pictures.keys()):
            message = f"{languages / language} says nothing of: {', '.join(missing)}"
            raise ValueError(message)

    def read(self, screen: Image) -> Seen:
        """
        Say what is on a screen.

        :param screen: The screen. One of another shape isn't the game's, and shows nothing.
        :return: What is on it.
        """
        if screen.shape != SCREEN:
            return Seen({})
        found = {sign: picture.find(screen) for sign, picture in self.pictures.items()}
        return Seen(
            {sign: point for sign, point in found.items() if point is not None},
            benched=any(_is_green(screen[area]) for area in HEALTH_BARS),
        )


def _load(folder: Path) -> dict[Sign, Picture]:
    """
    Load a folder of pictures.

    :param folder: The folder, with a ``signs.toml`` that names its pictures.
    :return: The picture of each sign it names.
    :raise ValueError: When it names an unknown sign, or a file isn't a picture that fits there.
    """
    places = tomllib.loads((folder / "signs.toml").read_text(encoding="utf-8"))
    pictures = {}
    for sign, place in TypeAdapter(dict[Sign, Place]).validate_python(places).items():
        path = folder / f"{sign}.png"
        try:
            image = decode(path.read_bytes())
        except ValueError as error:
            message = f"{path} isn't a picture"
            raise ValueError(message) from error
        (x, y), (height, width) = place.at, image.shape[:2]
        if y + height > SCREEN[0] or x + width > SCREEN[1]:
            message = f"{path} doesn't fit on the screen at {place.at}"
            raise ValueError(message)
        pictures[sign] = Picture(image, place)
    return pictures


def _is_green(part: Image) -> bool:
    """
    Tell a whole health bar from the bare board.

    :param part: The part of the screen where the bar would be.
    :return: Whether most of it is the green of health.
    """
    hue_saturation_value = cv2.cvtColor(part, cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hue_saturation_value, np.array([72, 151, 171]), np.array([86, 255, 255]))
    return bool(np.count_nonzero(green) > green.size / 2)
