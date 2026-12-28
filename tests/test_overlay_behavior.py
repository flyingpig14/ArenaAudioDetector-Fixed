"""Native Windows regression checks for the passive overlay.

Creates a short-lived test window. It does not synthesize mouse/keyboard input,
change application security settings, or interact with another process.
Run with a desktop-enabled Python: python -m unittest discover -s tests -p test_overlay_behavior.py
"""
import ctypes
import ctypes.wintypes as wt
import sys
from pathlib import Path
import tkinter as tk
from types import SimpleNamespace
import unittest

from arena_audio_detector import overlay
from arena_audio_detector.settings_store import OverlayOptions
from arena_audio_detector.items_data import RARITIES
from arena_audio_detector.i18n import I18n, LANGS
from arena_audio_detector.items_data import ITEM_MAP, entry_for_sound, item_slots


@unittest.skipUnless(sys.platform == "win32", "Windows native overlay behavior")
class OverlayBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title("ArenaAudioDetector overlay regression check")
        self.root.geometry("480x360+40+40")
        tk.Label(self.root, text="Checking passive overlay; closes automatically.").pack()
        self.root.update()
        theme = dict(blue="#0099ff", alternate="#fafafa", bg="#ffffff", bg2="#eeeeee", fg="#222222", fg_dim="#555555",
                     gold="#998800", red="#cc0000", purple="#aa44cc",
                     border="#cccccc")
        i18n = I18n("en")
        self.app = SimpleNamespace(root=self.root, theme=theme,
                                   tr=i18n.t, i18n=i18n)
        self.overlay = overlay.OverlayWindow(self.app, OverlayOptions(rarities=RARITIES))
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.GetForegroundWindow.restype = wt.HWND
        self.user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
        self.user32.GetAncestor.restype = wt.HWND
        self.user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
        self.user32.GetWindowRect.restype = wt.BOOL
        self.user32.WindowFromPoint.argtypes = [wt.POINT]
        self.user32.WindowFromPoint.restype = wt.HWND
        self.user32.IsWindowVisible.argtypes = [wt.HWND]
        self.user32.IsWindowVisible.restype = wt.BOOL
        self.get_style = getattr(self.user32, "GetWindowLongPtrW",
                                 self.user32.GetWindowLongW)
        self.get_style.argtypes = [wt.HWND, ctypes.c_int]
        self.get_style.restype = ctypes.c_ssize_t

    def tearDown(self):
        self.root.destroy()

    def hwnd(self):
        return self.user32.GetAncestor(self.overlay.win.winfo_id(), 2)

    def assert_passive(self):
        self.root.update()
        hwnd = self.hwnd()
        self.assertTrue(self.user32.IsWindowVisible(hwnd))
        styles = self.get_style(hwnd, -20)
        required = 0x00080000 | 0x00000020 | 0x08000000 | 0x00000080
        self.assertEqual(styles & required, required)
        self.assertTrue(styles & 0x00000008, "Overlay must stay topmost")
        self.assertNotEqual(self.user32.GetForegroundWindow(), hwnd,
                            "Overlay must not become the foreground window")
        rect = wt.RECT()
        self.assertTrue(self.user32.GetWindowRect(hwnd, ctypes.byref(rect)))
        # Native hit testing of title/body/bottom must select a window below
        # the overlay. No actual clicks are sent to a game or another app.
        for fraction in (0.1, 0.5, 0.9):
            point = wt.POINT((rect.left + rect.right) // 2,
                             rect.top + int((rect.bottom - rect.top) * fraction))
            hit = self.user32.WindowFromPoint(point)
            hit_root = self.user32.GetAncestor(hit, 2) if hit else None
            self.assertNotEqual(hit_root, hwnd, "Overlay intercepted native hit test")

    def show_sample(self):
        before = self.user32.GetForegroundWindow()
        self.overlay.show_result({"kind": "single", "item": "teapot", "color": "red"})
        self.assert_passive()
        self.assertEqual(self.user32.GetForegroundWindow(), before,
                         "Showing a result must preserve the previous foreground window")

    def rows(self):
        return [row for row in self.overlay.body.winfo_children() if row.winfo_class() != "SlotDivider"]

    def candidates(self):
        for row in self.rows():
            size, name = row.winfo_children()[:2]
            yield name, size

    def candidate_text(self):
        return [(name.cget("text"), size.cget("text")) for name, size in self.candidates()]

    def assert_candidate_rows(self, entry):
        candidates = ([(entry["item"], entry.get("color", "red"))]
                      if entry["kind"] == "single" else entry["items"])
        candidates = sorted(candidates, key=lambda item: -(item_slots(item[0]) or 0))
        labels = list(self.candidates())
        self.assertEqual(len(labels), len(candidates),
                         "Every candidate needs its own row; no group-only summary")
        for (label, badge), (key, color) in zip(labels, candidates):
            slots = item_slots(key)
            size = self.app.tr("ov_slots_compact",
                               sizes=str(slots) if slots is not None else "?")
            self.assertEqual((label.cget("text"), badge.cget("text")),
                             (self.app.i18n.item(key), size),
                             "Each candidate must retain its own slot count")
            self.assertEqual(label.cget("fg"), self.app.theme[color],
                             "Each candidate must retain its rarity color")

    def assert_rows_fit(self):
        self.root.update()
        win = self.overlay.win
        left, top = win.winfo_rootx(), win.winfo_rooty()
        right, bottom = left + win.winfo_width(), top + win.winfo_height()
        for name, badge in self.candidates():
            self.assertLessEqual(name.winfo_rootx() + name.winfo_width(), badge.winfo_rootx())
        for label in (widget for pair in self.candidates() for widget in pair):
            self.assertTrue(label.winfo_ismapped(), "Candidate row is hidden")
            self.assertGreaterEqual(label.winfo_rootx(), left)
            self.assertGreaterEqual(label.winfo_rooty(), top)
            self.assertLessEqual(label.winfo_rootx() + label.winfo_width(), right)
            self.assertLessEqual(label.winfo_rooty() + label.winfo_height(), bottom,
                                 "Long candidate groups must not lose their last rows")
            self.assertGreaterEqual(label.winfo_width(), label.winfo_reqwidth(),
                                    "Wrapped text must fit the available row width")
            self.assertGreaterEqual(label.winfo_height(), label.winfo_reqheight(),
                                    "Translated names must not be vertically clipped")

    def test_idle_hidden_and_initial_result_passive(self):
        self.assertFalse(self.user32.IsWindowVisible(self.hwnd()))
        self.overlay.show()
        self.assertFalse(self.user32.IsWindowVisible(self.hwnd()))
        self.show_sample()
        self.assertEqual(self.candidate_text(),
                         [("Antique Teapot", "4 slots")])
        self.assert_rows_fit()

    def test_state_changes_remap_and_candidate_sizes_stay_attached(self):
        self.show_sample()
        self.overlay.show_result({"kind": "group", "group": "Group test",
                                  "items": [("thermal_module", "red"),
                                            ("artillery_scope", "gold"),
                                            ("target_locator", "red"),
                                            ("future_item_not_yet_verified", "purple")]})
        self.assert_passive()
        expected = [("Target Locator Module", "4 slots"), ("Artillery Scope", "3 slots"),
                    ("Thermal Imaging Module", "2 slots"),
                    ("future_item_not_yet_verified", "? slots")]
        self.assertEqual(self.candidate_text(), expected,
                         "Keep unknown candidates, each with its own size label")
        self.assertEqual([name.cget("fg") for name, _ in self.candidates()],
                         [self.app.theme[c] for c in ("red", "gold", "red", "purple")])
        self.assert_rows_fit()
        before = self.user32.GetForegroundWindow()
        self.overlay.redraw()
        self.assert_passive()
        self.assertEqual(self.candidate_text(), expected)
        self.assertEqual(self.user32.GetForegroundWindow(), before)
        self.overlay.hide()
        self.root.update()
        self.assertFalse(self.user32.IsWindowVisible(self.hwnd()))
        self.overlay.show()
        self.assert_passive()
        self.overlay.show_wait()
        self.root.update()
        self.assertFalse(self.user32.IsWindowVisible(self.hwnd()))

    def test_all_sound_candidates_keep_names_sizes_and_colors(self):
        for sound_id, entry in ITEM_MAP.items():
            with self.subTest(sound_id=sound_id):
                self.overlay.show_result(entry)
                self.assert_candidate_rows(entry)
                self.assertTrue(all("?" not in size for _, size in self.candidate_text()),
                                "Every catalog candidate now has a verified slot count")
                self.assert_passive()

    def test_translated_long_groups_are_complete_and_not_clipped(self):
        for lang, _ in LANGS:
            self.app.i18n.set_lang(lang)
            for sound_id in (18, 22):
                with self.subTest(language=lang, sound_id=sound_id):
                    self.overlay.show_result(ITEM_MAP[sound_id])
                    self.assert_candidate_rows(ITEM_MAP[sound_id])
                    self.assert_rows_fit()
                    self.assert_passive()

    def test_non_red_notice_only_replaces_candidates_in_red_only_mode(self):
        self.app.i18n.set_lang("zh")
        entry = entry_for_sound(1)
        self.overlay.show_result(entry)
        self.assertIsNone(self.overlay.result)
        self.overlay.options = OverlayOptions(rarities=("red",))
        self.overlay.show_result(ITEM_MAP[18])
        self.overlay.show_result(entry)
        self.assert_passive()
        self.assertEqual([label.cget("text") for label in self.rows()], ["不是红"])
        self.overlay.show_result(ITEM_MAP[32])
        self.assert_passive()
        self.assertEqual(len(self.rows()[0].winfo_children()), 3)

    def test_vertical_six_hint_is_limited_to_gyroscope_group(self):
        self.app.i18n.set_lang("zh")
        for sound, colors, count in [(18, ("red",), 1), (18, RARITIES, 1),
                                     (18, ("blue",), 0), (22, ("red",), 0)]:
            self.overlay.options = OverlayOptions(rarities=colors)
            self.overlay.show_result(ITEM_MAP[sound])
            badges = [row.winfo_children()[0].cget("text") for row in self.rows()]
            notes = [w for row in self.rows() for w in row.winfo_children()
                     if isinstance(w, tk.Label) and w.cget("text") == "竖6必红"]
            self.assertEqual(len(notes), count)
            if count:
                self.assertEqual(badges[:4], ["6 格"] * 4)
                self.assertIs(notes[0].master, self.rows()[0])

    def test_red_odds_fit_and_remain_passive(self):
        self.app.i18n.set_lang("zh")
        for scale in (70, 100, 160):
            self.overlay.options = OverlayOptions(scale=scale, rarities=("red",))
            self.overlay.show_result(ITEM_MAP[18])
            self.assert_passive()
            positions = set()
            for row in self.rows():
                badge, name, odds, *notes = row.winfo_children()
                positions.add((badge.winfo_rootx(), odds.winfo_rootx()))
                for note in notes:
                    self.assertLessEqual(name.winfo_rootx() + name.winfo_width(), note.winfo_rootx())
                    self.assertLessEqual(note.winfo_rootx() + note.winfo_width(), badge.winfo_rootx())
                for label in row.winfo_children():
                    self.assertGreaterEqual(label.winfo_width(), label.winfo_reqwidth())
                    self.assertGreaterEqual(label.winfo_height(), label.winfo_reqheight())
                self.assertLessEqual(odds.winfo_rootx() + odds.winfo_width(),
                                     self.overlay.win.winfo_rootx() + self.overlay.win.winfo_width())

            self.assertEqual(len(positions), 1)

    def test_saved_position_and_scale_keep_filtered_window_passive(self):
        self.overlay.options = OverlayOptions((48, 80), 120, ("red",))
        self.overlay.show_result(ITEM_MAP[10])
        self.assert_passive()
        self.assertGreater(self.overlay.win.winfo_width(), 432)
        self.assertEqual((self.overlay.win.winfo_x(), self.overlay.win.winfo_y()), (48, 80))
        self.assertEqual(len(self.rows()), 2)
        self.overlay.options = OverlayOptions(rarities=("blue",))
        self.overlay.show_result(ITEM_MAP[32])
        self.assertFalse(self.user32.IsWindowVisible(self.hwnd()))
        self.overlay.show_result(ITEM_MAP[36])
        self.assertEqual(len(self.rows()), 1)
        self.assert_passive()

    def test_result_hides_after_four_seconds(self):
        self.show_sample()
        self.root.after(4200, self.root.quit)
        self.root.mainloop()
        self.assertFalse(self.user32.IsWindowVisible(self.hwnd()))



if __name__ == "__main__":
    unittest.main(verbosity=2)
