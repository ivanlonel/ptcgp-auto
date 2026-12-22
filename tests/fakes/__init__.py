"""Programs that stand in for BlueStacks' own in the tests, and what they are told."""

from pathlib import Path
from typing import Final

__all__ = ["ADB", "ANDROID", "GAME", "LAUNCHER", "PLAYER", "SETTINGS"]

ADB: Final = Path(__file__).with_name("_adb.py")
"""The debug bridge."""
PLAYER: Final = Path(__file__).with_name("_player.py")
"""An instance."""
ANDROID: Final = "127.0.0.1:5595 00000000000000c4"
"""Where the instance called *Coleção* answered adb last, and its Android's identifier."""
GAME: Final = "Window{429bf2f u0 jp.pokemon.pokemontcgp/com.unity3d.player.UnityPlayerActivity}"
"""How Android names the game in front."""
LAUNCHER: Final = "Window{1c2d3e4 u0 com.bluestacks.gamecenter/.AppCenterActivity}"
"""How Android names what it shows once it has started."""
SETTINGS: Final = """\
bst.enable_adb_access="1"
bst.feature.rooting="0"
bst.instance.Pie64.adb_port="5555"
bst.instance.Pie64.android_id="00000000000000c1"
bst.instance.Pie64.display_name="BlueStacks App Player"
bst.instance.Pie64.fb_height="1600"
bst.instance.Pie64.fb_width="900"
bst.instance.Pie64.status.adb_port="5555"
bst.instance.Pie64_1.adb_port="5565"
bst.instance.Pie64_1.android_id="00000000000000c2"
bst.instance.Pie64_1.display_name="BlueStacks App Player 1"
bst.instance.Pie64_1.fb_height="1600"
bst.instance.Pie64_1.fb_width="900"
bst.instance.Pie64_1.status.adb_port=""
bst.instance.Pie64_2.adb_port="5575"
bst.instance.Pie64_2.android_id="00000000000000c3"
bst.instance.Pie64_2.display_name="BlueStacks App Player 11"
bst.instance.Pie64_2.fb_height="1920"
bst.instance.Pie64_2.fb_width="1080"
bst.instance.Pie64_2.status.adb_port="5575"
bst.instance.Tiramisu64.adb_port="5585"
bst.instance.Tiramisu64.android_id="00000000000000c4"
bst.instance.Tiramisu64.display_name="Coleção"
bst.instance.Tiramisu64.fb_height="1600"
bst.instance.Tiramisu64.fb_width="900"
bst.instance.Tiramisu64.status.adb_port="5595"
"""
"""The lines of a real ``bluestacks.conf`` that matter, with the names BlueStacks gives."""
