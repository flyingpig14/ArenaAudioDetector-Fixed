"""Catalog sizes are complete; grouping preserves all same-sound candidates."""
from collections import Counter
from pathlib import Path
import sys
import unittest

from arena_audio_detector.items_data import (
    ITEM_MAP, OBSERVED_SLOTS, ITEM_SIZES, ITEM_SIZE_EVIDENCE, ITEM_SIZE_REFERENCES,
    ITEM_SIZE_UNKNOWN_REASONS, entry_for_sound, group_items_by_size, item_slots,
)


class ItemSizeTests(unittest.TestCase):
    def test_candidates_have_catalog_dimensions_or_observed_slot_counts(self):
        keys = set()
        for entry in ITEM_MAP.values():
            keys.update([entry["item"]] if entry["kind"] == "single"
                        else [key for key, _ in entry["items"]])
        self.assertEqual(len(keys), 69)
        self.assertEqual(keys, set(ITEM_SIZES) | set(OBSERVED_SLOTS))
        self.assertEqual(set(ITEM_SIZES), set(ITEM_SIZE_EVIDENCE))
        self.assertFalse(keys & set(ITEM_SIZE_UNKNOWN_REASONS))
        for key, size in ITEM_SIZES.items():
            self.assertIsNotNone(item_slots(key), key)
            self.assertEqual(len(size), 2, key)
            self.assertTrue(all(type(n) is int and n > 0 for n in size), key)
            source, label = ITEM_SIZE_EVIDENCE[key]
            self.assertTrue(ITEM_SIZE_REFERENCES[source]["url"].startswith("https://"))
            self.assertTrue(label)

    def test_electronic_items_group_by_occupied_slots(self):
        entry = entry_for_sound(10)
        groups = group_items_by_size(entry["items"])
        self.assertEqual([slots for slots, _ in groups], [4, 3, 2, 1])
        self.assertEqual([key for key, _ in dict(groups)[2]],
                         ["thermal_module", "oscilloscope",
                          "game_console", "floppy_drive", "vga_cable", "receiver", "signal_jammer", "dvd"])
        self.assertEqual([key for key, _ in dict(groups)[3]], ["artillery_scope"])
        self.assertEqual([key for key, _ in dict(groups)[4]],
                         ["target_locator", "antenna"])

    def test_grouping_never_drops_candidates_or_changes_colors(self):
        for sound_id, entry in ITEM_MAP.items():
            self.assertIs(entry_for_sound(sound_id), entry)
            if entry["kind"] != "group":
                continue
            before = list(entry["items"])
            groups = group_items_by_size(entry["items"])
            flattened = [item for _, items in groups for item in items]
            self.assertEqual(Counter(flattened), Counter(before), sound_id)
            self.assertEqual(entry["items"], before, "Input must not be mutated")
            for slots, items in groups:
                self.assertEqual(items, [item for item in before
                                         if item_slots(item[0]) == slots])
            known = [slots for slots, _ in groups if slots is not None]
            self.assertEqual(known, sorted(known, reverse=True))
            if any(item_slots(key) is None for key, _ in before):
                self.assertIsNone(groups[-1][0])

    def test_newly_verified_sizes_include_three_slot_items(self):
        expected = {
            "necklace": 4, "hemera_menu": 4, "lens_array": 2,
            "wiesel_diary": 2,
            "planet_child": 2, "nonlinear_detector": 3, "white_snake": 4,
            "photoelectric_model": 4, "feast_statue": 6, "cipher_x7l": 4,
        }
        for key, slots in expected.items():
            with self.subTest(item=key):
                self.assertEqual(item_slots(key), slots)
        group5 = group_items_by_size(entry_for_sound(22)["items"])
        three_slot_items = dict(group5)[3]
        self.assertEqual(three_slot_items, [("nonlinear_detector", "purple")])

    def test_merchant_additions_keep_original_candidates_and_source_sizes(self):
        # ABI Builder v1.0.0.151.10 sound/rarity/size fields, retrieved 2026-12-21.
        expected = {
            30: [("northern_stars_drink", "red", 4)],
            18: [("amber_heart", "red", 6), ("mrid_laptop", "red", 4)],
            22: [("civilization_record", "red", 4),
                              ("eeg", "red", 4), ("phaethon_clock", "red", 4)],
            14: [("double_neck_lute", "red", 6),
                              ("studio_monitor", "gold", 4)],
        }
        from arena_audio_detector.i18n import I18n
        for sound_id, additions in expected.items():
            entry = entry_for_sound(sound_id)
            self.assertEqual(entry["kind"], "group")
            for key, color, slots in additions:
                with self.subTest(sound_id=sound_id, item=key):
                    self.assertIn((key, color), entry["items"])
                    self.assertEqual(item_slots(key), slots)
                    self.assertEqual(ITEM_SIZE_EVIDENCE[key][0], "abibuilder")
                    for lang in ("zh", "en", "ja", "ru"):
                        self.assertNotEqual(I18n(lang).item(key), key)
        self.assertEqual(entry_for_sound(30)["items"][0], ("vase", "red"))
        for sound, removed in ((10, "classified_docs"), (18, "chaos_matter"),
                               (6, "utopia"), (22, "robotic_arm")):
            self.assertNotIn((removed, "red"), entry_for_sound(sound)["items"])

    def test_future_items_remain_unknown_without_dropping_candidates(self):
        self.assertEqual(item_slots("necklace"), 4)
        self.assertIsNone(item_slots("future_item_not_yet_verified"))
        items = [("future_item_not_yet_verified", "purple"), ("lion", "red"),
                 ("thermal_module", "red"), ("teapot", "red"),
                 ("necklace", "red")]
        groups = group_items_by_size(items)
        self.assertEqual([slots for slots, _ in groups], [6, 4, 2, None])
        self.assertEqual(groups[-1][1], [items[0]])
        self.assertIn(items[-1], dict(groups)[4])
        self.assertEqual(Counter(item for _, candidates in groups for item in candidates),
                         Counter(items))
        self.assertEqual(group_items_by_size([]), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
