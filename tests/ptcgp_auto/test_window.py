"""Tests for closing a window, on real windows that behave as BlueStacks' do."""

import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final
from uuid import uuid4

import pytest

from ptcgp_auto import window
from tests.fakes import PLAYER

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

type Opener = Callable[[str], tuple[str, subprocess.Popen[bytes]]]

PROGRAM: Final = Path(sys.executable).name
"""The program the windows belong to."""


@pytest.fixture(name="opened")
def opened_fixture(tmp_path: Path) -> Iterator[Opener]:
    """
    Open windows that ask before they close.

    :yield: Opens one that has the given problem, and tells its title and its process.
    """
    processes = []

    def start(mode: str) -> tuple[str, subprocess.Popen[bytes]]:
        title = f"Player {uuid4()}"
        settings = f'bst.instance.A.display_name="{title}"\nbst.instance.A.status.adb_port="1"\n'
        (tmp_path / "bluestacks.conf").write_text(settings, encoding="utf-8")
        (tmp_path / "mode").write_text(mode)
        # pylint: disable-next=consider-using-with  # it is ended below
        process = subprocess.Popen(  # noqa: S603  # this interpreter, on a script written here
            [sys.executable, PLAYER, tmp_path, "--instance", "A"]
        )
        processes.append(process)
        for _ in range(100):
            if window.is_open(title, PROGRAM):
                break
            time.sleep(0.1)
        return title, process

    yield start
    for process in processes:
        process.kill()
        process.wait()


def test_a_window_nobody_opened_is_not_open() -> None:
    """So the bot knows that BlueStacks has to be started."""
    assert not window.is_open(f"Player {uuid4()}", PROGRAM)


def test_a_closed_window_needs_no_closing() -> None:
    """It is what was wanted."""
    assert window.close(f"Player {uuid4()}", PROGRAM)


@pytest.mark.parametrize("mode", ["", "crashed", "slow", "advert"])
def test_a_window_is_closed_like_a_person_would(opened: Opener, mode: str) -> None:
    """
    The question whether to close is confirmed, and an error box is closed itself.

    That question may come in another box, with advertisements.

    It is only closed once its program has ended: before that, it can't be opened again.
    """
    title, process = opened(mode)

    assert window.close(title, PROGRAM, pause=0.5)
    assert process.wait(timeout=0.5) == 0


def test_a_window_that_does_not_close_is_told(opened: Opener) -> None:
    """The bot says so, instead of waiting forever or killing BlueStacks."""
    title, process = opened("deaf")

    assert not window.close(title, PROGRAM, tries=2, pause=0.2)
    assert process.poll() is None


def test_another_programs_window_is_left_alone(opened: Opener) -> None:
    """An instance can be called like anything, such as a folder that is open in the Explorer."""
    title, process = opened("")

    assert window.is_open(title, PROGRAM.upper())
    assert not window.is_open(title, "HD-Player.exe")
    assert window.close(title, "HD-Player.exe")
    assert process.poll() is None


def test_a_window_is_found_behind_another_with_its_title(opened: Opener, tmp_path: Path) -> None:
    """Whichever of them was used last."""
    title, process = opened("")
    # pylint: disable-next=consider-using-with  # it is ended below
    other = subprocess.Popen(  # noqa: S603  # this interpreter, on a script written here
        [Path(sys.executable).with_name("pythonw.exe"), PLAYER, tmp_path, "--instance", "A"]
    )
    while not window.is_open(title, "pythonw.exe"):
        time.sleep(0.1)

    assert window.close(title, PROGRAM, pause=0.5)
    assert process.wait(timeout=0.5) == 0
    assert window.close(title, "pythonw.exe", pause=0.5)
    assert other.wait(timeout=0.5) == 0
