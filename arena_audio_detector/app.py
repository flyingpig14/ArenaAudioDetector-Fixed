"""Single-window controller for real-time pickup/drop recognition."""
import json
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk

from arena_audio_detector import __version__
from arena_audio_detector.appearance import Appearance, BG, BLUE, FONT, INK, MUTED, OVERLAY
from arena_audio_detector.app_paths import resource_path
from arena_audio_detector.audio_capture import AudioCapture, list_sources
from arena_audio_detector.audio_stream import run_match_loop
from arena_audio_detector.hotkey import ListenHotkey, format_shortcut, pressed_shortcut, valid_shortcut
from arena_audio_detector.i18n import I18n
from arena_audio_detector.items_data import entry_for_sound
from arena_audio_detector.merchant_matcher import MerchantMatcher
from arena_audio_detector.overlay import OverlayWindow
from arena_audio_detector.overlay_editor import OverlayEditor
from arena_audio_detector.settings_store import SettingsStore
from arena_audio_detector.single_instance import InstanceError, mark_main_window, replace_previous


def preferred_source(sources, saved):
    if saved:
        matches = [i for i, source in enumerate(sources)
                   if source["kind"] == saved.get("kind") and source["name"] == saved.get("name")]
        if matches:
            return next((i for i in matches if sources[i]["index"] == saved.get("index")), matches[0])
    return next((i for i, source in enumerate(sources) if source.get("default")), 0)


class App:
    def __init__(self):
        with replace_previous():
            self.root = tk.Tk()
            self.root.withdraw()
            self.settings = SettingsStore()
            self.i18n = I18n()
            self.tr = self.i18n.t
            self.ui = Appearance(self.root)
            self.theme = OVERLAY
            self.root.title(f"{self.tr('title')}  v{__version__}")
            from arena_audio_detector.license_dialog import LicenseDialog
            dialog = LicenseDialog(self)
            self.root.protocol("WM_DELETE_WINDOW", dialog.win.destroy)
            mark_main_window(self.root)
        self.root.wait_window(dialog.win)
        if not dialog.accepted:
            self.root.destroy()
            return

        self.recording = False
        self.shortcut_value = self.settings.get("shortcut")
        self.shortcut_active = False
        self.ui_q = queue.Queue()
        self.capture = self.worker = self.session = None
        self.selected_source = None
        self.is_listening = False
        self.overlay = OverlayWindow(self, self.settings.get("overlay"))
        self.editor = None
        self._build_controls()
        self.refresh_sources()
        self.hotkey = ListenHotkey(self.ui_q)
        self.hotkey.start(self.shortcut_value)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.deiconify()
        # The main controls are a normal desktop window, not the result overlay.
        # Apply after mapping so the native window exists and can leave the topmost band.
        self.root.update_idletasks()
        self.root.attributes("-topmost", False)
        self.poll()
        if "--listen" in sys.argv:
            self.start_listening()
        self.root.mainloop()

    def _build_controls(self):
        ui = self.ui
        px = ui.px
        body = tk.Frame(self.root, bg=BG, padx=px(22), pady=px(18))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)

        header = tk.Frame(body, bg=BG)
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(header, image=ui.icon("wave", 32), bg=BG).pack(side="left")
        tk.Label(header, text=self.tr("source"), font=(FONT[0], 13, "bold"),
                 bg=BG, fg=INK).pack(side="left", padx=px(9))
        self.status = ttk.Label(header, style="Idle.TLabel", compound="left")
        self.status.pack(side="right")
        self.dots = {state: ui.icon("dot", 11, color) for state, color in
                     (("Live", "#07A574"), ("Idle", "#8292AC"), ("Error", "#CE405A"))}

        self.source_combo = ttk.Combobox(body, state="readonly", style="Source.TCombobox",
                                         font=FONT, width=40, cursor="hand2")
        self.source_combo.grid(row=1, column=0, sticky="nsew", pady=(px(17), 0))
        self.source_combo.bind("<<ComboboxSelected>>", self.on_source_selected)
        ttk.Button(body, text="  " + self.tr("refresh"), command=self.refresh_sources,
                   image=ui.icon("refresh", 17, MUTED), compound="left", cursor="hand2",
                   style="Secondary.TButton").grid(row=1, column=1, sticky="ns",
                                                  padx=(px(10), 0), pady=(px(17), 0))
        self.level = tk.Canvas(body, bg=BG, height=px(8), width=1, highlightthickness=0)
        self.level.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(px(13), px(19)))
        self.segments = []
        self.level.bind("<Configure>", self._layout_meter)

        actions = tk.Frame(body, bg=BG)
        actions.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.icons = {name: ui.icon(name, 17) for name in ("play", "stop")}
        self.btn_toggle = ttk.Button(actions, command=self.toggle_listening, compound="left",
                                     cursor="hand2", style="Primary.TButton", width=13)
        self.btn_toggle.pack(side="right")
        self.shortcut = ttk.Button(actions, text=format_shortcut(self.shortcut_value),
                                   image=ui.icon("keyboard", 20, MUTED), compound="left",
                                   command=self.edit_shortcut, style="Secondary.TButton",
                                   cursor="hand2")
        self.shortcut.pack(side="left", padx=(0, px(10)))
        ttk.Button(actions, text=self.tr("overlay_settings"), style="Secondary.TButton",
                   command=self.edit_overlay, cursor="hand2").pack(side="left")
        self.shortcut.bind("<KeyPress>", self.record_shortcut)
        self.shortcut.bind("<FocusOut>", self.cancel_recording)
        self.root.update_idletasks()
        self.root.minsize(self.root.winfo_reqwidth(), self.root.winfo_reqheight())
        self.root.resizable(True, False)

    def _layout_meter(self, event):
        self.level.delete("all")
        count = max(1, event.width // self.ui.px(8))
        step = event.width / count
        self.segments = [self.level.create_rectangle(
            round(i*step), 0, round((i+1)*step)-2, event.height,
            fill="#DCE4F1", outline="") for i in range(count)]
        self.lit = 0

    def _draw_level(self, level):
        if not self.segments:
            return
        count = round(len(self.segments) * min(1, level * 10))
        for i in range(min(count, self.lit), max(count, self.lit)):
            self.level.itemconfigure(self.segments[i], fill=BLUE if i < count else "#DCE4F1")
        self.lit = count

    def edit_overlay(self):
        if self.editor is None:
            self.overlay.hide()
            self.editor = OverlayEditor(self)
        else:
            self.editor.win.lift()
            self.editor.win.focus_set()

    def edit_shortcut(self):
        if self.recording:
            self.cancel_recording()
            return
        self.recording = True
        self.shortcut.focus_set()
        self.shortcut.configure(text=self.tr("record"), style="Recording.Secondary.TButton")

    def cancel_recording(self, event=None):
        self.recording = False
        text = format_shortcut(self.shortcut_value)
        if not self.shortcut_active:
            text = self.tr("hk_failed", shortcut=text)
        self.shortcut.configure(text=text, style="Secondary.TButton" if self.shortcut_active else "Warning.Secondary.TButton")

    def record_shortcut(self, event):
        if not self.recording:
            return
        if event.keysym == "Escape":
            self.cancel_recording()
        elif event.keycode not in (0x10, 0x11, 0x12):
            shortcut = pressed_shortcut(event.keycode)
            if valid_shortcut(shortcut):
                self.recording = False
                self.hotkey.changes.put(shortcut)
            else:
                self.shortcut.configure(text=self.tr("invalid_key"))
        return "break"

    def shortcut_result(self, requested, active):
        self.shortcut_active = active is not None
        if active and active != self.shortcut_value:
            self.shortcut_value = active
            self.settings.update(shortcut=active)
        if self.recording:
            return
        self.cancel_recording()
        if requested != active and active:
            self.shortcut.configure(text=self.tr("conflict", shortcut=format_shortcut(active)),
                                    style="Warning.Secondary.TButton")

    def refresh_sources(self):
        restart = self.is_listening
        if restart:
            self.stop_listening()
        self.sources = list_sources()
        self.source_combo.configure(values=[
            f'{self.tr(s["kind"])}  ·  {s["name"]}' for s in self.sources])
        if self.sources:
            index = preferred_source(self.sources, self.settings.get("selected_source"))
            self.source_combo.current(index)
            self.selected_source = self.sources[index]
            self._show_state("idle")
            if restart:
                self.start_listening()
        else:
            self.selected_source = None
            self.source_combo.set(self.tr("no_device"))
            self._show_state("idle")

    def on_source_selected(self, event=None):
        index = self.source_combo.current()
        if index < 0:
            return
        restart = self.is_listening
        if restart:
            self.stop_listening()
        self.selected_source = self.sources[index]
        self.settings.update(selected_source={key: self.selected_source[key]
                                              for key in ("kind", "name", "index")})
        if restart:
            self.start_listening()
        else:
            self._show_state("idle")

    def _show_state(self, key):
        self.state = key
        state = "Error" if key in ("failed", "match_error") else (
            "Live" if key == "listening" else "Idle")
        self.status.configure(text=" " + self.tr(key), style=state + ".TLabel", image=self.dots[state])
        self.btn_toggle.configure(text="  " + self.tr("stop" if self.is_listening else "start"),
                                  image=self.icons["stop" if self.is_listening else "play"],
                                  state="normal" if self.selected_source else "disabled")

    def toggle_listening(self):
        if self.is_listening:
            self.stop_listening()
        else:
            self.start_listening()

    def start_listening(self):
        if self.is_listening or self.selected_source is None:
            return
        try:
            with open(resource_path("config.json"), encoding="utf-8") as f:
                cfg = json.load(f)
            bank = resource_path("merchant_templates")
            matcher = MerchantMatcher(bank)
            non_red_matcher = MerchantMatcher(bank, non_red=True)
            chunk_ms = cfg["chunk_duration_ms"]
            self.capture = AudioCapture(self.selected_source, chunk_ms=chunk_ms)
            self.session = threading.Event()
            self.capture.start()
            self.worker = threading.Thread(
                target=run_match_loop, args=(self.ui_q, self.capture, matcher, self.session),
                kwargs={"non_red_matcher": non_red_matcher,
                        "red_only": lambda: self.overlay.options.rarities == ("red",),
                        "window_chunks": int(cfg["buffer_seconds"] * 1000 / chunk_ms),
                        "cooldown": cfg["cooldown_ms"] / 1000}, daemon=True)
            self.worker.start()
            self.is_listening = True
            self._show_state("starting")
        except Exception as error:
            print(error, file=sys.stderr)
            self.stop_listening("failed" if self.capture else "match_error")

    def stop_listening(self, state="idle"):
        if self.session:
            self.session.set()
        if self.capture:
            self.capture.stop()
        if self.worker and self.worker.is_alive():
            self.worker.join(timeout=2)
        self.capture = self.worker = self.session = None
        self.is_listening = False
        self.overlay.show_wait()
        self._show_state(state)

    def poll(self):
        while True:
            try:
                event = self.ui_q.get_nowait()
            except queue.Empty:
                break
            if event[0] == "toggle":
                if self.recording:
                    self.cancel_recording()
                else:
                    self.toggle_listening()
            elif event[0] == "hotkey":
                self.shortcut_result(event[1], event[2])
            elif event[1] is self.session:
                # A device change invalidates all queued events from the old session.
                if event[0] == "result":
                    entry = entry_for_sound(event[2]["sound_id"])
                    if entry and self.editor is None:
                        self.overlay.show_result(entry)
                elif event[0] in ("capture_failed", "match_error"):
                    self.stop_listening("failed" if event[0] == "capture_failed" else "match_error")
        if self.capture:
            state = self.capture.state
            if state != self.state and state in ("starting", "listening", "reconnecting"):
                self._show_state(state)
        level = self.capture.last_rms if self.capture else 0
        self._draw_level(level)
        self.root.after(60, self.poll)

    def on_close(self):
        self.hotkey.stop()
        self.stop_listening()
        self.root.destroy()


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if "--selftest" in sys.argv:
        from arena_audio_detector.app_paths import user_data_dir
        from arena_audio_detector.selftest import run
        return 0 if run(os.path.join(user_data_dir(), "selftest_report.txt")) else 1
    try:
        App()
    except InstanceError as error:
        import ctypes
        lang = I18n()
        ctypes.windll.user32.MessageBoxW(None, f"{lang.t('startup_failed')}\n{error}", lang.t("title"), 16)
        return 1
