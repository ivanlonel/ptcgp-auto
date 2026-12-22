"""Programs that stand in for BlueStacks' own in the tests, and what they are told."""

from pathlib import Path
from typing import Final

__all__ = ["PLAYER"]

PLAYER: Final = Path(__file__).with_name("_player.py")
"""An instance."""
