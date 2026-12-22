"""Find BlueStacks, and use the phone in one of its instances: its window, Android and the game."""

import os
import re
import subprocess
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, Self
lazy import winreg  # which only Windows has, while the documentation is built on Linux

from pydantic import BaseModel, BeforeValidator, Field

from ptcgp_auto import window
from ptcgp_auto.screen import SCREEN, decode

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ptcgp_auto.screen import Image, Point

__all__ = ["BlueStacks", "Instance", "PhoneError", "Settings", "SetupError"]

ADB_PORT: Final = "5038"
"""Where BlueStacks' adb keeps its server. On the usual 5037 it could stop another adb's."""
GAME: Final = "jp.pokemon.pokemontcgp"
ACTIVITY: Final = f"{GAME}/com.unity3d.player.UnityPlayerActivity"
SETTING: Final = re.compile(r'bst\.(?:instance\.([^.]+)\.)?([^=]+)="(.*)"')
"""A line of ``bluestacks.conf``: the instance's identifier, if any, a name and its value."""


class SetupError(Exception):
    """Something the user has to put right first."""


class PhoneError(Exception):
    """The phone didn't do what it was told: it is starting, frozen or gone."""


class Settings(BaseModel):
    """What ``bluestacks.conf`` says of an instance."""

    name: str = Field(alias="display_name")
    """What the user calls it. It is also its window's title."""
    width: int = Field(alias="fb_width")
    """The width of its screen."""
    height: int = Field(alias="fb_height")
    """The height of its screen."""
    port: Annotated[int, BeforeValidator(lambda port: port or 0)] = Field(alias="status.adb_port")
    """Where its Android answered adb when it was last open, or 0 when it never was."""
    android_id: str = ""
    """What its Android calls itself, if BlueStacks tells."""

    @property
    def address(self) -> str:
        """Where adb finds its Android."""
        return f"127.0.0.1:{self.port}"


@dataclass(frozen=True, slots=True)
class BlueStacks:
    """An installation of BlueStacks."""

    adb: Sequence[str]
    """The command of its debug bridge."""
    player: Sequence[str]
    """The command that opens an instance."""
    settings: Path
    """Its ``bluestacks.conf``."""
    patience: float = 10
    """How long Android may take to answer, in seconds."""
    boot: float = 180
    """How long an instance may take to open, in seconds."""

    @classmethod
    def installed(cls) -> Self:
        """
        Find the installation on this computer.

        :return: The installation.
        :raise SetupError: When there is none.
        """
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\BlueStacks_nxt") as key:
                programs = Path(winreg.QueryValueEx(key, "InstallDir")[0])
                data = Path(winreg.QueryValueEx(key, "UserDefinedDir")[0])
        except FileNotFoundError as error:
            message = "BlueStacks 5 isn't installed on this computer"
            raise SetupError(message) from error
        return cls(
            adb=(str(programs / "HD-Adb.exe"), "-P", ADB_PORT),
            player=(str(programs / "HD-Player.exe"),),
            settings=data / "bluestacks.conf",
        )

    def read(self) -> dict[str, dict[str, str]]:
        """
        Read the settings.

        :return: Each instance's, by its identifier, and BlueStacks' own under an empty one.
        """
        settings: defaultdict[str, dict[str, str]] = defaultdict(dict)
        for line in self.settings.read_text(encoding="utf-8").splitlines():
            if found := SETTING.fullmatch(line):
                instance, name, value = found.groups("")
                settings[instance][name] = value
        return settings

    @property
    def program(self) -> str:
        """The file name of the program that shows an instance."""
        return Path(self.player[0]).name

    def instance(self, name: str | None = None) -> Instance:
        """
        Choose an instance.

        :param name: Its name, or the last word of it, or any other part that isn't a number. Not
            needed for the only one.
        :return: The instance.
        :raise SetupError: When the name fits none or several, or the bot can't use the instance.
        """
        try:
            settings = self.read()
            names = {
                key: of["display_name"] for key, of in settings.items() if "display_name" in of
            }
            key = _choose(names, name)
            chosen = Settings.model_validate(settings[key])
        except (OSError, ValueError) as error:
            message = f"{self.settings} can't be read just now: try again"
            raise SetupError(message) from error
        if settings[""].get("enable_adb_access") == "0":
            message = "turn BlueStacks' Android Debug Bridge on, in Settings > Advanced"
            raise SetupError(message)
        if (chosen.height, chosen.width) != SCREEN[:2]:
            message = (
                f"{chosen.name} is {chosen.width}x{chosen.height}: "
                f"set it to {SCREEN[1]}x{SCREEN[0]}, in Settings > Display"
            )
            raise SetupError(message)
        return Instance(self, key, chosen.name)


@dataclass(frozen=True, slots=True)
class Instance:
    """A phone in BlueStacks."""

    bluestacks: BlueStacks
    """The installation it belongs to."""
    key: str
    """What BlueStacks calls it, such as ``Pie64``."""
    name: str
    """What the user calls it."""

    def is_open(self) -> bool:
        """
        Tell whether its window is open.

        :return: Whether it is.
        """
        return window.is_open(self.name, self.bluestacks.program)

    def open(self) -> None:
        """
        Open its window, and wait until Android has started.

        :raise PhoneError: When it takes too long, or its program can't be started.
        """
        program, *arguments = self.bluestacks.player
        try:
            # It stays open when the bot ends.
            os.startfile(  # noqa: S606  # BlueStacks' own program
                program, arguments=subprocess.list2cmdline([*arguments, "--instance", self.key])
            )
        except OSError as error:
            message = f"{program} can't be started: {error.strerror}"
            raise PhoneError(message) from error
        deadline = time.monotonic() + self.bluestacks.boot
        while True:
            time.sleep(1)
            try:
                self._connect()
            except PhoneError:
                if time.monotonic() > deadline:
                    raise
            else:
                return

    def close(self) -> bool:
        """
        Close its window, and wait until it has ended.

        :return: Whether it did.
        """
        return window.close(self.name, self.bluestacks.program)

    def screenshot(self) -> Image:
        """
        Take a screenshot, connecting to Android first if needed.

        :return: The screenshot.
        :raise PhoneError: When Android doesn't answer.
        """
        try:
            answer = self._adb("exec-out", "screencap", "-p")
        except PhoneError:
            self._connect()
            answer = self._adb("exec-out", "screencap", "-p")
        try:
            return decode(answer.stdout)
        except ValueError as error:
            message = f"{self.name} sent no picture"
            raise PhoneError(message) from error

    def tap(self, point: Point) -> None:
        """
        Tap the screen.

        :param point: Where.
        :raise PhoneError: When Android doesn't answer.
        """
        x, y = point
        self._shell(f"input tap {x} {y}")

    def drag(self, start: Point, end: Point, seconds: float = 0.4) -> None:
        """
        Drag something across the screen. By default it is just slow enough for a card to follow.

        :param start: Where it is.
        :param end: Where to drop it.
        :param seconds: How long to take.
        :raise PhoneError: When Android doesn't answer.
        """
        (x, y), (to_x, to_y) = start, end
        self._shell(f"input swipe {x} {y} {to_x} {to_y} {seconds * 1000:.0f}")

    def game_in_front(self) -> bool:
        """
        Tell whether the game is what the phone shows.

        :return: Whether it is. While Android is switching apps nothing is, which counts as yes.
        :raise PhoneError: When Android doesn't answer.
        """
        focus = self._shell("dumpsys window | grep mCurrentFocus").stdout
        return b"Window{" not in focus or f"{GAME}/".encode() in focus

    def start_game(self) -> None:
        """
        Start the game, or bring it to the front. Open BlueStacks first if it is closed.

        :raise PhoneError: When Android doesn't answer, or is still starting.
        :raise SetupError: When the game isn't installed.
        """
        if self.is_open():
            self._connect()
        else:
            self.open()
        if b"does not exist" in self._shell(f"am start -n {ACTIVITY}").stderr:
            message = f"Pokémon TCG Pocket isn't installed on {self.name}"
            raise SetupError(message)

    def restart_game(self) -> None:
        """
        End the game and start it again, and BlueStacks as well if Android doesn't answer.

        :raise PhoneError: When it still doesn't.
        :raise SetupError: When the game isn't installed.
        """
        try:
            self._shell(f"am force-stop {GAME}")
        except PhoneError:
            self.close()
        self.start_game()

    def _shell(self, command: str) -> subprocess.CompletedProcess[bytes]:
        """
        Run a command in Android.

        :param command: The command.
        :return: What it printed.
        """
        return self._adb("shell", command)

    def _adb(self, *arguments: str) -> subprocess.CompletedProcess[bytes]:
        r"""
        Run adb on this phone.

        :param \*arguments: Its arguments.
        :return: What it printed.
        """
        return self._run("-s", self._settings().address, *arguments)

    def _connect(self) -> None:
        """
        Connect adb to Android, dropping the connection it had.

        :raise PhoneError: When Android isn't there or is still starting. Also when another phone
            answers instead, which it can while the instance is closed or just opening.
        """
        settings = self._settings()
        # It fails when there is none, which is just as well.
        self._run("disconnect", settings.address, check=False)
        answer = self._run("connect", settings.address).stdout
        if b"connected to" not in answer:  # and its exit code is 0 all the same
            raise PhoneError(answer.decode(errors="replace").strip())
        question = "getprop sys.boot_completed; settings get secure android_id"
        answer = self._run("-s", settings.address, "shell", question, check=False).stdout
        started, *android_id = answer.decode(errors="replace").split() or [""]
        if started != "1":
            message = f"{self.name} is still starting"
        elif settings.android_id not in {"", *android_id}:
            message = f"another phone answers at {settings.address}"
        else:
            return
        self._run("disconnect", settings.address, check=False)
        raise PhoneError(message)

    def _settings(self) -> Settings:
        """
        Look up its settings. The port can change each time the instance opens.

        :return: The settings.
        :raise PhoneError: When BlueStacks is just writing them.
        """
        try:
            return Settings.model_validate(self.bluestacks.read()[self.key])
        except (OSError, ValueError) as error:
            message = f"{self.bluestacks.settings} can't be read now"
            raise PhoneError(message) from error

    def _run(self, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
        r"""
        Run adb.

        :param \*arguments: Its arguments.
        :param check: Whether a failure is an error.
        :return: What it printed.
        :raise PhoneError: When it fails, or takes too long.
        """
        patience = self.bluestacks.patience
        try:
            return subprocess.run(  # noqa: S603  # BlueStacks' own program, without a shell
                [*self.bluestacks.adb, *arguments],
                capture_output=True,
                check=check,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=patience,
            )
        except subprocess.TimeoutExpired as error:
            message = f"{self.name} didn't answer in {patience} seconds"
            raise PhoneError(message) from error
        except subprocess.CalledProcessError as error:
            raise PhoneError(error.stderr.decode(errors="replace").strip()) from error
        except OSError as error:
            message = f"{self.bluestacks.adb[0]} can't be started: {error.strerror}"
            raise PhoneError(message) from error


def _choose(names: Mapping[str, str], wanted: str | None) -> str:
    """
    Find the instance the user means.

    :param names: The instances' names, by their identifiers.
    :param wanted: What the user calls it, if they said.
    :return: Its identifier.
    :raise SetupError: When that fits none or several.
    """
    if wanted is None and len(names) == 1:
        return next(iter(names))
    if wanted is not None:
        part = wanted.casefold()
        for fits in (str.__eq__, _ends_with_word, _contains_text):
            found = [key for key, name in names.items() if fits(name.casefold(), part)]
            if len(found) == 1:
                return found[0]
    known = ", ".join(names.values())
    message = f"say which instance to use, by its name or an unmistakable part of it: {known}"
    raise SetupError(message)


def _ends_with_word(name: str, word: str) -> bool:
    """
    Tell whether a name ends with a word, such as BlueStacks' own numbers.

    :param name: The name.
    :param word: The word.
    :return: Whether it does.
    """
    return name.endswith(f" {word}")


def _contains_text(name: str, part: str) -> bool:
    """
    Tell whether a name contains a part that says something, unlike the *1* of *11*.

    :param name: The name.
    :param part: The part.
    :return: Whether it does.
    """
    return part in name and not part.isdigit()
