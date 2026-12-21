"""Offline public-clip coverage and held-out sound-group checks.

These tests use public website assets and synthetic disturbances, not recorded
live game sessions. They verify coverage of known references and timing cases.
"""
import json
from pathlib import Path
import sys
import time
import unittest
import numpy as np
BASE = Path(__file__).resolve().parents[1]
SOURCE = BASE / "arena_audio_detector"
from arena_audio_detector.audio_io import load_wav
from arena_audio_detector.merchant_matcher import MerchantMatcher


class MerchantMatchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = SOURCE / 'merchant_templates'
        cls.matcher = MerchantMatcher(cls.bank)
        cls.references = json.loads((cls.bank / 'manifest.json').read_text(encoding='utf-8'))['templates']

    def load(self, reference):
        return load_wav(str(self.bank / reference['file']), target_sr=48000)[0]

    def test_all_twenty_actions_with_gain_offsets_and_synthetic_noise(self):
        rng = np.random.default_rng(20621)
        passed = 0
        for reference in self.references:
            y = self.load(reference)
            for offset in (0.0, .01337, .12345, .24998):
                for gain in (.05, .7):
                    start = int(offset * 48000)
                    signal = np.zeros(96000)
                    signal[start:start + len(y)] = y * gain
                    amplitude = np.sqrt(np.mean((y * gain) ** 2))
                    white = rng.standard_normal(len(signal)) * amplitude / 2
                    raw_wind = rng.standard_normal(len(signal))
                    spectrum = np.fft.rfft(raw_wind)
                    spectrum[np.fft.rfftfreq(len(signal), 1 / 48000) > 180] = 0
                    wind = np.fft.irfft(spectrum, len(signal))
                    wind *= amplitude / max(np.std(wind), 1e-12)
                    for noise_name, noise in (("clean", np.zeros_like(signal)), ("white", white), ("wind", wind)):
                        with self.subTest(reference=reference['file'], offset=offset, gain=gain, noise=noise_name):
                            result = self.matcher.match(signal + noise, 48000)
                            self.assertIsNotNone(result, self.matcher.last_diagnostic)
                            self.assertEqual(result['sound_id'], reference['group'])
                            passed += 1
        self.assertEqual(passed, 480)

    def test_250ms_rolling_chunks_recognize_each_action(self):
        # Include starts immediately before a chunk boundary: a 150ms sound
        # can be followed by quiet chunks, which must still reach this bank.
        for reference in self.references:
            y = self.load(reference) * .05
            for start in (0, 1, 6457, 11999):
                signal = np.zeros(120000)
                signal[start:start + len(y)] = y
                detected = []
                for end in range(12000, len(signal) + 1, 12000):
                    result = self.matcher.match(signal[max(0, end - 96000):end], 48000)
                    if result:
                        detected.append(result['sound_id'])
                with self.subTest(reference=reference['file'], start=start):
                    self.assertIn(reference['group'], detected)
                    self.assertEqual(set(detected), {reference['group']})

    def test_other_fifty_six_public_actions_are_rejected(self):
        directory = BASE / 'tests' / 'negative_audio'
        if not (directory / 'manifest.json').exists():
            self.skipTest('Downloaded negative-control corpus is not included in the application')
        rows = json.loads((directory / 'manifest.json').read_text())
        positive_groups = {item['group'] for item in self.references}
        negatives = [r for r in rows if r['group'] not in positive_groups]
        self.assertEqual(len(negatives), 56)
        for row in negatives:
            y, sr = load_wav(str(directory / row['file']), target_sr=48000)
            signal = np.zeros(96000)
            signal[5927:5927 + len(y)] = y
            with self.subTest(reference=row['file']):
                self.assertIsNone(self.matcher.match(signal, sr), self.matcher.last_diagnostic)

    def test_silence_invalid_noise_and_tiny_fragments_rejected(self):
        rng = np.random.default_rng(125)
        invalid = [np.zeros(96000), np.ones(96000) * np.nan,
                   np.ones(96000) * np.inf, np.zeros(32),
                   rng.standard_normal(96000) * .02,
                   np.sin(np.arange(96000) * 2 * np.pi * 1000 / 48000) * .2]
        for audio in invalid:
            self.assertIsNone(self.matcher.match(audio, 48000))
        for reference in self.references:
            y = self.load(reference)
            strongest = int(np.argmax(np.abs(y)))
            signal = np.zeros(96000)
            tiny = y[max(0, strongest - 100):strongest + 100]
            signal[12000:12000 + len(tiny)] = tiny
            self.assertIsNone(self.matcher.match(signal, 48000), self.matcher.last_diagnostic)

    def test_stereo_input_and_same_group_variants_do_not_compete(self):
        y = self.load(self.references[0])
        stereo = np.column_stack((y * .7, y * .3))
        result = self.matcher.match(stereo, 48000)
        self.assertIsNotNone(result)
        self.assertEqual(result['sound_id'], self.references[0]['group'])
        self.assertGreater(result['margin'], .15)


if __name__ == '__main__':
    unittest.main(verbosity=2)
