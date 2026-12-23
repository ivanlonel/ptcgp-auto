"""Close BlueStacks' window like a person would, so that it saves its settings and starts again."""

import ctypes
from ctypes import wintypes
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from collections.abc import Callable

__all__ = ["close", "is_open"]

GW_ENABLEDPOPUP: Final = 6
PER_MONITOR_AWARE: Final = -3
PROCESS_QUERY_LIMITED_INFORMATION: Final = 0x1000
SYNCHRONIZE: Final = 0x0010_0000
WM_CLOSE: Final = 0x0010
CLICK: Final = ((0x0200, 0), (0x0201, 1), (0x0202, 0))
"""WM_MOUSEMOVE, WM_LBUTTONDOWN with MK_LBUTTON, and WM_LBUTTONUP."""
ADVERT: Final = "BlueStacks Exit Window"
"""The title of the question whether to close, when it advertises games, in Portuguese as well."""


def is_open(title: str, program: str) -> bool:
    """
    Tell whether a window is open, even a minimised one.

    :param title: Its title.
    :param program: The file name of the program it belongs to.
    :return: Whether it is.
    """
    return _find(title, program) is not None


def close(title: str, program: str, tries: int = 12, pause: float = 5) -> bool:
    """
    Close one of BlueStacks' windows, and wait for its program to end.

    BlueStacks has no command for it. Shutting Android down instead makes it report a crash.

    :param title: The window's title: the instance's name.
    :param program: The file name of the program it belongs to.
    :param tries: How many times to ask.
    :param pause: How long to wait after each, in seconds.
    :return: Whether the program ended.
    """
    if (window := _find(title, program)) is None:
        return True
    process = _open_process(window)
    wait = _function("kernel32", "WaitForSingleObject", wintypes.DWORD)
    try:
        for _ in range(tries):
            if window := _find(title, program):
                _ask_to_close(window, title)
            if wait(process, wintypes.DWORD(int(pause * 1000))) == 0:
                return True
        return False
    finally:
        _function("kernel32", "CloseHandle", wintypes.BOOL)(process)


def _function(library: str, name: str, result: type) -> Callable[..., Any]:
    """
    Look up one of Windows' functions.

    :param library: The library it is in.
    :param name: Its name.
    :param result: The type of what it returns.
    :return: The function. Its arguments must be of ctypes' types.
    """
    function = getattr(ctypes.WinDLL(library), name)
    function.restype = result
    return function  # type: ignore[no-any-return]  # ctypes types no function it looks up


def _find(title: str, program: str) -> wintypes.HWND | None:
    """
    Find a window of a program. Another program's can have the same title.

    :param title: Its title.
    :param program: The file name of the program.
    :return: The window, if there is one.
    """
    following = _function("user32", "FindWindowExW", wintypes.HWND)
    window = None
    while window := following(None, wintypes.HWND(window), None, wintypes.LPCWSTR(title)):
        if _program(wintypes.HWND(window)) == program.casefold():
            return wintypes.HWND(window)
    return None


def _program(window: wintypes.HWND) -> str:
    """
    Tell which program a window belongs to.

    :param window: The window.
    :return: The program's file name, in lower case.
    """
    process = _open_process(window)
    path = ctypes.create_unicode_buffer(1024)
    size = ctypes.byref(wintypes.DWORD(len(path)))
    name = _function("kernel32", "QueryFullProcessImageNameW", wintypes.BOOL)
    name(process, wintypes.DWORD(0), path, size)
    _function("kernel32", "CloseHandle", wintypes.BOOL)(process)
    return Path(path.value).name.casefold()


def _open_process(window: wintypes.HWND) -> wintypes.HANDLE:
    """
    Get hold of the program behind a window, to ask for its name or wait for its end.

    :param window: The window.
    :return: The program's handle, to be closed after use.
    """
    process = wintypes.DWORD()
    _function("user32", "GetWindowThreadProcessId", wintypes.DWORD)(window, ctypes.byref(process))
    opened = _function("kernel32", "OpenProcess", wintypes.HANDLE)
    access = wintypes.DWORD(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION)
    return wintypes.HANDLE(opened(access, wintypes.BOOL(0), process))


def _ask_to_close(window: wintypes.HWND, title: str) -> None:
    """
    Do the next thing a person would to close a window.

    :param window: The window.
    :param title: Its title.
    """
    box = _function("user32", "GetWindow", wintypes.HWND)(window, wintypes.UINT(GW_ENABLEDPOPUP))
    if box in {None, window.value}:
        _post(window, WM_CLOSE)
        return
    text = ctypes.create_unicode_buffer(512)
    _function("user32", "GetWindowTextW", ctypes.c_int)(wintypes.HWND(box), text, 512)
    if text.value == ADVERT:
        _click(wintypes.HWND(box), 69, 88)
    elif title in text.value:
        _click(wintypes.HWND(box), 82, 75)
    else:
        _post(wintypes.HWND(box), WM_CLOSE)


def _click(box: wintypes.HWND, across: int, down: int) -> None:
    """
    Click a place in BlueStacks' question whether to close: the right one of its two buttons.

    :param box: The question's window. It takes no key, only the mouse.
    :param across: How far from the left the place is, in percent of the width.
    :param down: How far from the top, in percent of the height.
    """
    # Otherwise Windows tells a scaled-down size when the screen's scale isn't 100%.
    _function("user32", "SetThreadDpiAwarenessContext", wintypes.HANDLE)(
        wintypes.HANDLE(PER_MONITOR_AWARE)
    )
    area = wintypes.RECT()
    _function("user32", "GetClientRect", wintypes.BOOL)(box, ctypes.byref(area))
    x, y = area.right * across // 100, area.bottom * down // 100
    for message, button in CLICK:
        _post(box, message, button, y << 16 | x)


def _post(window: wintypes.HWND, message: int, extra: int = 0, where: int = 0) -> None:
    """
    Leave a message to a window, without waiting for it.

    :param window: The window.
    :param message: The message.
    :param extra: Its first argument.
    :param where: Its second argument: for the mouse, the place in the window.
    """
    _function("user32", "PostMessageW", wintypes.BOOL)(
        window, wintypes.UINT(message), wintypes.WPARAM(extra), wintypes.LPARAM(where)
    )
