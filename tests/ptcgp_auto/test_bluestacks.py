"""Tests for finding and driving BlueStacks, against programs that stand in for its own."""

import ctypes
import time
import winreg
from ctypes import wintypes
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import numpy as np
import pytest
from numpy.testing import assert_array_equal

from ptcgp_auto.bluestacks import BlueStacks, Instance, PhoneError, SetupError
from ptcgp_auto.screen import encode
from tests.fakes import ANDROID, GAME, LAUNCHER, SETTINGS

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture(name="local_machine")
def local_machine_fixture() -> Iterator[winreg.HKEYType]:
    """
    Put an empty registry key in the place of HKEY_LOCAL_MACHINE, for this process only.

    :yield: The key.
    """
    override = ctypes.WinDLL("advapi32").RegOverridePredefKey
    override.argtypes = [wintypes.HKEY, wintypes.HKEY]
    name = rf"Software\ptcgp-auto-{uuid4()}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, name) as key:
        assert override(winreg.HKEY_LOCAL_MACHINE, key.handle) == 0
        yield key
        assert override(winreg.HKEY_LOCAL_MACHINE, None) == 0
    for part in (r"\SOFTWARE\BlueStacks_nxt", r"\SOFTWARE", ""):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, name + part)
        except FileNotFoundError:
            continue


def done(folder: Path) -> list[str]:
    """
    Tell what was done to the phone.

    :param folder: The folder with its state.
    :return: The commands that act on it, in order.
    """
    return (folder / "done").read_text().splitlines()


def test_an_installation_is_found_by_the_registry(local_machine: winreg.HKEYType) -> None:
    """BlueStacks and its settings can be on any disk. Its adb runs apart from any other."""
    with winreg.CreateKey(local_machine, r"SOFTWARE\BlueStacks_nxt") as key:
        winreg.SetValueEx(key, "InstallDir", 0, winreg.REG_SZ, "D:\\Games\\BlueStacks_nxt\\")
        winreg.SetValueEx(key, "UserDefinedDir", 0, winreg.REG_SZ, "E:\\Data")

    assert BlueStacks.installed() == BlueStacks(
        adb=("D:\\Games\\BlueStacks_nxt\\HD-Adb.exe", "-P", "5038"),
        player=("D:\\Games\\BlueStacks_nxt\\HD-Player.exe",),
        settings=Path("E:/Data/bluestacks.conf"),
    )


@pytest.mark.usefixtures("local_machine")
def test_a_computer_without_bluestacks_is_refused() -> None:
    """The message says what to install."""
    with pytest.raises(SetupError, match="BlueStacks 5 isn't installed"):
        BlueStacks.installed()


@pytest.mark.parametrize(
    ("wanted", "key"),
    [
        ("BlueStacks App Player", "Pie64"),
        ("1", "Pie64_1"),
        ("player 1", "Pie64_1"),
        ("cole", "Tiramisu64"),
        ("COLEÇÃO", "Tiramisu64"),
    ],
)
def test_an_instance_is_chosen_by_part_of_its_name(
    bluestacks: BlueStacks, wanted: str, key: str
) -> None:
    """The whole name wins over the end of one, and that over any other part."""
    assert bluestacks.instance(wanted).key == key


@pytest.mark.parametrize("wanted", ["BlueStacks", "nobody", None])
def test_an_unclear_choice_lists_the_instances(bluestacks: BlueStacks, wanted: str | None) -> None:
    """Playing on the wrong account would be worse than stopping."""
    names = "BlueStacks App Player, BlueStacks App Player 1, BlueStacks App Player 11, Coleção"

    with pytest.raises(SetupError, match=names):
        bluestacks.instance(wanted)


def test_the_only_instance_needs_no_name(folder: Path, bluestacks: BlueStacks) -> None:
    """Most people have one. A name that doesn't fit it is wrong all the same."""
    lines = SETTINGS.splitlines()
    only = "\n".join(line for line in lines if "Pie64" not in line)
    (folder / "bluestacks.conf").write_text(only, encoding="utf-8")

    assert bluestacks.instance(None).key == "Tiramisu64"
    with pytest.raises(SetupError, match="say which instance"):
        bluestacks.instance("nobody")


def test_a_number_is_a_word_of_its_own(folder: Path, bluestacks: BlueStacks) -> None:
    """*1* isn't *11*, which may be somebody else's account."""
    lines = SETTINGS.splitlines()
    others = "\n".join(line for line in lines if "Pie64_1." not in line)
    (folder / "bluestacks.conf").write_text(others, encoding="utf-8")

    with pytest.raises(SetupError, match="say which instance"):
        bluestacks.instance("1")


@pytest.mark.parametrize("size", ["900x1920", "1080x1600", "1600x900"])
def test_another_screen_size_is_refused(folder: Path, bluestacks: BlueStacks, size: str) -> None:
    """The pictures only fit one size, so the bot would see nothing."""
    width, height = size.split("x")
    settings = SETTINGS.replace('width="900"', f'width="{width}"')
    settings = settings.replace('height="1600"', f'height="{height}"')
    (folder / "bluestacks.conf").write_text(settings, encoding="utf-8")

    with pytest.raises(SetupError, match=f"{size}.*900x1600"):
        bluestacks.instance("Coleção")


def test_settings_that_cannot_be_read_are_refused(folder: Path, bluestacks: BlueStacks) -> None:
    """BlueStacks may be writing them just then. The message says to try again."""
    settings = folder / "bluestacks.conf"
    settings.write_text(SETTINGS[: SETTINGS.index("bst.instance.Tiramisu64.fb")], encoding="utf-8")

    with pytest.raises(SetupError, match="try again"):
        bluestacks.instance("Coleção")

    settings.unlink()

    with pytest.raises(SetupError, match="try again"):
        bluestacks.instance("Coleção")


def test_adb_turned_off_is_refused(folder: Path, bluestacks: BlueStacks) -> None:
    """The message says where to turn it on."""
    off = SETTINGS.replace('adb_access="1"', 'adb_access="0"')
    (folder / "bluestacks.conf").write_text(off, encoding="utf-8")

    with pytest.raises(SetupError, match="Android Debug Bridge"):
        bluestacks.instance("1")


def test_a_screenshot_is_what_the_phone_shows(folder: Path, phone: Instance) -> None:
    """The first call connects by itself."""
    picture = np.random.default_rng(0).integers(0, 256, (1600, 900, 3), np.uint8)
    (folder / "screen.png").write_bytes(encode(picture))

    assert_array_equal(phone.screenshot(), picture)


def test_a_lost_connection_is_made_again(folder: Path, phone: Instance) -> None:
    """Once Android has started again, adb holds on to a connection that is dead."""
    (folder / "screen.png").write_bytes(encode(np.zeros((1600, 900, 3), np.uint8)))
    phone.screenshot()
    (folder / "android").write_text(f"{ANDROID} second run")

    assert phone.screenshot().shape == (1600, 900, 3)


def test_a_phone_that_does_not_answer_is_an_error(folder: Path, phone: Instance) -> None:
    """The caller decides what to do about it."""
    (folder / "android").unlink()

    with pytest.raises(PhoneError, match="unable to connect"):
        phone.screenshot()


@pytest.mark.parametrize(
    "text", [None, "", SETTINGS[: SETTINGS.index("bst.instance.Tiramisu64.fb")]]
)
def test_half_written_settings_are_an_error(
    folder: Path, phone: Instance, text: str | None
) -> None:
    """BlueStacks writes them now and then, and the bot must live through that."""
    settings = folder / "bluestacks.conf"
    settings.unlink()
    if text is not None:
        settings.write_text(text, encoding="utf-8")

    with pytest.raises(PhoneError, match="can't be read"):
        phone.screenshot()


def test_half_a_screenshot_is_an_error(folder: Path, phone: Instance) -> None:
    """The connection can break in the middle of one."""
    (folder / "screen.png").write_bytes(b"error: closed")

    with pytest.raises(PhoneError, match="no picture"):
        phone.screenshot()


def test_a_command_that_hangs_is_an_error(folder: Path, bluestacks: BlueStacks) -> None:
    """A frozen Android must not freeze the bot."""
    (folder / "hung").touch()
    phone = replace(bluestacks, patience=0.5).instance("Coleção")
    start = time.monotonic()

    with pytest.raises(PhoneError, match="didn't answer"):
        phone.screenshot()

    assert time.monotonic() - start < 10


def test_taps_and_drags_reach_the_phone(folder: Path, phone: Instance) -> None:
    """A drag takes long enough for the game to see a card being moved."""
    (folder / "screen.png").write_bytes(encode(np.zeros((1600, 900, 3), np.uint8)))
    phone.screenshot()

    phone.tap((449, 1288))
    phone.drag((235, 1540), (450, 935))
    phone.drag((600, 1200), (600, 800), 2)

    assert done(folder) == [
        "tap 449 1288",
        "swipe 235 1540 450 935 400",
        "swipe 600 1200 600 800 2000",
    ]


@pytest.mark.parametrize(
    ("focus", "in_front"),
    [
        (GAME, True),
        (LAUNCHER, False),
        ("Window{5e6f7a8 u0 Application Error: jp.pokemon.pokemontcgp}", False),
        ("null", True),
    ],
)
def test_the_game_is_known_to_be_in_front(
    folder: Path, phone: Instance, focus: str, *, in_front: bool
) -> None:
    """After a crash another app is. While Android switches apps, none is: that isn't a crash."""
    (folder / "connected").write_text((folder / "android").read_text())
    (folder / "focus").write_text(focus)

    assert phone.game_in_front() is in_front


def test_the_game_starts_wherever_the_phone_is(folder: Path, phone: Instance) -> None:
    """BlueStacks may be closed, or open and never used through adb since."""
    (folder / "android").unlink()

    phone.start_game()

    assert phone.is_open()
    assert phone.game_in_front()

    (folder / "connected").unlink()
    (folder / "focus").write_text(LAUNCHER)

    phone.start_game()

    assert phone.game_in_front()
    assert not (folder / "done").exists()


def test_a_game_that_runs_is_ended_before_it_starts_again(folder: Path, phone: Instance) -> None:
    """Only the game: opening BlueStacks again would take much longer."""
    phone.start_game()
    android = (folder / "android").read_text()

    phone.restart_game()

    assert phone.game_in_front()
    assert done(folder) == ["stopped jp.pokemon.pokemontcgp"]
    assert (folder / "android").read_text() == android


def test_an_android_that_does_not_answer_is_started_again(folder: Path, phone: Instance) -> None:
    """It only comes back with its whole instance."""
    phone.start_game()
    (folder / "android").unlink()

    phone.restart_game()

    assert phone.is_open()
    assert phone.game_in_front()


def test_an_android_that_is_still_starting_is_an_error(folder: Path, phone: Instance) -> None:
    """The game seems to be missing until Android has started, but it only takes a while."""
    phone.start_game()
    (folder / "booting").touch()

    with pytest.raises(PhoneError, match="still starting"):
        phone.start_game()


def test_an_android_that_takes_no_commands_is_an_error(folder: Path, phone: Instance) -> None:
    """With the debug bridge off, adb still connects, but gets no answer to anything."""
    (folder / "deaf").touch()

    with pytest.raises(PhoneError, match="still starting"):
        phone.screenshot()


def test_another_phone_at_the_old_port_is_left_alone(folder: Path, phone: Instance) -> None:
    """
    While the instance is closed, any other phone can answer there, with another account.

    BlueStacks says only a while after opening an instance where it answers now.
    """
    (folder / "android").unlink()
    (folder / "other").write_text("127.0.0.1:5595 00000000000000ff another phone")

    with pytest.raises(PhoneError, match="another phone"):
        phone.screenshot()
    with pytest.raises(PhoneError, match="not found"):
        phone.tap((450, 1251))

    phone.start_game()

    assert phone.game_in_front()
    assert not (folder / "done").exists()


def test_an_android_without_a_known_identifier_is_taken(folder: Path, phone: Instance) -> None:
    """Not every version of BlueStacks may tell it."""
    lines = (folder / "bluestacks.conf").read_text(encoding="utf-8").splitlines()
    settings = "\n".join(line for line in lines if "android_id" not in line)
    (folder / "bluestacks.conf").write_text(settings, encoding="utf-8")

    phone.start_game()

    assert phone.game_in_front()


def test_a_missing_game_is_refused(folder: Path, phone: Instance) -> None:
    """Android says nothing by the exit code, and the bot would try forever."""
    (folder / "focus").unlink()

    with pytest.raises(SetupError, match="isn't installed"):
        phone.start_game()


def test_an_instance_opens_and_closes(folder: Path, phone: Instance) -> None:
    """It is ready once its Android is, at a port that BlueStacks only tells then."""
    (folder / "android").unlink()
    assert not phone.is_open()

    phone.open()

    assert phone.is_open()

    phone.start_game()

    assert phone.game_in_front()
    assert phone.close()
    assert not phone.is_open()


def test_a_program_that_cannot_be_started_is_an_error(bluestacks: BlueStacks) -> None:
    """One the bot can recover from: an update may be replacing the program just then."""
    gone = replace(bluestacks, adb=("no-adb.exe",), player=("no-player.exe",))
    phone = gone.instance("Coleção")

    with pytest.raises(PhoneError, match=r"no-adb\.exe can't be started"):
        phone.screenshot()
    with pytest.raises(PhoneError, match=r"no-player\.exe can't be started"):
        phone.open()


def test_an_instance_that_never_gets_ready_is_an_error(
    folder: Path, bluestacks: BlueStacks
) -> None:
    """It says what was wrong in the end. BlueStacks itself may show more in a box."""
    (folder / "android").unlink()
    (folder / "mode").write_text("crashed")
    phone = replace(bluestacks, boot=2).instance("Coleção")

    with pytest.raises(PhoneError, match="unable to connect"):
        phone.open()

    assert phone.close()
