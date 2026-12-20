"""Regression tests for real-time windowing, lifecycle and device changes."""
import queue
import sys
import threading
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import App


class Capture:
    samplerate = 1000
    def __init__(self, chunks, event):
        self.chunks = deque(chunks)
        self.event = event
    def get_audio_chunk(self, timeout):
        if not self.chunks:
            self.event.set()
            return None
        return self.chunks.popleft()


class Matcher:
    def __init__(self, hit=False, stop_during_match=None):
        self.calls = []
        self.hit = hit
        self.stop = stop_during_match
    def match(self, audio, sr):
        self.calls.append(audio.copy())
        if self.stop:
            self.stop.set()
        if self.hit and len(self.calls) == 1:
            return {"file": "g5_common.wav", "score": .9, "margin": .6}
        return None


class StreamingTests(unittest.TestCase):
    def run_stream(self, amplitudes, matcher=None):
        event = threading.Event()
        fake = SimpleNamespace(_window_chunks=8, paused=False, trigger_level=.01,
                               last_trigger=0.0, ui_q=queue.Queue())
        chunks = [np.full(250, a, np.float32) for a in amplitudes]
        capture = Capture(chunks, event)
        matcher = matcher or Matcher()
        guard = SimpleNamespace(process=lambda x: x)
        App.match_loop(fake, capture, matcher, guard, event)
        messages = []
        while not fake.ui_q.empty():
            messages.append(fake.ui_q.get_nowait())
        return matcher.calls, messages

    def test_original_onset_starts_a_clean_window(self):
        calls, _ = self.run_stream([0, 0, .03, .03])
        self.assertEqual([len(x) for x in calls], [500])
        np.testing.assert_array_equal(calls[0], np.float32(.03))

    def test_original_gate_skips_quiet_tail(self):
        calls, _ = self.run_stream([.03, .03, 0, 0])
        self.assertEqual([len(x) for x in calls], [500])

    def test_original_hit_resets_the_window(self):
        calls, messages = self.run_stream([.03] * 10, Matcher(hit=True))
        self.assertEqual([len(x) for x in calls],
                         [500, 500, 750, 1000, 1250, 1500, 1750, 2000])
        self.assertEqual(len([m for m in messages if m[0] == "result"]), 1)

    def test_low_level_skips_matching_and_explains_why(self):
        calls, messages = self.run_stream([.001] * 5)
        self.assertFalse(calls)
        self.assertEqual([m[2] for m in messages if m[0] == "analysis"],
                         ["analysis_quiet"])

    def test_stopped_worker_cannot_publish_a_late_result(self):
        event = threading.Event()
        matcher = Matcher(hit=True, stop_during_match=event)
        fake = SimpleNamespace(_window_chunks=8, paused=False, trigger_level=.01,
                               last_trigger=0.0, ui_q=queue.Queue())
        capture = Capture([np.full(250,.03,np.float32)] * 2, event)
        App.match_loop(fake, capture, matcher,
                       SimpleNamespace(process=lambda x:x), event)
        self.assertTrue(fake.ui_q.empty())

    def test_reconnected_capture_starts_with_fresh_audio(self):
        event = threading.Event()
        capture = Capture([np.full(250,.03,np.float32)] * 4, event)
        capture.stream_generation = 1
        get_chunk = capture.get_audio_chunk
        count = 0
        def next_chunk(timeout):
            nonlocal count
            count += 1
            if count == 3:
                capture.stream_generation += 1
            return get_chunk(timeout)
        capture.get_audio_chunk = next_chunk
        matcher = Matcher()
        fake = SimpleNamespace(_window_chunks=8, paused=False, trigger_level=.01,
                               last_trigger=0.0, ui_q=queue.Queue())
        App.match_loop(fake, capture, matcher,
                       SimpleNamespace(process=lambda x:x), event)
        self.assertEqual([len(x) for x in matcher.calls], [500, 500])

    def test_failed_capture_reports_stop_instead_of_waiting_forever(self):
        event = threading.Event()
        capture = SimpleNamespace(state="error", get_audio_chunk=lambda timeout: None)
        fake = SimpleNamespace(_window_chunks=8, paused=False, trigger_level=.01,
                               last_trigger=0.0, ui_q=queue.Queue())
        App.match_loop(fake, capture, Matcher(),
                       SimpleNamespace(process=lambda x:x), event)
        self.assertEqual(fake.ui_q.get_nowait(), ("capture_failed", event))

    def test_public_path_checks_a_subchunk_sound_before_upstream_gate(self):
        class PublicMatcher(Matcher):
            def __init__(self):
                super().__init__()
                self.public_calls = []
            def match_public(self, audio, sr):
                self.public_calls.append(audio.copy())
                return {"file":"g2_common.wav", "score":.9,"margin":.7}
        matcher = PublicMatcher()
        calls, messages = self.run_stream([.02], matcher)
        self.assertFalse(calls)
        self.assertEqual(len(matcher.public_calls), 1)
        self.assertEqual(len([m for m in messages if m[0] == "result"]), 1)

    def test_public_path_keeps_short_sound_through_its_quiet_tail(self):
        class PublicMatcher(Matcher):
            def __init__(self):
                super().__init__()
                self.public_calls = []
            def match_public(self, audio, sr):
                self.public_calls.append(audio.copy())
                if len(audio) >= 500:
                    return {"file":"g2_common.wav", "score":.9,"margin":.7}
        matcher = PublicMatcher()
        calls, messages = self.run_stream([.02, 0], matcher)
        self.assertEqual([len(a) for a in matcher.public_calls], [250,500])
        self.assertFalse(calls)
        self.assertEqual(len([m for m in messages if m[0] == "result"]), 1)

    def test_public_window_does_not_cross_pause(self):
        event = threading.Event()
        fake = SimpleNamespace(_window_chunks=8, paused=False, trigger_level=.01,
                               last_trigger=0.0, ui_q=queue.Queue())
        capture = Capture([np.full(250,.03,np.float32)] * 3, event)
        original_get = capture.get_audio_chunk
        count = 0
        def get_audio(timeout):
            nonlocal count
            count += 1
            fake.paused = count == 2
            return original_get(timeout)
        capture.get_audio_chunk = get_audio
        matcher = Matcher()
        public_calls = []
        matcher.match_public = lambda audio, sr: public_calls.append(audio.copy())
        App.match_loop(fake, capture, matcher, SimpleNamespace(process=lambda x:x), event)
        self.assertEqual([len(x) for x in public_calls], [250,250])

    def test_different_public_groups_are_not_swallowed_by_ui_throttle(self):
        matcher = Matcher()
        results = iter([{"file":"g2_common.wav", "score":.9,"margin":.7},
                        {"file":"g5_common.wav", "score":.9,"margin":.7}])
        matcher.match_public = lambda audio, sr: next(results)
        _, messages = self.run_stream([.03,.03], matcher)
        self.assertEqual([m[2]["file"] for m in messages if m[0]=="result"],
                         ["g2_common.wav","g5_common.wav"])

    def test_source_switch_restarts_capture_and_remembers_name(self):
        actions = []
        settings = SimpleNamespace(update=lambda **kw: actions.append(("save", kw)))
        fake = SimpleNamespace(is_listening=True, source_combo=SimpleNamespace(current=lambda:0),
            sources=[{"kind":"loopback","index":33,"name":"ROG headset"}],
            settings=settings,
            stop_listening=lambda:actions.append(("stop",)),
            start_listening=lambda:actions.append(("start",)))
        App.on_source_selected(fake)
        self.assertEqual([a[0] for a in actions], ["stop","save","start"])
        self.assertEqual(actions[1][1]["selected_source"]["name"], "ROG headset")


if __name__ == "__main__":
    unittest.main(verbosity=2)
