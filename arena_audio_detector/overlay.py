"""Display matching candidates in a passive Windows overlay for four seconds."""

import ctypes
import ctypes.wintypes as wt
import sys
import tkinter as tk

from arena_audio_detector.items_data import item_slots, visible_candidates
from arena_audio_detector.merchant_odds import OFFERS
from arena_audio_detector.settings_store import OverlayOptions

WIDTH = 360

# A layered window with WS_EX_TRANSPARENT passes mouse input to windows below
# it, including windows belonging to another process. HTTRANSPARENT alone is
# insufficient here: its documented forwarding behavior is limited to the
# same thread. NOACTIVATE separately prevents the overlay from taking focus.
_GWL_EXSTYLE = -20
_GA_ROOT = 2
_WS_EX_LAYERED = 0x00080000
_WS_EX_TRANSPARENT = 0x00000020
_WS_EX_NOACTIVATE = 0x08000000
_WS_EX_TOOLWINDOW = 0x00000080
_PASSIVE_STYLES = (_WS_EX_LAYERED | _WS_EX_TRANSPARENT
                   | _WS_EX_NOACTIVATE | _WS_EX_TOOLWINDOW)
_LWA_ALPHA = 0x00000002
_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_NOACTIVATE = 0x0010
_SWP_FRAMECHANGED = 0x0020
_SWP_NOOWNERZORDER = 0x0200

_user32 = None
if sys.platform == "win32":
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _get_style = getattr(_user32, "GetWindowLongPtrW", _user32.GetWindowLongW)
    _set_style = getattr(_user32, "SetWindowLongPtrW", _user32.SetWindowLongW)
    _get_style.argtypes = [wt.HWND, ctypes.c_int]
    _get_style.restype = ctypes.c_ssize_t
    _set_style.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _set_style.restype = ctypes.c_ssize_t
    _user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
    _user32.GetAncestor.restype = wt.HWND
    _user32.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD,
                                                  wt.BYTE, wt.DWORD]
    _user32.SetLayeredWindowAttributes.restype = wt.BOOL
    _user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, wt.UINT]
    _user32.SetWindowPos.restype = wt.BOOL


def place_window(win, position, width, height):
    screen_width, screen_height = win.winfo_screenwidth(), win.winfo_screenheight()
    x, y = position if position is not None else (screen_width - width - 32, 60)
    x = max(0, min(x, screen_width - width))
    y = max(0, min(y, screen_height - height))
    win.geometry(f"{width}x{height}+{x}+{y}")
    return x, y


def offer_text(app, key):
    tiers = app.tr("tier_labels").split()
    return "  ".join(f"{tiers[tier]}{price}/{chance}%"
                     for tier, price, chance in OFFERS[key])


def draw_rows(body, app, candidates, percent, rarities):
    """Use identical row layout for the editor and the passive in-game window."""
    t = app.theme
    for widget in body.winfo_children():
        widget.destroy()
    factor = percent / 100
    width = min(round(WIDTH * factor), body.winfo_screenwidth())
    pad = round(12 * factor)
    body.configure(bg=t["bg"], padx=pad, pady=round(9 * factor))
    detailed = rarities == ("red",)
    rows = []
    for index, (key, color) in enumerate(candidates):
        slots = item_slots(key)
        size = app.tr("ov_slots_compact", sizes=str(slots) if slots is not None else "?")
        bg = t["bg"] if index % 2 == 0 else t["alternate"]
        row = tk.Frame(body, bg=bg, padx=pad//2, pady=round(4 * factor))
        row.pack(fill="x")
        badge = tk.Label(row, text=size, bg=bg, fg=t["fg"], padx=0)

        name = tk.Label(row, text=app.i18n.item(key), bg=bg, fg=t[color],
                        anchor="w", justify="left")
        odds = None
        if detailed:
            odds = tk.Label(row, text=offer_text(app, key), bg=bg, fg=t["fg"],
                            anchor="w", justify="left", padx=0)
            row.columnconfigure(0, weight=1)
            name.grid(row=0, column=0, sticky="ew")
            badge.grid(row=0, column=1, padx=pad)
            odds.grid(row=0, column=2, sticky="w")
        else:
            badge.pack(side="right")
            name.pack(side="left", fill="x", expand=True)
        rows.append((row, name, badge, odds))
    # Reduce row height for long lists on short displays without dropping candidates.
    font_size = round(11 * factor)
    while True:
        if detailed:
            for _, name, badge, odds in rows:
                odds.configure(font=("Microsoft YaHei UI", font_size - 1), wraplength=0)
                name.configure(font=("Microsoft YaHei UI", font_size, "bold"), wraplength=0)
                badge.configure(font=("Microsoft YaHei UI", font_size - 1, "bold"))
            column = min(max(odds.winfo_reqwidth() + 8 for _, _, _, odds in rows),
                         int(body.winfo_screenwidth() * 0.65))
            name_width = max(round(130 * factor), max(name.winfo_reqwidth() for _, name, _, _ in rows))
            width = min(body.winfo_screenwidth(), column + name_width + 5*pad + 12
                        + max(badge.winfo_reqwidth() for _, _, badge, _ in rows))
        for row, name, badge, odds in rows:
            badge.configure(font=("Microsoft YaHei UI", font_size - 1, "bold"))
            available = width - 3*pad - badge.winfo_reqwidth() - 12
            if detailed:
                row.columnconfigure(2, minsize=column)
                if odds.winfo_reqwidth() > column:
                    odds.configure(wraplength=column - 4)
                available -= column + 2*pad
            name.configure(font=("Microsoft YaHei UI", font_size, "bold"), wraplength=max(60, available))
        body.update_idletasks()
        if body.winfo_reqheight() <= body.winfo_screenheight() - 36 or font_size <= 8:
            break
        font_size -= 1
        for row, _, _, _ in rows:
            row.configure(pady=1)
    return width, max(round(52*factor), body.winfo_reqheight())


class OverlayWindow:
    def __init__(self, app, options: OverlayOptions):
        self.options = options
        self.app = app
        self._reset_job = None
        self.state = "wait"
        self.result = None
        self.win = tk.Toplevel(app.root, takefocus=False)
        self.win.withdraw()
        self.win.overrideredirect(True)
        if _user32 is not None:
            self.win.attributes("-toolwindow", True)
        self.win.attributes("-topmost", True)
        self.win.bind("<Map>", self._on_map, add="+")
        self.win.protocol("WM_DELETE_WINDOW", self.hide)
        self.win.configure(bg=app.theme["bg"])
        self.body = tk.Frame(self.win)
        self.body.pack(fill="both", expand=True)

    def redraw(self):
        if self.result is None:
            return
        candidates = visible_candidates(self.result, self.options.rarities)
        if not candidates:
            self.show_wait()
            return
        width, height = draw_rows(self.body, self.app, candidates, self.options.scale, self.options.rarities)
        place_window(self.win, self.options.position, width, height)
        self._apply_input_passthrough()

    def show_wait(self):
        if self._reset_job:
            try:
                self.win.after_cancel(self._reset_job)
            except tk.TclError:
                pass
            self._reset_job = None
        self.state = "wait"
        self.result = None
        self.hide()

    def show_result(self, entry):
        if self._reset_job:
            self.win.after_cancel(self._reset_job)
        self.state = "result"
        self.result = entry
        self.redraw()
        if not self.result:
            return
        self.show()
        self._reset_job = self.win.after(4000, self.show_wait)

    def show(self):
        if self.state == "wait":
            self.hide()
            return
        self.win.update_idletasks()
        self._apply_input_passthrough()
        # Tk state(normal) does not explicitly activate as deiconify does.
        self.win.state("normal")
        self.win.update_idletasks()
        self._apply_input_passthrough()

    def hide(self):
        self.win.withdraw()

    # ---------------- Windows 被动浮窗 ----------------
    def _on_map(self, event):
        # Tk may recreate its native wrapper when window attributes change.
        # Reacquire the wrapper instead of keeping a stale HWND.
        if event.widget is self.win:
            self._apply_input_passthrough()

    def _apply_input_passthrough(self):
        if _user32 is None:
            return
        try:
            client = self.win.winfo_id()
            hwnd = _user32.GetAncestor(wt.HWND(client), _GA_ROOT)
            if not hwnd:
                raise ctypes.WinError(ctypes.get_last_error())
            ctypes.set_last_error(0)
            style = _get_style(hwnd, _GWL_EXSTYLE)
            if not style and ctypes.get_last_error():
                raise ctypes.WinError(ctypes.get_last_error())
            if style & _PASSIVE_STYLES != _PASSIVE_STYLES:
                ctypes.set_last_error(0)
                previous = _set_style(hwnd, _GWL_EXSTYLE,
                                      style | _PASSIVE_STYLES)
                if not previous and ctypes.get_last_error():
                    raise ctypes.WinError(ctypes.get_last_error())
            # Make the layered window fully opaque. This is input transparency,
            # not visual transparency and does not alter capture protection.
            if not _user32.SetLayeredWindowAttributes(hwnd, 0, 255, _LWA_ALPHA):
                raise ctypes.WinError(ctypes.get_last_error())
            if not _user32.SetWindowPos(
                    hwnd, wt.HWND(-1), 0, 0, 0, 0,
                    _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOACTIVATE
                    | _SWP_FRAMECHANGED | _SWP_NOOWNERZORDER):
                raise ctypes.WinError(ctypes.get_last_error())
        except OSError:
            # A failed passive-mode setup must not leave an interactive window
            # on top of a game. The caller's existing exception logger reports it.
            self.win.withdraw()
            raise
