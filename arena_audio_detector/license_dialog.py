"""Show a short notice before activating the hotkey or opening an audio device."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from arena_audio_detector import __version__
from arena_audio_detector.appearance import BG, BLUE, BORDER, FONT, INK, MUTED
from arena_audio_detector.app_paths import resource_path


class LicenseDialog:
    def __init__(self, app):
        self.app = app
        self.accepted = False
        self.first = not app.settings.get("license_agreed")
        px = app.ui.px
        self.win = tk.Toplevel(app.root, bg=BG)
        self.win.withdraw()
        self.win.title(f"{app.tr('title')}  v{__version__}")
        self.win.resizable(False, False)
        self.win.bind("<Escape>", lambda event: self.win.destroy())
        body = tk.Frame(self.win, bg=BG, padx=px(24), pady=px(20))
        body.pack(fill="both", expand=True)
        tk.Label(body, text="  " + app.tr("notice_title"), image=app.ui.icon("info", 34, BLUE),
                 compound="left", fg=INK, bg=BG, font=(FONT[0], 14, "bold")).pack(anchor="w")
        for key in ("purpose", "risk", "deletion"):
            tk.Label(body, text=app.tr(key), font=FONT, justify="left", wraplength=px(420),
                     fg=MUTED if key == "deletion" else INK,
                     bg=BG).pack(anchor="w", pady=(px(10), 0))
        if self.first:
            self.agreed = tk.BooleanVar(value=False)
            tk.Checkbutton(body, text=app.tr("license_check"), variable=self.agreed,
                           font=FONT, bg=BG, fg=INK, activebackground=BG,
                           activeforeground=BLUE, selectcolor="white", cursor="hand2",
                           highlightthickness=0, command=self._toggle).pack(anchor="w", pady=(px(14), 0))
        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", pady=px(16))
        actions = tk.Frame(body, bg=BG)
        actions.pack(fill="x")
        ttk.Button(actions, text=app.tr("terms"), command=self._terms,
                   style="Link.TButton", cursor="hand2").pack(side="left")
        self.proceed = ttk.Button(actions, text=app.tr("license_accept" if self.first else "continue"),
                                  command=self._accept, style="Primary.TButton", cursor="hand2")
        self.proceed.pack(side="right")
        ttk.Button(actions, text=app.tr("exit"), command=self.win.destroy,
                   style="Secondary.TButton", cursor="hand2").pack(side="right", padx=px(10))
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
                            font=FONT, bg=BG, fg=INK, relief="flat")
        text.pack(fill="both", expand=True)
        text.tag_configure("title", font=(FONT[0], 13, "bold"), spacing3=4)
        text.tag_configure("section", font=(*FONT, "bold"), foreground=BLUE, spacing1=6, spacing3=4)
        text.tag_configure("body", spacing2=3, spacing3=5)
        text.tag_configure("chinese", wrap="char")
        for name in ("EULA.md", "LICENSE"):
            try:
                content = Path(resource_path(name)).read_text(encoding="utf-8")
            except OSError:
                content = self.app.tr("license_missing")
            if name == "LICENSE":
                text.insert("end", "\n\n" + content)
                continue
            for line in content.splitlines():
                if not line.strip() or line == "---":
                    continue
                if line.startswith("#"):
                    tags = ("section" if line.startswith("## ") else "title",)
                else:
                    tags = ("body", "chinese") if not line.isascii() else ("body",)
                text.insert("end", line.lstrip("# ").replace("**", "") + "\n", tags)
        text.configure(state="disabled")
        dialog.bind("<Escape>", lambda event: dialog.destroy())
        dialog.grab_set()
        self.win.wait_window(dialog)
        if self.win.winfo_exists():
            self.win.grab_set()

    def _toggle(self):
        enabled = not self.first or self.agreed.get()
        self.proceed.configure(state="normal" if enabled else "disabled")

    def _accept(self):
        if self.first:
            if not self.agreed.get():
                return
            self.app.settings.update(license_agreed=True)
        self.accepted = True
        self.win.destroy()
