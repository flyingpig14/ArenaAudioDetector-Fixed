"""Show a short notice before activating the hotkey or opening an audio device."""
from pathlib import Path
import tkinter as tk
from tkinter.scrolledtext import ScrolledText

from arena_audio_detector import __version__
from arena_audio_detector.app_paths import resource_path


class LicenseDialog:
    def __init__(self, app):
        self.app = app
        self.accepted = False
        self.first = not app.settings.get("license_agreed")
        t = app.theme
        self.win = tk.Toplevel(app.root, bg=t["bg"])
        self.win.withdraw()
        self.win.title(f"{app.tr('title')}  v{__version__}")
        self.win.resizable(False, False)
        self.win.bind("<Escape>", lambda event: self.win.destroy())
        font = ("Microsoft YaHei UI", 10)
        body = tk.Frame(self.win, bg=t["bg"], padx=24, pady=20)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=app.tr("notice_title"), fg=t["fg"], bg=t["bg"],
                 font=("Microsoft YaHei UI", 14, "bold")).pack(anchor="w")
        for key in ("purpose", "risk", "deletion"):
            tk.Label(body, text=app.tr(key), font=font, justify="left", wraplength=420,
                     fg=t["muted"] if key == "deletion" else t["fg"],
                     bg=t["bg"]).pack(anchor="w", pady=(10, 0))
        if self.first:
            self.agreed = tk.BooleanVar(value=False)
            tk.Checkbutton(body, text=app.tr("license_check"), variable=self.agreed,
                           font=font, bg=t["bg"], fg=t["fg"], activebackground=t["bg"],
                           activeforeground=t["fg"], selectcolor=t["bg2"],
                           command=self._toggle).pack(anchor="w", pady=(14, 0))
        actions = tk.Frame(body, bg=t["bg"])
        actions.pack(fill="x", pady=(18, 0))
        style = dict(font=font, padx=12, pady=6, relief="flat", bd=0,
                     highlightthickness=0, cursor="hand2")
        tk.Button(actions, text=app.tr("terms"), command=self._terms,
                  bg=t["bg"], fg=t["muted"], **style).pack(side="left")
        self.proceed = tk.Button(actions, text=app.tr("license_accept" if self.first else "continue"),
                                 command=self._accept, fg=t["bg"], **style)
        self.proceed.pack(side="right")
        tk.Button(actions, text=app.tr("exit"), command=self.win.destroy, bg=t["bg2"],
                  fg=t["fg"], **style).pack(side="right", padx=10)
        self._toggle()
        self.win.update_idletasks()
        x = max(0, (self.win.winfo_screenwidth() - self.win.winfo_reqwidth()) // 2)
        y = max(0, (self.win.winfo_screenheight() - self.win.winfo_reqheight()) // 2)
        self.win.geometry(f"+{x}+{y}")
        self.win.deiconify()
        self.win.grab_set()

    def _terms(self):
        dialog = tk.Toplevel(self.win)
        dialog.transient(self.win)
        dialog.title(self.app.tr("license_title"))
        text = ScrolledText(dialog, wrap="word", width=78, height=26, padx=16, pady=12,
                            bg=self.app.theme["bg"], fg=self.app.theme["fg"])
        text.pack(fill="both", expand=True)
        text.insert("end", self.app.tr("edition_notice"))
        for name in ("EULA.md", "LICENSE"):
            try:
                content = Path(resource_path(name)).read_text(encoding="utf-8")
            except OSError:
                content = self.app.tr("license_missing")
            text.insert("end", "\n\n" + content)
        text.configure(state="disabled")
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.grab_set()
        self.win.wait_window(dialog)
        self.win.grab_set()

    def _toggle(self):
        enabled = not self.first or self.agreed.get()
        self.proceed.configure(state="normal" if enabled else "disabled",
                               bg=self.app.theme["accent" if enabled else "bg2"],
                               disabledforeground=self.app.theme["muted"])

    def _accept(self):
        if self.first:
            if not self.agreed.get():
                return
            self.app.settings.update(license_agreed=True)
        self.accepted = True
        self.win.destroy()
