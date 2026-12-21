"""Regression tests for real-time windowing, lifecycle and device changes."""
import queue
import sys
import threading
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
import numpy as np

from arena_audio_detector.audio_stream import run_match_loop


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
            return {"sound_id": 22, "score": .9, "margin": .6}
        return None


class StreamingTests(unittest.TestCase):
    def run_stream(self, amplitudes, matcher=None):
        event = threading.Event()
        events = queue.Queue()
        chunks = [np.full(250, a, np.float32) for a in amplitudes]
        capture = Capture(chunks, event)
        matcher = matcher or Matcher()
        run_match_loop(events, capture, matcher, event)
        messages = []
        while not events.empty():
            messages.append(events.get_nowait())
        return matcher.calls, messages

    def test_non_red_does_not_cut_off_red_sound_in_same_chunk(self):
        from arena_audio_detector.audio_io import load_wav
        from arena_audio_detector.merchant_matcher import MerchantMatcher
        bank = Path(__file__).resolve().parents[1] / "arena_audio_detector" / "merchant_templates"
        first = load_wav(str(bank / "01_pickup.wav"))[0]
        second = load_wav(str(bank / "06_pickup.wav"))[0]
        audio = np.pad(np.concatenate([first, second]), (0, 24000))
        for red_only, expected in ((True, [1, 6]), (False, [6])):
            stop = threading.Event()
            events = queue.Queue()
            capture = Capture([audio[i:i+12000] for i in range(0, len(audio), 12000)], stop)
            capture.samplerate = 48000
            run_match_loop(events, capture, MerchantMatcher(bank), stop,
                           non_red_matcher=MerchantMatcher(bank, non_red=True),
                           red_only=lambda: red_only)
            self.assertEqual([msg[2]["sound_id"] for msg in events.queue], expected)

    def test_quiet_sound_and_silent_tail_reach_matcher(self):
        calls, _ = self.run_stream([.0001, 0, 0])
        self.assertEqual([len(x) for x in calls], [250, 500, 750])

    def test_hit_clears_window_and_history_is_bounded(self):
        calls, messages = self.run_stream([.03] * 10, Matcher(hit=True))
        self.assertEqual([len(x) for x in calls],
                         [250, 250, 500, 750, 1000, 1250, 1500, 1750, 2000, 2000])
        self.assertEqual(len([m for m in messages if m[0] == "result"]), 1)

    def test_cooldown_uses_sound_id_and_expires(self):
        event = threading.Event()
        events = queue.Queue()
        hits = iter([10, 10, 22, 10])
        times = iter([0, .25, .5, 2])
        matcher = SimpleNamespace(match=lambda audio, sr: {"sound_id": next(hits)})
        capture = Capture([np.full(250, .03, np.float32)] * 4, event)
        run_match_loop(events, capture, matcher, event, clock=lambda: next(times))
        self.assertEqual([m[2]["sound_id"] for m in events.queue if m[0] == "result"],
                         [10, 22, 10])

    def test_silence_skips_matching(self):
        calls, messages = self.run_stream([0] * 5)
        self.assertFalse(calls)
        self.assertFalse(messages)

    def test_stopped_worker_cannot_publish_a_late_result(self):
        event = threading.Event()
        matcher = Matcher(hit=True, stop_during_match=event)
        events = queue.Queue()
        capture = Capture([np.full(250,.03,np.float32)] * 2, event)
        run_match_loop(events, capture, matcher, event)
        self.assertTrue(events.empty())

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
        events = queue.Queue()
        run_match_loop(events, capture, matcher, event)
        self.assertEqual([len(x) for x in matcher.calls], [250, 500, 250, 500])

    def test_failed_capture_reports_stop_instead_of_waiting_forever(self):
        event = threading.Event()
        capture = SimpleNamespace(state="error", get_audio_chunk=lambda timeout: None)
        events = queue.Queue()
        run_match_loop(events, capture, Matcher(), event)
        self.assertEqual(events.get_nowait(), ("capture_failed", event))

    def test_source_switch_restarts_capture_and_remembers_name(self):
        from arena_audio_detector.app import App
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
