"""
Stand in for BlueStacks' player: a window that opens, asks before it closes, and can fail.

Run as ``_player.py FOLDER --instance ID``. The folder's ``bluestacks.conf`` names the instance,
and its file ``mode`` says what goes wrong:

- ``crashed``: Android never starts, and an error box disables the window.
- ``deaf``: the window never closes.
- ``slow``: the program ends a while after its window has closed.
- ``advert``: before it closes, it asks whether to try other games, in a box without its name.

Like the real one, it says only a while after it was opened, in ``bluestacks.conf``, which port adb
has to use, and its Android answers adb a little before it has started. While it asks whether to
close, its window answers nothing.
"""

import ctypes
import os
import re
import sys
import threading
import time
import uuid
from ctypes import wintypes
from pathlib import Path
from typing import Final

GWLP_WNDPROC: Final = -4
WM_CLOSE: Final = 0x0010
WM_LBUTTONDOWN: Final = 0x0201
WM_LBUTTONUP: Final = 0x0202
OFF_SCREEN: Final = -20000
VISIBLE: Final = 0x90000000
"""WS_POPUP | WS_VISIBLE"""
UNOBTRUSIVE: Final = 0x08000080
"""WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW"""
ARGUMENTS: Final = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
CLOSING: Final = {"", "slow", "advert"}
"""The modes in which the window can be closed."""
Procedure: Final = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, *ARGUMENTS)


class Player:
    """The window of an instance, and the box it shows over it."""

    def __init__(self, title: str, mode: str) -> None:
        """
        Open the window.

        :param title: Its title: the instance's name.
        :param mode: What goes wrong.
        """
        self.title, self.mode, self.box, self.pressed = title, mode, 0, False
        self.user32 = ctypes.WinDLL("user32")
        self.user32.CreateWindowExW.restype = wintypes.HWND
        self.user32.DefWindowProcW.argtypes = ARGUMENTS
        self.user32.DefWindowProcW.restype = ctypes.c_ssize_t
        self.user32.SetWindowLongPtrW.argtypes = (wintypes.HWND, ctypes.c_int, Procedure)
        self.procedure = Procedure(self.answer)
        self.window = self.create(title, None)
        if mode == "crashed":
            self.ask("Error")

    def create(self, title: str, owner: int | None) -> int:
        """
        Create a window, out of sight.

        :param title: Its title.
        :param owner: The window it stays over.
        :return: The window.
        """
        size = (390, 379) if self.mode == "advert" else (350, 187)
        window: int = self.user32.CreateWindowExW(
            UNOBTRUSIVE, "Static", title, VISIBLE, OFF_SCREEN, 0, *size, owner, 0, 0, 0
        )
        self.user32.SetWindowLongPtrW(window, GWLP_WNDPROC, self.procedure)
        return window

    def ask(self, title: str) -> None:
        """
        Show a box over the window, which stops answering.

        :param title: The box's title.
        """
        if not self.box:
            self.box = self.create(title, self.window)
            self.user32.EnableWindow(self.window, 0)

    def answer(self, window: int, message: int, extra: int, where: int) -> int:
        """
        React to a message as BlueStacks does.

        :param window: The window that got it.
        :param message: The message.
        :param extra: Its first argument.
        :param where: Its second argument: for the mouse, the place in the window.
        :return: What the system expects.
        """
        x, y = where & 0xFFFF, where >> 16 & 0xFFFF
        advert = self.mode == "advert"
        across, down = (
            (range(203, 340), range(316, 349)) if advert else (range(230, 331), range(120, 161))
        )
        on_button = window == self.box and x in across and y in down
        if message == WM_CLOSE:
            if self.mode == "crashed" and window == self.box:
                self.user32.PostQuitMessage(0)
            elif advert and window == self.box:
                self.user32.DestroyWindow(self.box)
                self.box = 0
                self.user32.EnableWindow(self.window, 1)
            elif self.mode in CLOSING and window == self.window and not self.box:
                self.ask("BlueStacks Exit Window" if advert else f"Fechar {self.title}")
                self.run()
                self.user32.PostQuitMessage(0)
            return 0
        if message == WM_LBUTTONDOWN:
            self.pressed = on_button
        if message == WM_LBUTTONUP and self.pressed and on_button and self.mode in CLOSING:
            self.user32.PostQuitMessage(0)
        result: int = self.user32.DefWindowProcW(window, message, extra, where)
        return result

    def run(self) -> None:
        """Answer messages until the question, or the whole program, is done with."""
        message = wintypes.MSG()
        while self.user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            self.user32.DispatchMessageW(ctypes.byref(message))


def main(folder: Path, instance: str) -> None:
    """
    Run an instance until its window closes, for a minute at most.

    :param folder: The folder with its state.
    :param instance: Its identifier.
    """
    limit = threading.Timer(60, os._exit, (1,))
    limit.daemon = True
    limit.start()
    settings, android = folder / "bluestacks.conf", folder / "android"
    text = settings.read_text(encoding="utf-8")
    own = dict(re.findall(rf'^bst\.instance\.{instance}\.(\w+)="(.*)"$', text, re.MULTILINE))
    mode = folder / "mode"
    problem = mode.read_text() if mode.exists() else ""
    player = Player(own["display_name"], problem)
    if problem != "crashed":
        booting = folder / "booting"
        booting.touch()
        android.write_text(f"127.0.0.1:5565 {own.get('android_id')} {uuid.uuid4()}")

        def finish() -> None:
            status = rf"^(bst\.instance\.{instance}\.status\.adb_port)=.*$"
            told = re.sub(status, r'\1="5565"', text, flags=re.MULTILINE)
            settings.write_text(told, encoding="utf-8")
            booting.unlink()

        threading.Timer(1.5, finish).start()
    player.run()
    android.unlink(missing_ok=True)
    player.user32.DestroyWindow(player.window)
    if problem == "slow":
        time.sleep(1.5)


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[3])
