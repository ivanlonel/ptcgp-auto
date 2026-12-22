"""Fixtures the tests share: a phone's state, and an installation of BlueStacks that uses it."""

import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from ptcgp_auto import window
from ptcgp_auto.bluestacks import BlueStacks, Instance
from tests.fakes import ADB, ANDROID, LAUNCHER, PLAYER, SETTINGS

if TYPE_CHECKING:
    from collections.abc import Iterator


# Fixtures are named apart from their functions, so tests can take them as arguments without
# shadowing a module-level name (pylint's redefined-outer-name).
@pytest.fixture(name="folder")
def folder_fixture(tmp_path: Path) -> Path:
    """
    Prepare a phone that runs, with Android's launcher in front and adb not connected yet.

    :param tmp_path: pytest's temporary folder for the test.
    :return: The folder with its state.
    """
    # Unlike any window that may be open on this computer: tests close the one with its name.
    settings = SETTINGS.replace("Coleção", f"Coleção {uuid4()}")
    (tmp_path / "bluestacks.conf").write_text(settings, encoding="utf-8")
    (tmp_path / "android").write_text(f"{ANDROID} first run")
    (tmp_path / "focus").write_text(LAUNCHER)
    return tmp_path


@pytest.fixture(name="bluestacks")
def bluestacks_fixture(folder: Path, monkeypatch: pytest.MonkeyPatch) -> BlueStacks:
    """
    Install the programs that stand in for BlueStacks' own. They close much sooner.

    :param folder: The folder with the phone's state.
    :param monkeypatch: pytest's way to replace something for a test.
    :return: The installation.
    """
    monkeypatch.setattr(window, "close", partial(window.close, pause=0.3))
    return BlueStacks(
        adb=(sys.executable, "-S", str(ADB), str(folder)),
        player=(str(Path(sys.executable).with_name("pythonw.exe")), str(PLAYER), str(folder)),
        settings=folder / "bluestacks.conf",
        boot=20,
    )


@pytest.fixture(name="phone")
def phone_fixture(bluestacks: BlueStacks) -> Iterator[Instance]:
    """
    Choose the instance whose name no window on this computer has, and close it in the end.

    :param bluestacks: The installation.
    :yield: The instance.
    """
    phone = bluestacks.instance("Coleção")
    yield phone
    phone.close()
