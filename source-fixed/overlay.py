# -*- coding: utf-8 -*-
"""
overlay.py —— 置顶识别浮窗
================================================================
开始监听后在屏幕右上角显示：
  - 空闲时隐藏；识别后逐项显示全部候选物品及各自占格。
  - 4 秒后自动隐藏；鼠标穿透、不激活；不显示诊断信息。
随主题/语言即时刷新；可被安全模块
设置为防屏幕捕获，并在受保护进程运行时自动隐藏。
"""

import ctypes
import ctypes.wintypes as wt
import sys
import tkinter as tk

from items_data import item_slots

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


class OverlayWindow:
    def __init__(self, app):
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
        self.x = self.win.winfo_screenwidth() - WIDTH - 32
        self.y = 60
        self.win.geometry("%dx72+%d+%d" % (WIDTH, self.x, self.y))
        self.win.protocol("WM_DELETE_WINDOW", self.hide)
        self.body = tk.Frame(self.win, padx=12, pady=8)
        self.body.pack(fill="both", expand=True)
        self.redraw()

    def redraw(self):
        t = self.app.theme
        self.win.configure(bg=t["bg"])
        self.body.configure(bg=t["bg"])
        for widget in self.body.winfo_children():
            widget.destroy()
        if self.result:
            candidates = ([(self.result["item"], self.result.get("color", "red"))]
                          if self.result["kind"] == "single"
                          else self.result["items"])
            # Every sound-sharing candidate keeps its own name, rarity and size.
            # Unknown dimensions never remove a candidate or imply a known size.
            for key, color in candidates:
                slots = item_slots(key)
                size = self.app.tr("ov_slots_compact",
                                   sizes=str(slots) if slots is not None else "?")
                text = "%s · %s" % (self.app.i18n.item(key), size)
                tk.Label(self.body, text=text, bg=t["bg"],
                         fg=t.get(color, t["fg"]),
                         font=("Segoe UI", 12), anchor="w", justify="left",
                         wraplength=WIDTH - 24).pack(fill="x", pady=1)
        self.win.update_idletasks()
        height = max(52, self.body.winfo_reqheight())
        self.win.geometry("%dx%d+%d+%d" % (WIDTH, height, self.x, self.y))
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
