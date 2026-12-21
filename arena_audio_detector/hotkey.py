"""Register one editable global listening shortcut on its own Windows thread."""
import ctypes
from ctypes import wintypes
import queue
import threading
import time

RETRY_SECONDS = 2.0
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
PM_REMOVE = 1
HOT_ID = 0xB001
DEFAULT_SHORTCUT = (1, 0xC0)  # Alt and grave/tilde below Esc, without Shift.
MODIFIERS = ((2, 0x11, "Ctrl"), (1, 0x12, "Alt"), (4, 0x10, "Shift"))
KEYS = {**{n: chr(n) for n in (*range(48, 58), *range(65, 91))},
        **{111+n: f"F{n}" for n in range(1, 13)},
        **{96+n: f"Num {n}" for n in range(10)},
        0xC0: "~", 0x20: "Space", 0xBD: "-", 0xBB: "=", 0xBC: ",", 0xBE: ".",
        0x24: "Home", 0x23: "End", 0x2D: "Insert", 0x2E: "Delete"}


def valid_shortcut(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return False
    mods, key = value
    return (type(mods) is int and type(key) is int and 0 <= mods <= 7
            and key in KEYS and (mods != 0 or 112 <= key <= 123))


def format_shortcut(shortcut):
    mods, key = shortcut
    return " + ".join([name for bit, _, name in MODIFIERS if mods & bit] + [KEYS[key]])


def pressed_shortcut(key):
    mods = sum(bit for bit, vk, _ in MODIFIERS if ctypes.windll.user32.GetKeyState(vk) & 0x8000)
    return mods, key


class ListenHotkey:
    def __init__(self, events):
        self.events = events
        self.changes = queue.Queue()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self, shortcut):
        self.saved_shortcut = shortcut
        self.changes.put(shortcut)
        self.thread.start()

    def _run(self):
        user32 = ctypes.windll.user32
        active_id = None
        current = None
        retry_at = None
        message = wintypes.MSG()
        try:
            while not self.stopped.is_set():
                try:
                    shortcut = self.changes.get_nowait()
                except queue.Empty:
                    shortcut = None
                retrying = shortcut is None and retry_at is not None and time.monotonic() >= retry_at
                if retrying:
                    shortcut = self.saved_shortcut
                if shortcut is not None:
                    if shortcut != current:
                        # Claim the new key first so a conflict never drops the working key.
                        new_id = HOT_ID + 1 if active_id == HOT_ID else HOT_ID
                        mods, vk = shortcut
                        if user32.RegisterHotKey(None, new_id, mods | MOD_NOREPEAT, vk):
                            if active_id is not None:
                                user32.UnregisterHotKey(None, active_id)
                            active_id, current = new_id, shortcut
                    # Only retry the saved key while no shortcut is registered.
                    retry_at = time.monotonic() + RETRY_SECONDS if current is None else None
                    if not retrying or current is not None:
                        self.events.put(("hotkey", shortcut, current))
                if user32.PeekMessageW(ctypes.byref(message), None, WM_HOTKEY, WM_HOTKEY, PM_REMOVE):
                    if message.wParam == active_id:
                        self.events.put(("toggle",))
                self.stopped.wait(.02)
        finally:
            if active_id is not None:
                user32.UnregisterHotKey(None, active_id)

    def stop(self):
        self.stopped.set()
        self.thread.join(timeout=1)
