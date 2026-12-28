"""Display matching candidates in a passive Windows overlay for four seconds."""

import ctypes
import ctypes.wintypes as wt
import sys
import tkinter as tk

from arena_audio_detector.items_data import LUTE_RED_CHANCE, LUTE_RED_ITEMS, item_slots, visible_candidates
from arena_audio_detector.merchant_odds import HIGH_OFFERS, OFFERS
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


def offer_labels(app, key):
    slots = item_slots(key)
    if key in LUTE_RED_ITEMS:
        yield app.tr("red"), LUTE_RED_CHANCE[slots]
        return
    tiers = app.tr("tier_labels").split()
    for tier, price, chance in OFFERS[key]:
        suffix = app.tr("high_offer") if (slots, tier, price) in HIGH_OFFERS else ""
        yield tiers[tier] + suffix, chance


def draw_offers(row, app, key, bg, pad):
    panel = tk.Frame(row, bg=bg)
    for index, (label, chance) in enumerate(offer_labels(app, key)):
        tk.Label(panel, text=label, bg=bg, fg="#B2C5E2", padx=0, bd=0).grid(
            row=0, column=2*index, sticky="w", padx=(pad if index else 0, 3))
        value = "？" if chance is None else f"{chance}%"
        tk.Label(panel, text=value, bg=bg, padx=0, bd=0,
                 fg=app.theme["fg"] if chance != 0 else "#91A3BF").grid(
            row=0, column=2*index+1, sticky="e")
    return panel


def size_offers(rows, font_size):
    widths = {}
    for _, _, badge, panel, _ in rows:
        for index, label in enumerate(panel.winfo_children()):
            font = (("Microsoft YaHei UI", font_size, "bold") if index % 2 else
                    ("Microsoft YaHei UI", max(7, font_size - 2)))
            label.configure(font=font)
            key = badge.cget("text"), index
            widths[key] = max(widths.get(key, 0), label.winfo_reqwidth())
    for _, _, badge, panel, _ in rows:
        for index in range(1, len(panel.winfo_children()), 2):
            panel.columnconfigure(index, minsize=widths[badge.cget("text"), index])
    rows[0][0].update_idletasks()
    return max(panel.winfo_reqwidth() for _, _, _, panel, _ in rows)


def draw_non_red(body, app, percent):
    for widget in body.winfo_children():
        widget.destroy()
    factor = percent / 100
    body.configure(bg=app.theme["bg"], padx=round(16 * factor), pady=round(9 * factor))
    label = tk.Label(body, text=app.tr("not_red"), bg=app.theme["bg"], fg=app.theme["fg"],
                     font=("Microsoft YaHei UI", round(12 * factor), "bold"))
    label.pack(expand=True)
    body.update_idletasks()
    return max(round(130 * factor), body.winfo_reqwidth()), body.winfo_reqheight()


def draw_rows(body, app, candidates, percent, rarities, slot_hints=None):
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
    previous_slots = None
    for index, (key, color) in enumerate(candidates):
        slots = item_slots(key)
        if index and slots != previous_slots:
            tk.Frame(body, class_="SlotDivider", bg="#809BC1",
                     height=max(2, round(2 * factor))).pack(fill="x", pady=round(2 * factor))
        hint = (slot_hints or {}).get(slots) if slots != previous_slots else None
        previous_slots = slots
        size = app.tr("ov_slots_compact", sizes=str(slots) if slots is not None else "?")
        bg = t["bg"] if index % 2 == 0 else t["alternate"]
        row = tk.Frame(body, bg=bg, padx=pad//2, pady=round(4 * factor))
        row.pack(fill="x")
        badge = tk.Label(row, text=size, bg=bg, fg=t["fg"], padx=0)

        name = tk.Label(row, text=app.i18n.item(key), bg=bg, fg=t[color],
                        anchor="w", justify="left")
        row.columnconfigure(0, weight=1)
        name.grid(row=0, column=0, sticky="ew")
        badge.grid(row=0, column=2, padx=pad if detailed else 0)
        odds = draw_offers(row, app, key, bg, pad) if detailed else None
        if odds is not None:
            odds.grid(row=0, column=3, sticky="w")
        note = None
        if hint:
            note = tk.Label(row, text=app.tr(hint), bg=bg, fg=t["red"], padx=0)
            note.grid(row=0, column=1, padx=(0, 0 if detailed else pad))
        rows.append((row, name, badge, odds, note))
    # Reduce row height for long lists on short displays without dropping candidates.
    font_size = round(11 * factor)
    while True:
        for _, _, _, _, note in rows:
            if note is not None:
                note.configure(font=("Microsoft YaHei UI", font_size - 1, "bold"))
        if detailed:
            for _, name, badge, _, _ in rows:
                name.configure(font=("Microsoft YaHei UI", font_size, "bold"), wraplength=0)
                badge.configure(font=("Microsoft YaHei UI", font_size - 1, "bold"))
            column = size_offers(rows, font_size)
            if column + 5*pad + 140 > body.winfo_screenwidth() and font_size > 7:
                font_size -= 1
                continue
            name_width = max(round(130 * factor), max(
                name.winfo_reqwidth() + (note.winfo_reqwidth() if note is not None else 0)
                for _, name, _, _, note in rows))
            width = min(body.winfo_screenwidth(), column + name_width + 5*pad + 12
                        + max(badge.winfo_reqwidth() for _, _, badge, _, _ in rows))
        for row, name, badge, _, note in rows:
            badge.configure(font=("Microsoft YaHei UI", font_size - 1, "bold"))
            available = width - 3*pad - badge.winfo_reqwidth() - 12
            if note is not None:
                available -= note.winfo_reqwidth() + (0 if detailed else pad)
            if detailed:
                row.columnconfigure(3, minsize=column)
                available -= column + 2*pad
            name.configure(font=("Microsoft YaHei UI", font_size, "bold"), wraplength=max(60, available))
        body.update_idletasks()
        if body.winfo_reqheight() <= body.winfo_screenheight() - 36 or font_size <= 8:
            break
        font_size -= 1
        for row, _, _, _, _ in rows:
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
        if self.result["kind"] == "non_red" and self.options.rarities == ("red",):
            width, height = draw_non_red(self.body, self.app, self.options.scale)
        elif candidates:
            width, height = draw_rows(self.body, self.app, candidates, self.options.scale,
                                      self.options.rarities, self.result.get("slot_hints"))
        else:
            self.show_wait()
            return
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
        if entry["kind"] == "non_red" and self.options.rarities != ("red",):
            return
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
