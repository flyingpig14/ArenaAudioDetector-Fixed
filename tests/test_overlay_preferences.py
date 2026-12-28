import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk

from arena_audio_detector.appearance import Appearance, OVERLAY
from arena_audio_detector.i18n import I18n
from arena_audio_detector.items_data import ITEM_MAP, item_slots, visible_candidates
from arena_audio_detector.overlay_editor import OverlayEditor
from arena_audio_detector.settings_store import SettingsStore, OverlayOptions


class CandidateFilterTests(unittest.TestCase):
    def test_only_red_keeps_all_matching_red_candidates(self):
        red = visible_candidates(ITEM_MAP[10], ("red",))
        self.assertEqual(red, [("target_locator", "red"), ("thermal_module", "red")])
        self.assertEqual(visible_candidates(ITEM_MAP[32], ("blue",)), [])

    def test_six_slot_candidates_precede_four_slot_candidates_in_catalog_order(self):
        red = visible_candidates(ITEM_MAP[22], ("red",))
        self.assertEqual([key for key, _ in red], [
            "golden_mask", "aerospace_navigator", "birdcage", "dawn",
            "peacock_feather", "true_matrix", "civilization_record", "eeg", "phaethon_clock"])

    def test_red_items_show_six_then_four_then_two_slots(self):
        red = visible_candidates(ITEM_MAP[18], ("red",))
        self.assertEqual([item_slots(key) for key, _ in red], [6]*4 + [4]*5 + [2])

    def test_blue_items_are_opt_in(self):
        for entry in ITEM_MAP.values():
            self.assertFalse(any(color == "blue" for _, color in
                                 visible_candidates(entry, OverlayOptions().rarities)))
        blue = {key: len(visible_candidates(entry, ("blue",))) for key, entry in ITEM_MAP.items()}
        self.assertEqual({k: n for k, n in blue.items() if n}, {10: 6, 18: 3, 36: 1})

    def test_invalid_preferences_restore_usable_defaults(self):
        self.assertEqual(OverlayOptions.load({"scale": 0, "position": [1], "rarities": []}),
                         OverlayOptions())


class EditorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = tk.Tk()
        self.addCleanup(root.destroy)
        ui = Appearance(root)
        lang = I18n("zh")
        self.settings = SettingsStore(Path(temp.name) / "settings.json")
        self.app = SimpleNamespace(root=root, ui=ui, i18n=lang, tr=lang.t, theme=OVERLAY,
                                   settings=self.settings, overlay=SimpleNamespace(options=OverlayOptions(), result=None))
        root.update()
        self.editor = OverlayEditor(self.app)
        root.update()

    def select_red(self):
        for color, var in self.editor.colors.items():
            var.set(color == "red")
        self.editor.refresh()

    def test_track_press_stays_at_pointer_and_drag_follows_motion(self):
        scale = self.editor.scale
        for target, end in ((130, 145), (95, 85)):
            x, y = scale.coords(target)
            scale.event_generate("<ButtonPress-1>", x=x, y=y)
            scale.after(650, self.app.root.quit)
            self.app.root.mainloop()
            self.assertEqual(scale.get(), target)
            x, y = scale.coords(end)
            scale.event_generate("<B1-Motion>", x=x, y=y)
            scale.event_generate("<ButtonRelease-1>", x=x, y=y)
            self.assertEqual(scale.get(), end)

    def test_empty_selection_blocks_save_and_cancel_discards_edits(self):
        editor = self.editor
        for var in editor.colors.values():
            var.set(False)
        editor.refresh()
        self.assertTrue(editor.save_button.instate(["disabled"]))
        editor.save()
        self.assertTrue(editor.win.winfo_exists())
        self.select_red()
        self.assertEqual(len(editor.rows.winfo_children()), 1)
        editor.close()
        self.assertFalse(editor.preview.winfo_exists())
        self.assertEqual(self.app.overlay.options, OverlayOptions())

    def test_only_red_shows_odds_and_mixed_selection_removes_them(self):
        editor = self.editor
        self.select_red()
        panel = editor.rows.winfo_children()[0].winfo_children()[2]
        self.assertEqual([label.cget("text") for label in panel.winfo_children()],
                         ["普", "1%", "普（高）", "41%", "稀", "0%", "稀（高）", "0%", "罕", "50%"])
        editor.colors["gold"].set(True)
        editor.refresh()
        self.assertTrue(all(len(row.winfo_children()) == 2 for row in editor.rows.winfo_children()
                            if row.winfo_class() != "SlotDivider"))

    def test_dividers_only_between_sizes_and_high_tiers_follow_slot_count(self):
        self.app.overlay.result = ITEM_MAP[18]
        self.select_red()
        rows = self.editor.rows.winfo_children()
        self.assertEqual([i for i, row in enumerate(rows) if row.winfo_class() == "SlotDivider"], [4, 10])
        self.assertEqual(rows[0].winfo_children()[0].cget("text"), "6 格")
        self.assertEqual(rows[0].winfo_children()[3].cget("text"), "竖6必红")
        for index, expected in [(0, ["普", "稀", "罕", "罕（高）"]),
                                (5, ["普", "稀", "稀（高）", "罕", "罕（高）"])]:
            labels = rows[index].winfo_children()[2].winfo_children()
            self.assertEqual([label.cget("text") for label in labels[::2]], expected)

    def test_lute_group_shows_red_chance_by_size_and_keeps_gold_monitor(self):
        self.app.overlay.result = ITEM_MAP[14]
        self.select_red()
        rows = [w.winfo_children() for w in self.editor.rows.winfo_children()
                if w.winfo_class() != "SlotDivider"]
        self.assertEqual([(name.cget("text"), badge.cget("text"),
                           [label.cget("text") for label in odds.winfo_children()])
                          for badge, name, odds in rows], [
            ("双颈鲁特琴", "6 格", ["红", "100%"]),
            ("冰海战船", "6 格", ["红", "100%"]),
            ("活字印刷组", "6 格", ["红", "100%"]),
            ("傩戏面具", "4 格", ["红", "？"])])
        self.assertEqual(visible_candidates(ITEM_MAP[14], ("gold",)), [("studio_monitor", "gold")])

    def test_drag_scale_filter_save_and_reopen(self):
        editor = self.editor
        self.select_red()
        editor.scale.set(120)
        self.app.root.update()
        editor.start_drag(SimpleNamespace(x_root=editor.preview.winfo_x()+4,
                                          y_root=editor.preview.winfo_y()+8))
        editor.drag(SimpleNamespace(x_root=54, y_root=88))
        editor.save()
        expected = OverlayOptions((50, 80), 120, ("red",))
        self.assertEqual(self.app.overlay.options, expected)
        self.assertEqual(SettingsStore(self.settings.path).get("overlay"), expected)
        self.assertFalse(editor.preview.winfo_exists())
        reopened = OverlayEditor(self.app)
        self.app.root.update()
        self.assertEqual(reopened.selection(), ("red",))
        self.assertGreater(reopened.preview.winfo_width(), 432)
        reopened.reset()
        reopened.save()
        self.assertEqual(self.app.overlay.options, OverlayOptions())
