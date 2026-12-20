"""Catalog sizes are complete; grouping preserves all same-sound candidates."""
from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from items_data import (
    ITEM_MAP, ITEM_SIZES, ITEM_SIZE_EVIDENCE, ITEM_SIZE_REFERENCES,
    ITEM_SIZE_UNKNOWN_REASONS, TEMPLATE_WAVS, entry_for_wav, group_items_by_size, item_slots,
)


class ItemSizeTests(unittest.TestCase):
    def test_every_catalog_item_has_a_verified_sourced_size(self):
        keys = set()
        for entry in ITEM_MAP.values():
            keys.update([entry["item"]] if entry["kind"] == "single"
                        else [key for key, _ in entry["items"]])
        self.assertEqual(len(keys), 56, "Original candidates plus seven red items and Studio Monitor")
        self.assertEqual(keys, set(ITEM_SIZES))
        self.assertEqual(keys, set(ITEM_SIZE_EVIDENCE))
        self.assertFalse(keys & set(ITEM_SIZE_UNKNOWN_REASONS))
        for key, size in ITEM_SIZES.items():
            self.assertIsNotNone(item_slots(key), key)
            self.assertEqual(len(size), 2, key)
            self.assertTrue(all(type(n) is int and n > 0 for n in size), key)
            source, label = ITEM_SIZE_EVIDENCE[key]
            self.assertTrue(ITEM_SIZE_REFERENCES[source]["url"].startswith("https://"))
            self.assertTrue(label)

    def test_second_audio_group_is_split_into_two_three_four_slots(self):
        entry = entry_for_wav("g2_common.wav")
        groups = group_items_by_size(entry["items"])
        self.assertEqual([slots for slots, _ in groups], [2, 3, 4])
        self.assertEqual([key for key, _ in groups[0][1]],
                         ["classified_docs", "thermal_module", "oscilloscope",
                          "game_console"])
        self.assertEqual([key for key, _ in groups[1][1]], ["artillery_scope"])
        self.assertEqual([key for key, _ in groups[2][1]],
                         ["target_locator", "antenna"])

    def test_grouping_never_drops_candidates_or_changes_colors(self):
        for wav, entry in ITEM_MAP.items():
            self.assertIs(entry_for_wav(wav), entry)
            if entry["kind"] != "group":
                continue
            before = list(entry["items"])
            groups = group_items_by_size(entry["items"])
            flattened = [item for _, items in groups for item in items]
            self.assertEqual(Counter(flattened), Counter(before), wav)
            self.assertEqual(entry["items"], before, "Input must not be mutated")
            for slots, items in groups:
                self.assertEqual(items, [item for item in before
                                         if item_slots(item[0]) == slots])
            known = [slots for slots, _ in groups if slots is not None]
            self.assertEqual(known, sorted(known))
            if any(item_slots(key) is None for key, _ in before):
                self.assertIsNone(groups[-1][0])

    def test_newly_verified_sizes_include_three_slot_items(self):
        expected = {
            "necklace": 4, "hemera_menu": 4, "lens_array": 2,
            "chaos_matter": 4, "robotic_arm": 3, "wiesel_diary": 2,
            "planet_child": 2, "nonlinear_detector": 3, "white_snake": 4,
            "photoelectric_model": 4, "feast_statue": 6, "cipher_x7l": 4,
        }
        for key, slots in expected.items():
            with self.subTest(item=key):
                self.assertEqual(item_slots(key), slots)
        group5 = group_items_by_size(entry_for_wav("g5_common.wav")["items"])
        three_slot_items = dict(group5)[3]
        self.assertEqual(three_slot_items, [("robotic_arm", "red"),
                                            ("nonlinear_detector", "purple")])

    def test_merchant_additions_keep_original_candidates_and_source_sizes(self):
        # ABI Builder v1.0.0.151.10 sound/rarity/size fields, retrieved 2026-12-21.
        expected = {
            "g1_02.wav": [("northern_stars_drink", "red", 4)],
            "g3_common.wav": [("amber_heart", "red", 6), ("mrid_laptop", "red", 4)],
            "g5_common.wav": [("civilization_record", "red", 4),
                              ("eeg", "red", 4), ("phaethon_clock", "red", 4)],
            "g7_common.wav": [("double_neck_lute", "red", 6),
                              ("studio_monitor", "gold", 4)],
        }
        from i18n import I18n
        for wav, additions in expected.items():
            entry = entry_for_wav(wav)
            self.assertEqual(entry["kind"], "group")
            for key, color, slots in additions:
                with self.subTest(wav=wav, item=key):
                    self.assertIn((key, color), entry["items"])
                    self.assertEqual(item_slots(key), slots)
                    self.assertEqual(ITEM_SIZE_EVIDENCE[key][0], "abibuilder")
                    for lang in ("zh", "en", "ja", "ru"):
                        self.assertNotEqual(I18n(lang).item(key), key)
        self.assertEqual(entry_for_wav("g1_02.wav")["items"][0], ("vase", "red"))
        self.assertIn(("chaos_matter", "red"), entry_for_wav("g3_common.wav")["items"])
        self.assertIn(("robotic_arm", "red"), entry_for_wav("g5_common.wav")["items"])
        self.assertNotIn("g7_common.wav", TEMPLATE_WAVS)
        self.assertEqual(len(TEMPLATE_WAVS), 10)
        self.assertNotEqual(I18n("zh").group(7), "7")

    def test_future_items_remain_unknown_without_dropping_candidates(self):
        self.assertEqual(item_slots("necklace"), 4)
        self.assertIsNone(item_slots("future_item_not_yet_verified"))
        items = [("future_item_not_yet_verified", "purple"), ("lion", "red"),
                 ("thermal_module", "red"), ("teapot", "red"),
                 ("necklace", "red")]
        groups = group_items_by_size(items)
        self.assertEqual([slots for slots, _ in groups], [2, 4, 6, None])
        self.assertEqual(groups[-1][1], [items[0]])
        self.assertIn(items[-1], dict(groups)[4])
        self.assertEqual(Counter(item for _, candidates in groups for item in candidates),
                         Counter(items))
        self.assertEqual(group_items_by_size([]), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
