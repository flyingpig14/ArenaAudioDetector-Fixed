"""Interactive preview kept separate from the click-through result window."""
import tkinter as tk
from tkinter import ttk

from arena_audio_detector.appearance import BG, BLUE, BOLD, FONT, INK, MUTED
from arena_audio_detector.items_data import RARITIES, entry_for_sound, visible_candidates
from arena_audio_detector.overlay import draw_non_red, draw_rows, place_window
from arena_audio_detector.settings_store import MAX_SCALE, MIN_SCALE, OverlayOptions

CHECK_COLORS = dict(red="#C32D46", gold="#946009", purple="#7941C4", blue="#2457BD")


class OverlayEditor:
    def __init__(self, app):
        self.app = app
        self.win = tk.Toplevel(app.root, bg=BG)
        self.win.withdraw()
        self.win.transient(app.root)
        self.win.title(app.tr("overlay_settings"))
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", self.close)
        self.preview = tk.Toplevel(self.win, cursor="fleur", bg=app.theme["bg"])
        self.preview.withdraw()
        self.preview.overrideredirect(True)
        self.preview.attributes("-topmost", True)
        self.preview.bind("<ButtonPress-1>", self.start_drag)
        self.preview.bind("<B1-Motion>", self.drag)
        self.preview.bind("<Escape>", self.close)
        self.preview.protocol("WM_DELETE_WINDOW", self.close)
        self.handle = tk.Label(self.preview, text=app.tr("preview_move"), font=FONT,
                               fg="white", bg=BLUE, pady=5)
        self.handle.pack(fill="x")
        self.rows = tk.Frame(self.preview)
        self.rows.pack(fill="both", expand=True)
        self.offset = None
        self.colors = {}
        px = app.ui.px
        body = tk.Frame(self.win, bg=BG, padx=px(20), pady=px(18))
        body.pack(fill="both", expand=True)
        tk.Label(body, text=app.tr("quality"), font=BOLD, fg=INK, bg=BG).pack(anchor="w", pady=(0, px(6)))
        checks = tk.Frame(body, bg=BG)
        checks.pack(fill="x", pady=(0, px(8)))
        for color in RARITIES:
            var = self.colors[color] = tk.BooleanVar(self.win)
            tk.Checkbutton(checks, text=app.tr(color), variable=var, command=self.refresh,
                           font=BOLD, fg=CHECK_COLORS[color], bg=BG, activebackground=BG,
                           activeforeground=CHECK_COLORS[color], selectcolor="white",
                           highlightthickness=0, cursor="hand2").pack(side="left", expand=True, anchor="w")
        self.hint = tk.Label(body, bg=BG, font=(FONT[0], 9), justify="left", wraplength=px(375))
        self.hint.pack(anchor="w")
        size = tk.Frame(body, bg=BG)
        size.pack(fill="x", pady=(px(18), px(6)))
        tk.Label(size, text=app.tr("overlay_scale"), font=BOLD, fg=INK, bg=BG).pack(side="left")
        self.percent = tk.Label(size, font=BOLD, bg=BG, fg=BLUE)
        self.percent.pack(side="right")
        self.scale = tk.Scale(body, orient="horizontal", from_=MIN_SCALE, to=MAX_SCALE,
                              resolution=5, showvalue=False, length=px(375), sliderlength=px(20),
                              bg=BG, troughcolor="#DBE5F7", activebackground=BLUE,
                              highlightthickness=0, bd=0, command=self.refresh)
        self.scale.pack(fill="x")
        self.scale_offset = 0
        self.scale.bind("<ButtonPress-1>", self.start_scale_drag)
        self.scale.bind("<B1-Motion>", self.drag_scale)
        self.scale.bind("<ButtonRelease-1>", lambda event: "break")
        actions = tk.Frame(body, bg=BG)
        actions.pack(fill="x", pady=(px(20), 0))
        for key, command, style, side in (("reset", self.reset, "Link", "left"),
                                          ("save", self.save, "Primary", "right"),
                                          ("cancel", self.close, "Secondary", "right")):
            button = ttk.Button(actions, text=app.tr(key), command=command,
                                style=style + ".TButton", cursor="hand2")
            button.pack(side=side, padx=3)
            if key == "save":
                self.save_button = button

        self.load(app.overlay.options)
        self.win.update_idletasks()
        self.win.geometry(f"+{app.root.winfo_rootx()}+{app.root.winfo_rooty()}")
        self.win.deiconify()
        self.win.focus_set()

    def load(self, options):
        self.position = options.position
        self.scale.set(options.scale)
        for color, var in self.colors.items():
            var.set(color in options.rarities)
        self.refresh()

    def reset(self):
        self.load(OverlayOptions())

    def start_scale_drag(self, event):
        # Bypass Tk's repeating trough steps while retaining the thumb's grab offset.
        if self.scale.identify(event.x, event.y) == "slider":
            self.scale_offset = event.x - self.scale.coords()[0]
        else:
            self.scale_offset = 0
        return self.drag_scale(event)

    def drag_scale(self, event):
        value = self.scale.tk.call(self.scale, "get", event.x - self.scale_offset, event.y)
        self.scale.set(value)
        return "break"

    def selection(self):
        return tuple(color for color, var in self.colors.items() if var.get())

    def refresh(self, value=None):
        colors = self.selection()
        self.percent.configure(text=f"{self.scale.get()}%")
        self.save_button.configure(state="normal" if colors else "disabled")
        self.hint.configure(text=self.app.tr("odds_hint" if colors == ("red",) else "overlay_hint" if colors else "select_one"),
                            fg=MUTED if colors else CHECK_COLORS["red"])
        if not colors:
            self.preview.withdraw()
            return
        # Show one example per selected rarity without covering the settings window.
        examples = {}
        for key, color in visible_candidates(entry_for_sound(10), colors):
            examples.setdefault(color, key)
        if colors == ("red",):
            examples["red"] = "lens_array"
        candidates = [(examples[color], color) for color in colors]
        if self.app.overlay.result:
            candidates = visible_candidates(self.app.overlay.result, colors) or candidates
        if colors == ("red",) and self.app.overlay.result and self.app.overlay.result["kind"] == "non_red":
            width, height = draw_non_red(self.rows, self.app, self.scale.get())
        else:
            hints = (self.app.overlay.result or {}).get("slot_hints")
            width, height = draw_rows(self.rows, self.app, candidates, self.scale.get(), colors, hints)
        self.size = width, height + self.handle.winfo_reqheight()
        place_window(self.preview, self.position, *self.size)
        self.preview.deiconify()

    def start_drag(self, event):
        self.offset = event.x_root - self.preview.winfo_x(), event.y_root - self.preview.winfo_y()

    def drag(self, event):
        if self.offset is None:
            return
        pos = event.x_root - self.offset[0], event.y_root - self.offset[1]
        self.position = place_window(self.preview, pos, *self.size)

    def save(self):
        if not self.selection():
            return
        options = OverlayOptions(self.position, self.scale.get(), self.selection())
        if self.app.settings.update(overlay=options):
            self.app.overlay.options = options
            self.close()
        else:
            self.hint.configure(text=self.app.tr("save_failed"), fg=CHECK_COLORS["red"])

    def close(self, event=None):
        self.win.destroy()
        self.app.editor = None
        if self.app.overlay.result:
            self.app.overlay.redraw()
            self.app.overlay.show()
