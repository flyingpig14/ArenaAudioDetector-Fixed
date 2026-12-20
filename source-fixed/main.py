# -*- coding: utf-8 -*-
"""
main.py —— ArenaAudioDetector（暗区大金音效识别）BETA 主程序
================================================================
新版特性：
  · WASAPI 环回采集（默认，直接抓播放设备系统声，彻底解决抓不到游戏声）；
  · 侧边栏布局：主页（老界面 + 大金清单表格）/ 设置 / 关于；
  · 多语言 中/英/日/俄（跟随系统，失败默认英文，可手动切换）；
  · 浅色/深色主题（按系统时间自动切换，可手动覆盖）；
  · 可配置全局开始/停止快捷键（默认 Ctrl+Alt+S）；
  · 隐私安全：窗口防屏幕捕获 + 受保护进程联动（默认含暗区突围：无限）；
  · 抗环境音能力准备（默认关闭）。
"""

import os
import sys
import json
import time
import queue
import threading
import traceback
from collections import deque
from datetime import datetime

import numpy as np
import tkinter as tk
from tkinter import ttk

from app_paths import resource_dir, resource_path
from settings_store import SettingsStore
from i18n import I18n, detect_system_language, LANGS
from theme import Theme
from audio_capture import list_sources
from matcher import AudioMatcher
from audio_guard import AudioGuard
from hotkey import (GlobalHotkey, MOD_CONTROL, MOD_ALT, MOD_SHIFT,
                    key_to_vk, format_hotkey)
from security import SecurityManager
from overlay import OverlayWindow
from items_data import entry_for_wav

from page_home import build_home
from page_settings import build_settings
from page_about import build_about


# 无控制台打包时 stdout 可能为 None
class _Null:
    def write(self, s):
        pass

    def flush(self):
        pass


if sys.stdout is None:
    sys.stdout = _Null()
if sys.stderr is None:
    sys.stderr = _Null()

# Console diagnostics must not interrupt audio capture on a GBK Windows locale.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def now_str():
    return datetime.now().strftime("%H:%M:%S")


class App:
    def __init__(self):
        # ---------- 设置 / 语言 / 主题 ----------
        self.settings = SettingsStore()
        self.detected_lang = detect_system_language()
        self._refresh_locale()
        self.theme = Theme.from_settings(self.settings.all())

        # ---------- 运行状态 ----------
        self.is_listening = False
        self.paused = False
        self.capture = None
        self.matcher = None
        self.guard = None
        self.match_thread = None
        self._listen_stop = None
        self._analysis_key = None
        self._diagnostic_written_at = 0.0
        self._recent_events = deque(maxlen=20)
        self.overlay = None
        self.buffer = deque(maxlen=8)
        self.trigger_level = 0.011
        self._last_level = 0.0
        self.last_trigger = 0.0
        self.sources = []
        self.selected_source = None
        self.current_page = "home"

        # ---------- 主窗口 ----------
        self.root = tk.Tk()
        self.root.title("ArenaAudioDetector · 红色音效")
        self.root.geometry("780x700")
        self.root.minsize(700, 620)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # ---------- tk 变量 ----------
        self.source_var = tk.StringVar()
        self.sensitivity_var = tk.IntVar(
            value=int(self.settings.get("sensitivity", 80)))
        self.sens_detail_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self.analysis_var = tk.StringVar(value=self.tr("analysis_idle"))

        self._texts = []
        self._canvases = []
        self.ui_q = queue.Queue()

        # ---------- 安全 / 快捷键 ----------
        self.security = SecurityManager()
        self.security.register_window(self.root)
        self.global_hotkey = GlobalHotkey(
            on_trigger=lambda: self.ui_q.put(("toggle",)),
            on_status=self._on_hotkey_status)
        self.guard_hotkey = GlobalHotkey(
            on_trigger=lambda: self.ui_q.put(("toggle_guard",)),
            on_status=self._on_guard_hotkey_status,
            hot_id=0xB002)

        # ---------- 异常钩子 ----------
        sys.excepthook = self._sys_hook
        threading.excepthook = lambda a: self._log(
            "后台线程异常:\n" + "".join(traceback.format_exception(
                a.exc_type, a.exc_value, a.exc_traceback)), "err")
        self.root.report_callback_exception = self._tk_hook

        # ---------- 构建 ----------
        self.configure_styles()
        self._build_shell()

        # 首次启动：必须同意用户协议；拒绝则退出程序
        if not self.settings.get("license_agreed", False):
            from license_dialog import LicenseDialog
            self.root.withdraw()
            dlg = LicenseDialog(self)
            self.root.wait_window(dlg.win)
            if not dlg.accepted:
                self.root.destroy()
                return
            self.root.deiconify()

        self.show_page("home")
        self.refresh_sources()
        self.on_sensitivity_change()
        self._start_services()

        self.poll()

    # ================================================================
    # 语言 / 主题 / 样式
    # ================================================================
    def _refresh_locale(self):
        lang = self.settings.get("language", "auto")
        code = self.detected_lang if lang == "auto" else lang
        self.i18n = I18n(code)

    def tr(self, key, **kw):
        return self.i18n.t(key, **kw)

    def configure_styles(self):
        t = self.theme
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure(".", background=t["bg"], foreground=t["fg"],
                     bordercolor=t["border"])
        st.configure("TFrame", background=t["bg"])
        st.configure("TLabel", background=t["bg"], foreground=t["fg"])
        st.configure("TLabelframe", background=t["bg"],
                     bordercolor=t["border"])
        st.configure("TLabelframe.Label", background=t["bg"],
                     foreground=t["gold"])
        st.configure("TButton", background=t["bg3"], foreground=t["fg"],
                     bordercolor=t["border"], focusthickness=0, padding=6)
        st.map("TButton", background=[("active", t["bg_hover"])])
        st.configure("Accent.TButton", background=t["accent"],
                     foreground=t["accent_fg"], padding=8,
                     font=("Segoe UI", 11, "bold"))
        st.map("Accent.TButton",
               background=[("active", t["accent_hover"])])
        st.configure("TCombobox", fieldbackground=t["bg2"],
                     background=t["bg3"], foreground=t["fg"],
                     arrowcolor=t["fg_dim"], bordercolor=t["border"],
                     lightcolor=t["border"], darkcolor=t["border"])
        st.map("TCombobox",
               fieldbackground=[("readonly", t["bg2"])],
               foreground=[("readonly", t["fg"])])
        st.configure("TEntry", fieldbackground=t["bg2"],
                     foreground=t["fg"], bordercolor=t["border"],
                     insertcolor=t["fg"])
        st.configure("TNotebook", background=t["bg"],
                     bordercolor=t["border"])
        st.configure("TNotebook.Tab", background=t["bg3"],
                     foreground=t["fg_dim"], padding=[14, 6])
        st.map("TNotebook.Tab",
               background=[("selected", t["bg2"])],
               foreground=[("selected", t["fg"])])
        st.configure("Treeview", background=t["canvas_bg"],
                     fieldbackground=t["canvas_bg"], foreground=t["fg"],
                     bordercolor=t["border"])
        st.configure("Treeview.Heading", background=t["bg3"],
                     foreground=t["fg"], bordercolor=t["border"])
        st.map("Treeview.Heading",
               background=[("active", t["bg_hover"])])
        st.configure("TCheckbutton", background=t["bg"],
                     foreground=t["fg"])
        st.map("TCheckbutton", background=[("active", t["bg"])])
        st.configure("TRadiobutton", background=t["bg"],
                     foreground=t["fg"])
        st.map("TRadiobutton", background=[("active", t["bg"])])
        st.configure("Horizontal.TScale", background=t["bg"],
                     troughcolor=t["bg2"])
        st.configure("TScrollbar", background=t["bg3"],
                     troughcolor=t["bg"], arrowcolor=t["fg_dim"],
                     bordercolor=t["border"])
        st.configure("Sidebar.TButton", background=t["bg_sidebar"],
                     foreground=t["fg_dim"], bordercolor=t["bg_sidebar"],
                     font=("Segoe UI", 11), padding=10)
        st.map("Sidebar.TButton",
               background=[("active", t["bg_hover"])],
               foreground=[("active", t["fg"])])
        st.configure("SidebarActive.TButton",
                     background=t["nav_active"], foreground=t["fg"],
                     font=("Segoe UI", 11, "bold"), padding=10)

    # ---------------- 外壳（侧边栏 + 内容） ----------------
    def _build_shell(self):
        t = self.theme
        self.sidebar = tk.Frame(self.root, bg=t["bg_sidebar"], width=160)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.content = ttk.Frame(self.root, padding=10)
        self.content.pack(side="left", fill="both", expand=True)

        self.nav_buttons = {}
        for name, key in (("home", "nav_home"),
                          ("settings", "nav_settings"),
                          ("about", "nav_about")):
            b = tk.Button(self.sidebar, text=self.tr(key),
                          relief="flat", bd=0, anchor="w",
                          cursor="hand2",
                          command=lambda n=name: self.show_page(n))
            b.pack(fill="x", padx=8, pady=4)
            self.nav_buttons[name] = b

        tk.Label(self.sidebar, text="v1.0 · red sounds", bg=t["bg_sidebar"],
                 fg=t["gold"], font=("Segoe UI", 9)).pack(
                    side="bottom", pady=12)

        self.pages = {}
        for name, fn in (("home", build_home),
                         ("settings", build_settings),
                         ("about", build_about)):
            frame = ttk.Frame(self.content)
            self.pages[name] = frame
            fn(self, frame)

    def show_page(self, name):
        self.current_page = name
        t = self.theme
        for n, b in self.nav_buttons.items():
            if n == name:
                b.configure(bg=t["nav_active"], fg=t["fg"],
                            font=("Segoe UI", 11, "bold"))
            else:
                b.configure(bg=t["bg_sidebar"], fg=t["fg_dim"],
                            font=("Segoe UI", 11))
        for n, f in self.pages.items():
            f.pack_forget()
        self.pages[name].pack(fill="both", expand=True)

    def rebuild(self):
        self._refresh_locale()
        self.theme = Theme.from_settings(self.settings.all())
        for w in list(self.sidebar.winfo_children()):
            w.destroy()
        for w in list(self.content.winfo_children()):
            w.destroy()
        self._texts, self._canvases = [], []
        self.configure_styles()
        self.sidebar.configure(bg=self.theme["bg_sidebar"])
        self.nav_buttons = {}
        for name, key in (("home", "nav_home"),
                          ("settings", "nav_settings"),
                          ("about", "nav_about")):
            b = tk.Button(self.sidebar, text=self.tr(key),
                          relief="flat", bd=0, anchor="w",
                          cursor="hand2",
                          command=lambda n=name: self.show_page(n))
            b.pack(fill="x", padx=8, pady=4)
            self.nav_buttons[name] = b
        tk.Label(self.sidebar, text="v1.0 · red sounds",
                 bg=self.theme["bg_sidebar"], fg=self.theme["gold"],
                 font=("Segoe UI", 9)).pack(side="bottom", pady=12)

        self.pages = {}
        for name, fn in (("home", build_home),
                         ("settings", build_settings),
                         ("about", build_about)):
            frame = ttk.Frame(self.content)
            self.pages[name] = frame
            fn(self, frame)
        self.show_page(self.current_page)
        if self.overlay:
            self.overlay.redraw()
        self._apply_window_protection()

    # ---------------- 文本/画布登记（创建即上色） ----------------
    def register_text(self, w):
        w.configure(bg=self.theme["canvas_bg"], fg=self.theme["fg"],
                    insertbackground=self.theme["fg"])
        self._texts.append(w)

    def register_canvas(self, w):
        w.configure(bg=self.theme["canvas_bg"],
                    highlightbackground=self.theme["border"])
        self._canvases.append(w)

    # ================================================================
    # 音频源
    # ================================================================
    def refresh_sources(self):
        try:
            self.sources = list_sources()
        except Exception as e:
            self.sources = []
            self._log("枚举音频源失败: %s" % e, "err")

        labels = []
        for s in self.sources:
            icon = "🔊" if s["kind"] == "loopback" else "🎤"
            star = " ★" if s.get("default") else ""
            labels.append("%s %s%s" % (icon, s["name"], star))
        if hasattr(self, "source_combo"):
            self.source_combo.configure(values=labels)

        # Prefer the saved stable device name; legacy settings fall back to index.
        # A device index can change after a headset is reconnected.
        chosen = -1
        saved = self.settings.get("selected_source")
        if saved:
            for i, s in enumerate(self.sources):
                same_device = (s["name"] == saved["name"] if saved.get("name")
                               else s["index"] == saved.get("index"))
                if s["kind"] == saved.get("kind") and same_device:
                    chosen = i
                    break
        if chosen < 0:
            chosen = next((i for i, s in enumerate(self.sources)
                           if s.get("default")), 0 if self.sources else -1)
        if chosen >= 0:
            self.selected_source = self.sources[chosen]
            if hasattr(self, "source_combo"):
                self.source_combo.current(chosen)
        else:
            self.selected_source = None
            self.source_var.set(self.tr("log_no_device"))
        self._log(self.tr("log_devices_found", n=len(self.sources)), "info")

    def on_source_selected(self, event=None):
        i = self.source_combo.current()
        if 0 <= i < len(self.sources):
            restart = self.is_listening
            if restart:
                self.stop_listening()
            self.selected_source = self.sources[i]
            self.settings.update(selected_source={
                "kind": self.selected_source["kind"],
                "index": self.selected_source["index"],
                "name": self.selected_source["name"]})
            if restart:
                self.start_listening()

    # ---------------- 灵敏度 ----------------
    def on_sensitivity_change(self, event=None):
        s = int(self.sensitivity_var.get())
        self.trigger_level = 0.05 - 0.049 * s / 100.0
        self.sens_detail_var.set(
            self.tr("home_sens_value", v=s,
                    r="%.3f" % self.trigger_level))
        self.settings.update(sensitivity=s)

    # ================================================================
    # 设置变更
    # ================================================================
    def set_setting(self, key, value, rebuild=False, hotkey=False,
                    security=False):
        self.settings.update(**{key: value})
        if hotkey:
            self._reload_hotkey()
        if security:
            self._apply_window_protection()
        if rebuild:
            self.rebuild()

    def reset_settings(self):
        self.settings.reset()
        self.sensitivity_var.set(int(self.settings.get("sensitivity", 80)))
        self._reload_hotkey()
        self._reload_process_monitor()
        self.rebuild()

    def add_protected_process(self, name):
        n = name.strip().lower()
        if not n.endswith(".exe"):
            n += ".exe"
        lst = self.settings.get("protected_processes", [])
        if n not in lst:
            lst = lst + [n]
            self.settings.update(protected_processes=lst)
            if hasattr(self, "_proc_list"):
                self._proc_list.insert("end", n)
            self._reload_process_monitor()

    def remove_protected_process(self, selection):
        if not selection:
            return
        idx = selection[0]
        lst = list(self.settings.get("protected_processes", []))
        if 0 <= idx < len(lst):
            lst.pop(idx)
            self.settings.update(protected_processes=lst)
            self._proc_list.delete(idx)
            self._reload_process_monitor()

    # ================================================================
    # 全局快捷键
    # ================================================================
    def _start_services(self):
        self._reload_hotkey()
        self._apply_window_protection()
        self._reload_process_monitor()

    def _reload_hotkey(self):
        self.global_hotkey.stop()
        if self.settings.get("hotkey_enabled", True):
            self.global_hotkey.start(self.settings.get("hotkey",
                                                      "Ctrl+Alt+S"))
        self.guard_hotkey.stop()
        if self.settings.get("guard_hotkey_enabled", True):
            self.guard_hotkey.start(self.settings.get("guard_hotkey",
                                                      "Ctrl+Alt+G"))

    def _on_hotkey_status(self, ok, hotkey, err):
        if ok:
            self._log(self.tr("hk_registered", hk=hotkey), "info")
        else:
            self._log(self.tr("hk_failed", hk=hotkey), "err")

    def _on_guard_hotkey_status(self, ok, hotkey, err):
        self._on_hotkey_status(ok, hotkey, err)

    def begin_capture_hotkey(self, btn, setting_key="hotkey"):
        btn.config(text=self.tr("s_hotkey_capture"))

        def handler(e):
            mods = 0
            if e.state & 0x004:
                mods |= MOD_CONTROL
            if e.state & 0x08:
                mods |= MOD_ALT
            if e.state & 0x001:
                mods |= MOD_SHIFT
            k = e.keysym
            if k in ("Control_L", "Control_R", "Alt_L", "Alt_R",
                     "Shift_L", "Shift_R"):
                return
            vk = key_to_vk(k)
            if vk is None or mods == 0:
                return
            hk = format_hotkey(mods, vk)
            self.root.unbind("<KeyPress>")
            self.set_setting(setting_key, hk, hotkey=True)
            btn.config(text=self.tr("s_hotkey_capture") + "  [" + hk + "]")

        self.root.bind("<KeyPress>", handler)
        self.root.focus_force()

    # ================================================================
    # 安全防护
    # ================================================================
    def _apply_window_protection(self):
        enable = bool(self.settings.get("capture_protect", True))
        self.security.apply_capture_protection(enable)

    def _reload_process_monitor(self):
        names = self.settings.get("protected_processes", [])
        self.security.start_process_monitor(names,
                                           self.on_protected_state)

    def on_protected_state(self, present, matched):
        action = self.settings.get("protected_action", "capture")
        if present:
            if action == "pause":
                self.paused = True
                self.ui_q.put(("log", self.tr("protected_hide"), "info"))
            elif action in ("overlay", "all"):
                if self.overlay:
                    self.overlay.hide()
                if action == "all":
                    self.root.withdraw()
                self.ui_q.put(("log", self.tr("protected_hide"), "info"))
            # capture（默认）：仅靠防捕获，窗口保持显示，不打“已隐藏”日志
        else:
            self.paused = False
            if action == "all":
                self.root.deiconify()
            if self.is_listening and action in ("overlay", "all") and \
                    self.overlay:
                self.overlay.show()
            if action in ("overlay", "all", "pause"):
                self.ui_q.put(("log", self.tr("protected_show"), "info"))

    # ================================================================
    # 监听生命周期
    # ================================================================
    def toggle_listening(self):
        if self.is_listening:
            self.stop_listening()
        else:
            self.start_listening()

    def toggle_guard(self):
        """切换抗环境音总开关（农场/山谷）。"""
        newv = not bool(self.settings.get("guard_enabled", False))
        self.set_setting("guard_enabled", newv)
        if self.is_listening and getattr(self, "guard", None) is not None:
            self.guard.set_enabled(newv)
        self._log(self.tr("guard_on" if newv else "guard_off"), "info")
        self._refresh_guard_button()

    def _refresh_guard_button(self):
        btn = getattr(self, "btn_guard", None)
        if btn is None:
            return
        on = bool(self.settings.get("guard_enabled", False))
        btn.config(text=self.tr("home_guard_on" if on else "home_guard"))

    def start_listening(self):
        if self.is_listening:
            return
        if self.selected_source is None:
            self._log(self.tr("log_select_source"), "err")
            return
        try:
            cfg = {}
            try:
                with open(resource_path("config.json"),
                          encoding="utf-8") as f:
                    cfg = json.load(f)
            except Exception:
                cfg = {}
            chunk_ms = int(cfg.get("chunk_duration_ms", 250))

            self.matcher = AudioMatcher(
                resource_dir(),
                score_threshold=float(cfg.get("match_threshold", 0.40)),
                margin_threshold=float(cfg.get("min_margin", 0.20)),
                cooldown=float(cfg.get("cooldown_ms", 2000)) / 1000.0)
            self.capture = self._make_capture(self.selected_source,
                                              chunk_ms)
            self.capture.start()
            # 抗环境音：用采集采样率 + 随程序提供的农场/山谷环境样本预置噪声谱
            self.guard = AudioGuard(
                self.settings.all(),
                sample_rate=self.capture.samplerate,
                env_dir=resource_path("env"))

            self.is_listening = True
            self.paused = False
            self._window_chunks = max(4, int(
                max(2.0, float(cfg.get("buffer_seconds", 2.0))) * 1000 / chunk_ms))
            self._listen_stop = threading.Event()
            self._analysis_key = None
            self.analysis_var.set(self.tr("analysis_waiting"))
            self.last_trigger = 0.0

            if self.overlay is None:
                self.overlay = OverlayWindow(self)
                self.security.register_window(self.overlay.win)
                self._apply_window_protection()
            else:
                self.overlay.redraw()
            self.overlay.show_wait()
            self.overlay.show()

            self.match_thread = threading.Thread(
                target=self.match_loop,
                args=(self.capture, self.matcher, self.guard, self._listen_stop),
                daemon=True)
            self.match_thread.start()
            self._sync_listen_ui()
            self._log(self.tr("log_started",
                              dev=self.capture.device_name,
                              n=self.matcher.template_count), "ok")
        except Exception as e:
            traceback.print_exc()
            self._log(self.tr("log_start_fail", e=e), "err")
            try:
                if self.capture:
                    self.capture.stop()
            except Exception:
                pass
            self.is_listening = False
            if self._listen_stop:
                self._listen_stop.set()
            self.capture = None
            self.matcher = None
            self.analysis_var.set(self.tr("analysis_error"))
            self._sync_listen_ui()

    def _make_capture(self, source, chunk_ms):
        from audio_capture import AudioCapture
        return AudioCapture(source, chunk_ms=chunk_ms,
                            on_error=lambda m: self.ui_q.put(
                                ("log", self.tr("log_capture_err",
                                                msg=m), "err"))
                            if m else None)

    def stop_listening(self):
        self.is_listening = False
        self.paused = False
        if self._listen_stop:
            self._listen_stop.set()
        capture, thread = self.capture, self.match_thread
        try:
            if capture:
                capture.stop()
            if thread and thread is not threading.current_thread():
                thread.join(timeout=2.0)
        except Exception as e:
            self._log("stop error: %s" % e, "err")
        if self.overlay:
            self.overlay.hide()
        self.capture = None
        self.matcher = None
        self.match_thread = None
        self._last_level = 0.0
        self.analysis_var.set(self.tr("analysis_idle"))
        self._sync_listen_ui()
        self._log(self.tr("log_stopped"), "info")

    def _sync_listen_ui(self):
        if hasattr(self, "btn_toggle"):
            self.btn_toggle.configure(
                text=self.tr("home_stop") if self.is_listening
                else self.tr("home_start"),
                style="Accent.TButton")

    # ================================================================
    # 识别线程
    # ================================================================
    def match_loop(self, capture, matcher, guard, stop_event):
        # Keep the upstream path intact and run the public template bank in
        # parallel, with independent windows and the same session ownership.
        buffer = deque(maxlen=self._window_chunks)
        public_buffer = deque(maxlen=self._window_chunks)
        public_match = getattr(matcher, "match_public", None)
        previous_rms = 0.0
        stream_generation = getattr(capture, "stream_generation", 0)
        analysis_key = None

        def status(key):
            nonlocal analysis_key
            if key != analysis_key and not stop_event.is_set():
                self.ui_q.put(("analysis", stop_event, key))
                analysis_key = key

        while not stop_event.is_set():
            chunk = capture.get_audio_chunk(0.3)
            if stop_event.is_set():
                break
            if chunk is None or len(chunk) == 0:
                if getattr(capture, "state", None) == "error":
                    self.ui_q.put(("capture_failed", stop_event))
                    break
                continue
            generation = getattr(capture, "stream_generation", 0)
            if generation != stream_generation:
                buffer.clear()
                public_buffer.clear()
                previous_rms = 0.0
                stream_generation = generation
            self._last_level = float(np.sqrt((chunk ** 2).mean() + 1e-12))
            if self.paused:
                buffer.clear()
                public_buffer.clear()
                previous_rms = 0.0
                continue
            # Public pickup/drop templates get unmodified rolling audio. A sound
            # shorter than one chunk must still be checked, including its quiet
            # tail; the upstream onset/window path below remains unchanged.
            if public_match is not None:
                public_buffer.append(chunk)
                public_audio = np.concatenate(public_buffer)
                # Correlation has its own confidence gate. The legacy loudness
                # slider can discard a valid quiet 150 ms sound before matching.
                if any(float(np.sqrt(np.mean(part ** 2))) >= 1e-5
                       for part in public_buffer):
                    try:
                        public_result = public_match(public_audio, capture.samplerate)
                    except Exception as exc:
                        self.ui_q.put(("log", "template match error: %s" % exc, "err"))
                        public_result = None
                    if stop_event.is_set():
                        break
                    if public_result:
                        now = time.monotonic()
                        # Shared per-group cooldown already removes duplicates.
                        self.last_trigger = now
                        status("analysis_hit")
                        self.ui_q.put(("result", stop_event, public_result))
                        public_buffer.clear()
                        buffer.clear()
                        previous_rms = 0.0
                        continue
            g = guard.process(chunk)
            rms = float(np.sqrt((g ** 2).mean() + 1e-12))
            if rms >= self.trigger_level and previous_rms < self.trigger_level:
                buffer.clear()
            buffer.append(g)
            previous_rms = rms
            if len(buffer) < 2:
                continue
            if rms < self.trigger_level:
                status("analysis_quiet")
                continue
            audio = np.concatenate(buffer)
            try:
                result = matcher.match(audio, capture.samplerate)
            except Exception as e:
                self.ui_q.put(("log", "match error: %s" % e, "err"))
                status("analysis_error")
                continue
            if stop_event.is_set():
                break
            if not result:
                status("analysis_rejected")
                continue
            now = time.monotonic()
            if now - self.last_trigger < 0.6:
                continue
            self.last_trigger = now
            status("analysis_hit")
            self.ui_q.put(("result", stop_event, result))
            buffer.clear()

    # ================================================================
    # 日志 / 异常
    # ================================================================
    def _log(self, text, tag="info"):
        self.ui_q.put(("log", text, tag))

    def _append_log(self, text, tag):
        self._recent_events.append({"at": datetime.now().isoformat(), "tag": tag, "text": text})
        if not hasattr(self, "log_widget"):
            return
        w = self.log_widget
        w.configure(state="normal")
        w.insert("end", "[%s] %s\n" % (now_str(), text), tag)
        if int(w.index("end-1c").split(".")[0]) > 400:
            w.delete("1.0", "100.0")
        w.see("end")
        w.configure(state="disabled")

    def _sys_hook(self, et, ev, tb):
        self._log("未捕获异常:\n" + "".join(
            traceback.format_exception(et, ev, tb)), "err")

    def _tk_hook(self, et, ev, tb):
        self._log("界面回调异常:\n" + "".join(
            traceback.format_exception(et, ev, tb)), "err")

    # ================================================================
    # 主轮询
    # ================================================================
    def poll(self):
        # UI 队列
        try:
            while True:
                item = self.ui_q.get_nowait()
                if item[0] == "toggle":
                    self.toggle_listening()
                elif item[0] == "toggle_guard":
                    self.toggle_guard()
                elif item[0] == "result":
                    if item[1] is self._listen_stop and not item[1].is_set():
                        self._handle_result(item[2])
                elif item[0] == "capture_failed":
                    if item[1] is self._listen_stop and not item[1].is_set():
                        self.stop_listening()
                        self.analysis_var.set(self.tr("analysis_error"))
                elif item[0] == "analysis":
                    if item[1] is self._listen_stop and not item[1].is_set():
                        self.analysis_var.set(self.tr(item[2]))
                elif item[0] == "log":
                    self._append_log(item[1], item[2])
        except queue.Empty:
            pass

        self._update_status()
        self._draw_level()
        try:
            self._write_runtime_status()
        except Exception:
            # Diagnostic I/O must never stop the GUI result queue.
            pass
        self.root.after(80, self.poll)

    def _write_runtime_status(self):
        # Bounded local metadata, no microphone recording or audio retention.
        # The game overlay continues to show only candidate names and sizes.
        tick = time.monotonic()
        if tick - self._diagnostic_written_at < 2.0:
            return
        self._diagnostic_written_at = tick
        capture, matcher = self.capture, self.matcher
        last_audio = getattr(capture, "last_chunk_at", None)
        state = {
            "at": datetime.now().isoformat(), "engine": "upstream-plus-public-templates",
            "listening": self.is_listening, "paused": self.paused,
            "selected_source": self.selected_source,
            "trigger_level": self.trigger_level, "rms": self._last_level,
            "capture": {"running": getattr(capture, "running", False),
                        "thread_alive": bool(capture and capture.thread and capture.thread.is_alive()),
                        "device": getattr(capture, "device_name", None),
                        "sample_rate": getattr(capture, "samplerate", None),
                        "chunks": getattr(capture, "chunk_count", 0),
                        "last_chunk_age_seconds": (tick - last_audio) if last_audio else None,
                        "state": getattr(capture, "state", None),
                        "last_error": getattr(capture, "last_error", None),
                        "stream_generation": getattr(capture, "stream_generation", None)},
            "matcher_thread_alive": bool(self.match_thread and self.match_thread.is_alive()),
            "match": getattr(matcher, "last_diagnostic", None),
            "overlay": {"state": self.overlay.state if self.overlay else None,
                        "visible": bool(self.overlay and self.overlay.win.winfo_ismapped()),
                        "result": self.overlay.result if self.overlay else None},
            "events": list(self._recent_events),
        }
        try:
            from app_paths import user_data_dir
            destination = os.path.join(user_data_dir(), "runtime_status.json")
            temporary = destination + ".tmp"
            with open(temporary, "w", encoding="utf-8") as output:
                json.dump(state, output, ensure_ascii=False, indent=2)
            os.replace(temporary, destination)
        except OSError:
            pass

    def _handle_result(self, result):
        entry = entry_for_wav(result["file"])
        if entry is None:
            return
        if self.overlay:
            self.overlay.show_result(entry)
        if entry["kind"] == "single":
            name = self.i18n.item(entry["item"])
        else:
            name = self.i18n.group(entry["group"])
        self._append_log(self.tr(
            "log_recognized", name=name, file=result["file"],
            s="%.2f" % result["score"],
            m="%.2f" % result["margin"]), "ok")

    def _update_status(self):
        if self.is_listening and self.capture:
            txt = self.tr("status_listening",
                          dev=self.capture.device_name,
                          sr=self.capture.samplerate,
                          n=self.matcher.template_count)
            if getattr(self.capture, "state", None) in ("starting", "reconnecting"):
                txt = self.tr("status_reconnecting", dev=self.capture.device_name)
        else:
            txt = self.tr("status_idle")
        if self.status_var.get() != txt:
            self.status_var.set(txt)

    def _draw_level(self):
        cv = getattr(self, "level_canvas", None)
        if cv is None:
            return
        cv.delete("all")
        w = cv.winfo_width() - 4
        lvl = self._last_level if self.is_listening else 0.0
        bw = max(2, int(w * min(1.0, lvl / 0.1)))
        cv.create_rectangle(2, 3, 2 + bw, 13,
                            fill=self.theme["green"], outline="")
        gx = 2 + int(w * min(1.0, self.trigger_level / 0.1))
        cv.create_line(gx, 2, gx, 14, fill=self.theme["red"], width=2)
        cv.create_text(w - 2, 8, anchor="e", text="%.3f" % lvl,
                       fill=self.theme["fg_dim"],
                       font=("Consolas", 7))

    # ================================================================
    def on_close(self):
        try:
            self.stop_listening()
            self.global_hotkey.stop()
            self.guard_hotkey.stop()
            self.security.shutdown()
        except Exception:
            pass
        self.root.destroy()


def main():
    if "--selftest" in sys.argv:
        import traceback
        import app_paths
        udir = app_paths.user_data_dir()
        os.makedirs(udir, exist_ok=True)
        report = os.path.join(udir, "BETA_selftest_report.txt")
        ok = False
        try:
            import beta_selftest
            ok = beta_selftest.run(report)
        except Exception:
            with open(report, "w", encoding="utf-8") as f:
                f.write("FATAL during self-test:\n" + traceback.format_exc())
        # 尽力再复制一份到 exe 同目录
        if getattr(sys, "frozen", False):
            try:
                alt = os.path.join(os.path.dirname(sys.executable),
                                   "BETA_selftest_report.txt")
                with open(report, "r", encoding="utf-8") as a, \
                        open(alt, "w", encoding="utf-8") as b:
                    b.write(a.read())
            except Exception:
                pass
        sys.exit(0 if ok else 1)
    app = App()
    if "--listen" in sys.argv:
        app.root.after(500, app.start_listening)
    app.root.mainloop()


if __name__ == "__main__":
    main()
