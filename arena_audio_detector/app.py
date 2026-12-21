"""Single-window controller for real-time pickup/drop recognition."""
import json
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk

from arena_audio_detector.app_paths import resource_path
from arena_audio_detector.audio_capture import AudioCapture, list_sources
from arena_audio_detector.audio_stream import run_match_loop
from arena_audio_detector.hotkey import ListenHotkey, format_shortcut, pressed_shortcut, valid_shortcut
from arena_audio_detector.i18n import I18n
from arena_audio_detector.items_data import entry_for_sound
from arena_audio_detector.merchant_matcher import MerchantMatcher
from arena_audio_detector.overlay import OverlayWindow
from arena_audio_detector.settings_store import SettingsStore


THEME = dict(bg="#151A22", bg2="#222B37", fg="#F1F5F9", muted="#A8B5C7",
             red="#FF7979", gold="#FFCF70", purple="#C099FF", accent="#5EE0BA")


def preferred_source(sources, saved):
    if saved:
        matches = [i for i, source in enumerate(sources)
                   if source["kind"] == saved.get("kind") and source["name"] == saved.get("name")]
        if matches:
            return next((i for i in matches if sources[i]["index"] == saved.get("index")), matches[0])
    return next((i for i, source in enumerate(sources) if source.get("default")), 0)


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.settings = SettingsStore()
        self.i18n = I18n()
        self.tr = self.i18n.t
        self.theme = THEME
        self.root.title(self.tr("title"))
        self.root.configure(bg=THEME["bg"])
        from arena_audio_detector.license_dialog import LicenseDialog
        dialog = LicenseDialog(self)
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
        self.overlay = OverlayWindow(self)
        self._build_controls()
        self.refresh_sources()
        self.hotkey = ListenHotkey(self.ui_q)
        self.hotkey.start(self.shortcut_value)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.deiconify()
        self.poll()
        if "--listen" in sys.argv:
            self.start_listening()
        self.root.mainloop()

    def _build_controls(self):
        t = self.theme
        font = ("Microsoft YaHei UI", 10)
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TCombobox", padding=7, arrowsize=14, foreground=t["fg"],
                        background=t["bg2"], arrowcolor=t["muted"], bordercolor="#3B4758",
                        lightcolor=t["bg2"], darkcolor=t["bg2"])
        style.map("TCombobox", fieldbackground=[("readonly", t["bg2"])],
                  selectbackground=[("readonly", t["bg2"])],
                  selectforeground=[("readonly", t["fg"])])
        body = tk.Frame(self.root, bg=t["bg"], padx=20, pady=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        tk.Label(body, text=self.tr("source"), font=(*font, "bold"),
                 bg=t["bg"], fg=t["fg"]).grid(row=0, column=0, sticky="w")
        self.status = tk.Label(body, font=font, bg=t["bg"])
        self.status.grid(row=0, column=0, columnspan=2, sticky="e")
        self.source_combo = ttk.Combobox(body, state="readonly", font=font, width=42)
        self.source_combo.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        self.source_combo.bind("<<ComboboxSelected>>", self.on_source_selected)
        button = dict(font=font, relief="flat", bd=0, padx=16, pady=7,
                      cursor="hand2", highlightthickness=0)
        tk.Button(body, text=self.tr("refresh"), command=self.refresh_sources,
                  bg=t["bg2"], fg=t["fg"], activebackground="#334155",
                  activeforeground=t["fg"], **button).grid(row=1, column=1, sticky="ns",
                                                           padx=(10, 0), pady=(10, 0))
        self.level = tk.Canvas(body, bg="#303B4B", height=3, width=1, highlightthickness=0)
        self.level.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 16))
        self.bar = self.level.create_rectangle(0, 0, 0, 3, fill=t["accent"], outline="")
        self.shortcut = tk.Button(body, text=format_shortcut(self.shortcut_value), bg=t["bg2"],
                                  fg=t["fg"], activebackground="#334155", activeforeground=t["fg"],
                                  command=self.edit_shortcut, **button)
        self.shortcut.grid(row=3, column=0, sticky="w")
        self.shortcut.bind("<KeyPress>", self.record_shortcut)
        self.shortcut.bind("<FocusOut>", self.cancel_recording)
        self.btn_toggle = tk.Button(body, command=self.toggle_listening, activebackground="#85E7CB",
                                    activeforeground=t["bg"], **button)
        self.btn_toggle.grid(row=3, column=0, columnspan=2, sticky="e")
        self.root.update_idletasks()
        self.root.minsize(self.root.winfo_reqwidth(), self.root.winfo_reqheight())
        self.root.resizable(True, False)

    def edit_shortcut(self):
        if self.recording:
            self.cancel_recording()
            return
        self.recording = True
        self.shortcut.focus_set()
        self.shortcut.configure(text=self.tr("record"), fg=THEME["accent"])

    def cancel_recording(self, event=None):
        self.recording = False
        text = format_shortcut(self.shortcut_value)
        if not self.shortcut_active:
            text = self.tr("hk_failed")
        self.shortcut.configure(text=text, fg=THEME["fg"] if self.shortcut_active else THEME["gold"])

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
        self.cancel_recording()
        if requested != active and active:
            self.shortcut.configure(text=self.tr("conflict", shortcut=format_shortcut(active)),
                                    fg=THEME["gold"])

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
        t = self.theme
        color = t["red"] if key in ("failed", "match_error") else (
            t["accent"] if key == "listening" else t["muted"])
        self.status.configure(text="●  " + self.tr(key), fg=color)
        enabled = self.selected_source is not None
        self.btn_toggle.configure(text=self.tr("stop" if self.is_listening else "start"),
                                  state="normal" if enabled else "disabled",
                                  bg=t["accent"] if enabled else t["bg2"], fg=t["bg"],
                                  disabledforeground=t["muted"])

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
            matcher = MerchantMatcher(resource_path("merchant_templates"))
            chunk_ms = cfg["chunk_duration_ms"]
            self.capture = AudioCapture(self.selected_source, chunk_ms=chunk_ms)
            self.session = threading.Event()
            self.capture.start()
            self.worker = threading.Thread(
                target=run_match_loop, args=(self.ui_q, self.capture, matcher, self.session),
                kwargs={"window_chunks": int(cfg["buffer_seconds"] * 1000 / chunk_ms),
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
                    if entry:
                        self.overlay.show_result(entry)
                elif event[0] in ("capture_failed", "match_error"):
                    self.stop_listening("failed" if event[0] == "capture_failed" else "match_error")
        if self.capture:
            state = self.capture.state
            if state != self.state and state in ("starting", "listening", "reconnecting"):
                self._show_state(state)
        level = self.capture.last_rms if self.capture else 0
        self.level.coords(self.bar, 0, 0, int(self.level.winfo_width() * min(1, level * 10)), 3)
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
    App()
