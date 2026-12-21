from fractions import Fraction
import unittest

from arena_audio_detector.merchant_odds import OFFERS
from scripts.build_merchant_odds import calculate, display_percent


class MerchantOddsTests(unittest.TestCase):
    def test_mirror_prices_keep_both_tiers_and_impossible_outcomes(self):
        self.assertEqual(OFFERS["lens_array"], [
            (0, 7, 1), (0, 25, 41), (1, 25, 0), (1, 45, 0), (2, 47, 50)])

    def test_rounding_preserves_small_positive_chances(self):
        self.assertEqual(display_percent(Fraction(42, 10000)), 1)
        self.assertEqual(display_percent(Fraction(415, 1000)), 42)
        self.assertEqual(display_percent(Fraction(0)), 0)

    def test_weighted_subpools_include_rotated_competitor_and_exclude_other_sizes(self):
        mirror = 408080047
        def pool(weight, *ids):
            return dict(typeId=100022, price=70000, profile=1, weight=weight,
                        weightTotal=len(ids), items=[dict(id=i, weight=1) for i in ids])

        data = dict(profiles=[dict(id=1, groupWeightTotal=10)],
                    items=[dict(id=mirror, soundId=18, size=[1, 2]),
                           dict(id=2, soundId=18, size=[2, 1]),
                           dict(id=3, soundId=18, size=[2, 2]),
                           dict(id=4, soundId=10, size=[1, 2])],
                    pools=[pool(4, mirror, 3, 4, 4), pool(6, 2, 3)])
        self.assertEqual(calculate(data)["lens_array"], [(0, 7, 25)])
