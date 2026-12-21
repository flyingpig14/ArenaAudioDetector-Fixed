"""Serialize Windows GUI launches and replace the previous detector on this desktop."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes as wt
import os
from pathlib import Path
import re
import sys

from arena_audio_detector.app_paths import APP_NAME, is_frozen
from arena_audio_detector.i18n import STR

STARTUP_MUTEX = rf"Local\{APP_NAME}.startup"
WINDOW_MARKER = f"{APP_NAME}.main.0a062d2b"
CLOSE_TIMEOUT_MS = 6000
WM_CLOSE = 0x0010
WAIT_TIMEOUT = 258
WAIT_ABANDONED = 128
SYNCHRONIZE = 0x100000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_TERMINATE = 1


class InstanceError(RuntimeError):
    pass


def _api(dll, name, result, *args):
    func = getattr(dll, name)
    func.argtypes = args
    func.restype = result
    return func


if sys.platform == "win32":
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    user = ctypes.WinDLL("user32", use_last_error=True)
    create_mutex = _api(kernel, "CreateMutexW", wt.HANDLE, wt.LPVOID, wt.BOOL, wt.LPCWSTR)
    release_mutex = _api(kernel, "ReleaseMutex", wt.BOOL, wt.HANDLE)
    close = _api(kernel, "CloseHandle", wt.BOOL, wt.HANDLE)
    wait = _api(kernel, "WaitForSingleObject", wt.DWORD, wt.HANDLE, wt.DWORD)
    open_process = _api(kernel, "OpenProcess", wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
    query_path = _api(kernel, "QueryFullProcessImageNameW", wt.BOOL, wt.HANDLE,
                      wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD))
    terminate = _api(kernel, "TerminateProcess", wt.BOOL, wt.HANDLE, wt.UINT)
    find_window = _api(user, "FindWindowExW", wt.HWND, wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR)
    get_title = _api(user, "GetWindowTextW", ctypes.c_int, wt.HWND, wt.LPWSTR, ctypes.c_int)
    window_pid = _api(user, "GetWindowThreadProcessId", wt.DWORD, wt.HWND, ctypes.POINTER(wt.DWORD))
    visible = _api(user, "IsWindowVisible", wt.BOOL, wt.HWND)
    get_marker = _api(user, "GetPropW", wt.HANDLE, wt.HWND, wt.LPCWSTR)
    set_marker = _api(user, "SetPropW", wt.BOOL, wt.HWND, wt.LPCWSTR, wt.HANDLE)
    ancestor = _api(user, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
    post = _api(user, "PostMessageW", wt.BOOL, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


def _previous_install(path, marked):
    if not is_frozen():
        return marked and path in (Path(sys.executable), Path(sys._base_executable))
    if marked and re.fullmatch(r"ArenaAudioDetector_v\d+\.\d+\.\d+_windows_x64\.exe", path.name, re.I):
        return True
    if path == Path(sys.executable):
        return True
    base = Path(os.environ["LOCALAPPDATA"]) / "Programs" / APP_NAME
    return (path.parent.parent == base and path.name.lower() == "arenaaudiodetector.exe"
            and bool(re.fullmatch(r"ui_preview_\d{8}_\d{6}", path.parent.name)))


def _windows():
    titles = "|".join(re.escape(lang["title"]) for lang in STR.values())
    previous_title = re.compile(rf"(?:{titles})(?:  v\d+\.\d+\.\d+)?")
    title = ctypes.create_unicode_buffer(256)
    pid = wt.DWORD()
    windows = {}
    hwnd = None
    while hwnd := find_window(None, hwnd, "TkTopLevel", None):
        if not window_pid(hwnd, ctypes.byref(pid)) or pid.value == os.getpid():
            continue
        marked = bool(get_marker(hwnd, WINDOW_MARKER))
        if not marked:
            if not is_frozen() or not visible(hwnd):
                continue
            get_title(hwnd, title, len(title))
            if not previous_title.fullmatch(title.value):
                continue
        if marked or pid.value not in windows:
            windows[pid.value] = hwnd, marked
    return windows


def _replace(pid, hwnd, marked):
    # Hold the same process handle across the wait, including the timeout path.
    process = open_process(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_TERMINATE,
                           False, pid)
    if not process:
        if ctypes.get_last_error() == 87:  # Already exited.
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        path = ctypes.create_unicode_buffer(32768)
        size = wt.DWORD(len(path))
        if not query_path(process, 0, path, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not _previous_install(Path(path.value), marked):
            return
        owner = wt.DWORD()
        if not window_pid(hwnd, ctypes.byref(owner)) or owner.value != pid:
            return
        if not post(hwnd, WM_CLOSE, 0, 0):
            raise ctypes.WinError(ctypes.get_last_error())
        status = wait(process, CLOSE_TIMEOUT_MS)
        if status == WAIT_TIMEOUT:
            if not terminate(process, 1) and wait(process, 0) != 0:
                raise ctypes.WinError(ctypes.get_last_error())
            status = wait(process, 2000)
        if status != 0:
            raise OSError("Previous detector did not exit")
    finally:
        close(process)


@contextmanager
def replace_previous():
    if sys.platform != "win32":
        yield
        return
    mutex = create_mutex(None, False, STARTUP_MUTEX)
    if not mutex:
        raise InstanceError(ctypes.WinError(ctypes.get_last_error()))
    try:
        if wait(mutex, 30000) not in (0, WAIT_ABANDONED):
            raise InstanceError("Detector startup busy")
        try:
            try:
                for pid, (hwnd, marked) in _windows().items():
                    _replace(pid, hwnd, marked)
            except OSError as error:
                raise InstanceError(error) from error
            yield
        finally:
            release_mutex(mutex)
    finally:
        close(mutex)


def mark_main_window(root):
    if sys.platform == "win32":
        root.update_idletasks()
        hwnd = ancestor(root.winfo_id(), 2)
        if not hwnd or not set_marker(hwnd, WINDOW_MARKER, 1):
            raise InstanceError(ctypes.WinError(ctypes.get_last_error()))
