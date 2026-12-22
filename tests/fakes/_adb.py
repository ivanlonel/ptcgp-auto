"""
Stand in for BlueStacks' adb: answers what the real one answers, from files in a folder.

- ``android``: exists while an instance's Android runs; it holds its address, its identifier, and
    something that is different each time it runs.
- ``booting``: exists until that Android has started.
- ``other``: the same as ``android``, for a phone that isn't the instance's.
- ``connected``: exists while adb thinks it is connected; it holds the Android it connected to.
- ``screen.png``: what is on the screen.
- ``focus``: what is in front; its absence means that the game isn't installed.
- ``done``: the commands that act on the phone, one per line.
"""

import sys
import time
from pathlib import Path

GAME = "jp.pokemon.pokemontcgp/com.unity3d.player.UnityPlayerActivity"
HOME = "com.bluestacks.gamecenter/com.bluestacks.gamecenter.AppCenterActivity"


def shell(folder: Path, phone: Path, command: str) -> int:
    """
    Run a command on a phone.

    :param folder: The folder with the instance's state.
    :param phone: The file of the phone.
    :param command: The command.
    :return: Its exit code.
    """
    focus = folder / "focus"
    booting = (folder / "booting").exists() and phone.name == "android"
    match command.split():
        case ["getprop", "sys.boot_completed;", "settings", "get", "secure", "android_id"]:
            print("" if booting else "1")
            print(phone.read_text().split()[1])
        case _ if phone.name == "other":
            print(f"other: {command}", file=(folder / "done").open("a"))
        case ["am", *_] if booting:
            print("Error: Activity class does not exist.", file=sys.stderr)
        case ["dumpsys", "window", "|", "grep", "mCurrentFocus"]:
            print(f"  mCurrentFocus={focus.read_text()}")
        case ["am", "start", "-n", activity]:
            print(f"Starting: Intent {{ cmp={activity} }}")
            if not focus.exists():
                print("Error type 3", file=sys.stderr)
                print(f"Error: Activity class {{{activity}}} does not exist.", file=sys.stderr)
            else:
                focus.write_text(f"Window{{429bf2f u0 {activity}}}")
        case ["am", "force-stop", package]:
            focus.write_text(f"Window{{1c2d3e4 u0 {HOME}}}")
            print(f"stopped {package}", file=(folder / "done").open("a"))
        case ["input", *rest]:
            print(*rest, file=(folder / "done").open("a"))
        case _:
            print(f"/system/bin/sh: {command}: not found", file=sys.stderr)
            return 127
    return 0


def main(folder: Path, *arguments: str) -> int:
    """
    Answer a call of adb.

    :param folder: The folder with the phone's state.
    :param arguments: What adb was called with.
    :return: The exit code.
    """
    files = [file for name in ("android", "other") if (file := folder / name).exists()]
    phones = {file.read_text().split()[0]: file for file in files}
    connected = folder / "connected"
    link = connected.read_text() if connected.exists() else " "
    linked = link.split(" ")[0]
    if (folder / "hung").exists():
        time.sleep(60)
    match arguments:
        case ["connect", address] if address == linked:
            print(f"already connected to {address}")
        case ["connect", address] if address in phones:
            connected.write_text(phones[address].read_text())
            print(f"connected to {address}")
        case ["connect", address]:
            print(f"unable to connect to {address}: cannot connect to {address}: (10061)")
        case ["disconnect", address] if address == linked:
            connected.unlink()
        case ["disconnect" | "-s", address, *_] if address != linked:
            print(f"error: device '{address}' not found", file=sys.stderr)
            return 1
        case ["-s", address, *_] if address not in phones or phones[address].read_text() != link:
            print("error: device offline", file=sys.stderr)
            return 1
        case ["-s", _, "exec-out", "screencap", "-p"]:
            sys.stdout.buffer.write((folder / "screen.png").read_bytes())
        case ["-s", address, "shell", *command]:
            return shell(folder, phones[address], " ".join(command))
        case _:
            print(f"unknown command {arguments}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), *sys.argv[2:]))
