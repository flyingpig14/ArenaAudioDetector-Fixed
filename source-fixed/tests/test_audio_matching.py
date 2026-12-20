"""Upstream algorithm equivalence and runtime-interface regressions."""
import sys
import importlib.util
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import audio_recognizer as recognizer
from matcher import AudioMatcher


class AudioMatchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.now = 0.0
        cls.matcher = AudioMatcher(str(ROOT), clock=lambda: cls.now)
        original_dir = ROOT.parent / "source" / "ArenaAudioDetector"
        spec = importlib.util.spec_from_file_location(
            "upstream_audio_recognizer", original_dir / "audio_recognizer.py")
        cls.original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.original)
        cls.original_db = cls.original.FingerprintDB(str(original_dir))

    def setUp(self):
        self.now = 0.0
        type(self).now = 0.0
        self.matcher._last_match.clear()

    def test_clean_templates_across_capture_sample_rates(self):
        for sr in (22050, 44100, 48000):
            for path in sorted(ROOT.glob('*.wav')):
                with self.subTest(file=path.name, sr=sr):
                    self.matcher._last_match.clear()
                    audio, loaded_sr = recognizer.load_wav(str(path), target_sr=sr)
                    result = self.matcher.match(audio, loaded_sr)
                    self.assertIsNotNone(result)
                    self.assertEqual(result['file'], path.name)
                    self.assertGreaterEqual(result['score'], .40)
                    self.assertGreaterEqual(result['margin'], .20)

    def test_template_features_and_whitening_match_upstream(self):
        restored_db = self.matcher.db
        self.assertEqual(restored_db.names, self.original_db.names)
        for expected, actual in zip(self.original_db.feats, restored_db.feats):
            np.testing.assert_array_equal(actual, expected)

    def test_clean_noisy_and_short_queries_match_upstream_exactly(self):
        # This verifies a rollback, not that either algorithm works in a raid.
        rng = np.random.default_rng(9192)
        for name, path in zip(self.original_db.names, self.original_db.paths):
            audio, sr = self.original.load_wav(path)
            cases = {
                "clean": audio,
                "leading_silence": np.concatenate([np.zeros(4410), audio * .4]),
                "trailing_silence": np.concatenate([audio * .4, np.zeros(4410)]),
                "fixed_noise": audio * .3 + rng.normal(0, .02, len(audio)),
                "short_fragment": audio[:min(len(audio), 1280)],
            }
            for case, query in cases.items():
                with self.subTest(file=name, case=case):
                    expected = self.original.recognize_audio(
                        query, sr, self.original_db, return_all=True)
                    actual = recognizer.recognize_audio(
                        query, sr, self.matcher.db, return_all=True)
                    self.assertEqual(actual, expected)

    def test_cooldown_and_diagnostic_at_zero_clock(self):
        audio, sr = recognizer.load_wav(str(ROOT / 'g5_common.wav'))
        self.assertIsNotNone(self.matcher.match(audio, sr))
        self.assertEqual(self.matcher.last_diagnostic['reason'], 'accepted')
        type(self).now = 1.0
        self.assertIsNone(self.matcher.match(audio, sr))
        self.assertEqual(self.matcher.last_diagnostic['reason'], 'cooldown')
        type(self).now = 2.01
        self.assertIsNotNone(self.matcher.match(audio, sr))
        self.assertIsNotNone(self.matcher.last_diagnostic['elapsed_ms'])

    def test_invalid_silent_and_short_audio_are_rejected(self):
        for audio, reason in [(np.zeros(400), 'too_short'),
                              (np.zeros(22050), 'silence'),
                              (np.full(22050, np.nan), 'invalid_audio')]:
            with self.subTest(reason=reason):
                self.assertIsNone(self.matcher.match(audio, 22050))
                self.assertEqual(self.matcher.last_diagnostic['reason'], reason)


if __name__ == '__main__':
    unittest.main()
