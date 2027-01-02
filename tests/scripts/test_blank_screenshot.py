"""Tests for blanking a screenshot before it is committed."""

import runpy
from pathlib import Path
from typing import TYPE_CHECKING, Final

import numpy as np
import pytest
from numpy.testing import assert_array_equal

from ptcgp_auto.screen import decode, encode

if TYPE_CHECKING:
    from collections.abc import Sequence

ROOT: Final = Path(__file__).parents[2]
SCREENS: Final = ROOT / "tests" / "ptcgp_auto" / "screens" / "pt-BR"
EVENT: Final = [
    np.s_[1216:1286, 360:540],  # Batalhar!
    np.s_[1504:1582, 578:652],  # the open battle tab
]
BATTLE: Final = [
    np.s_[685:745, 644:856],  # Encerrar turno
    np.s_[1285:1367, 30:114],  # the ☰
    np.s_[1544:1600, 48:104],  # the clock
    np.s_[182:189, 306:355],  # the opponent's bench
    np.s_[182:189, 485:534],
    np.s_[182:189, 664:713],
]


def blank(monkeypatch: pytest.MonkeyPatch, *arguments: Path | str) -> None:
    """
    Run the script.

    :param arguments: The screenshot, where to write what is left of it, and the language.
    """
    script = str(ROOT / "scripts" / "blank_screenshot.py")
    monkeypatch.setattr("sys.argv", [script, *map(str, arguments)])
    runpy.run_path(script, run_name="__main__")


@pytest.mark.parametrize(("name", "areas"), [("event", EVENT), ("opponent_benched", BATTLE)])
def test_only_what_the_bot_reads_is_left(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    name: str,
    areas: Sequence[tuple[slice, slice]],
) -> None:
    """Whatever is elsewhere on a screenshot, such as a name, never reaches the repository."""
    blanked = decode((SCREENS / f"{name}.png").read_bytes())
    whole = np.random.default_rng(0).integers(1, 256, blanked.shape, np.uint8)
    for area in areas:
        whole[area] = blanked[area]
    (tmp_path / "whole.png").write_bytes(encode(whole))

    blank(monkeypatch, tmp_path / "whole.png", tmp_path / "João" / "blanked.png")

    assert_array_equal(decode((tmp_path / "João" / "blanked.png").read_bytes()), blanked)


def test_of_a_list_only_the_signs_are_left(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The decks' names are the player's own, and beside the signs that scroll."""
    whole = decode((SCREENS / "decks_chosen.png").read_bytes())
    whole[1190:1210, 60:380] = 200
    (tmp_path / "whole.png").write_bytes(encode(whole))

    blank(monkeypatch, tmp_path / "whole.png", tmp_path / "blanked.png")

    assert not decode((tmp_path / "blanked.png").read_bytes())[1190:1210].any()


@pytest.mark.parametrize("name", ["steps_won", "randoms_event_end"])
def test_a_list_keeps_its_counters(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    """The bot compares their numbers, and without them every battle would look finished."""
    blank(monkeypatch, SCREENS / f"{name}.png", tmp_path / "blanked.png")

    assert_array_equal(
        decode((tmp_path / "blanked.png").read_bytes()),
        decode((SCREENS / f"{name}.png").read_bytes()),
    )


def test_a_language_reads_its_own_signs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Otherwise a screenshot in another language would lose what makes it a test screen."""
    with pytest.raises(FileNotFoundError, match="tlh"):
        blank(monkeypatch, SCREENS / "event.png", tmp_path / "event.png", "tlh")


def test_a_screenshot_without_signs_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Nothing would be left of it: its signs have to be cut out first."""
    (tmp_path / "whole.png").write_bytes(encode(np.zeros((1600, 900, 3), np.uint8)))

    with pytest.raises(SystemExit, match="no sign"):
        blank(monkeypatch, tmp_path / "whole.png", tmp_path / "blanked.png")

    assert not (tmp_path / "blanked.png").exists()
