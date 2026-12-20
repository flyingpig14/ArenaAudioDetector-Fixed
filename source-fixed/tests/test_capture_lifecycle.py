"""PortAudio lifecycle regressions, using mocks only: no system audio is captured."""
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audio_capture import AudioCapture

SOURCE = {"kind": "loopback", "index": 33, "name": "ROG DELTA II", "sr": 48000,
          "channels": 2}
DEVICE = {"index": 33, "name": "ROG DELTA II [Loopback]", "maxInputChannels": 2,
          "defaultSampleRate": 48000, "isLoopbackDevice": True}


def wait_for(predicate, timeout=1.5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError("Capture did not reach expected state")


class FakeStream:
    def __init__(self, backend, behavior, callback):
        self.backend, self.behavior, self.callback = backend, behavior, callback
        self.active = True
        self.closed = False

    def start_stream(self):
        values = np.ones((4, 2), dtype=np.float32)
        if self.behavior == "bad_callback":
            values = np.ones(5, dtype=np.float32)
        _, status = self.callback(values.tobytes(), 4, {}, 0)
        if status == 2:
            self.active = False

    def is_active(self):
        return self.active and self.behavior != "inactive"

    def stop_stream(self):
        self.active = False

    def close(self):
        self.closed = True


class FakeBackend:
    def __init__(self, behaviors, devices=None, default=None):
        self.behaviors = list(behaviors)
        self.devices = devices or [dict(DEVICE)]
        self.default = default or self.devices[0]
        self.calls, self.streams = [], []
        self.sessions = 0
        self.terminated = 0
        self.open_started = threading.Event()
        self.release_open = threading.Event()

    def make_session(self):
        self.sessions += 1
        backend = self

        class Session:
            def get_loopback_device_info_generator(self):
                return iter(backend.devices)

            def get_default_wasapi_loopback(self):
                return backend.default

            def open(self, **kwargs):
                backend.calls.append(kwargs)
                behavior = backend.behaviors[min(len(backend.calls) - 1,
                                                 len(backend.behaviors) - 1)]
                if behavior == "error":
                    raise OSError("device unavailable")
                if behavior == "blocked_open":
                    backend.open_started.set()
                    backend.release_open.wait(5)
                stream = FakeStream(backend, behavior, kwargs["stream_callback"])
                backend.streams.append(stream)
                return stream

            def terminate(self):
                backend.terminated += 1

        return Session()

    def module(self):
        return SimpleNamespace(PyAudio=self.make_session, paFloat32=1,
                               paContinue=0, paComplete=1, paAbort=2)


class CaptureLifecycleTests(unittest.TestCase):
    def make_capture(self, backend):
        errors = []
        capture = AudioCapture(dict(SOURCE), on_error=lambda error: errors.append(error))
        capture.RETRY_DELAYS = (0.001,)
        self.addCleanup(capture.stop)
        module_patch = patch.dict(sys.modules, {"pyaudiowpatch": backend.module()})
        module_patch.start()
        self.addCleanup(module_patch.stop)
        return capture, errors

    def test_inactive_stream_reopens_and_reports_health(self):
        backend = FakeBackend(["inactive", "active"])
        capture, errors = self.make_capture(backend)
        capture.start()
        wait_for(lambda: capture.stream_generation == 2 and capture.chunk_count >= 2)
        capture.stop()
        self.assertEqual(len(backend.calls), 2)
        self.assertTrue(any(error and "采集中断" in error for error in errors))
        self.assertIsNotNone(capture.last_chunk_at)
        self.assertEqual(capture.state, "stopped")
        self.assertFalse(capture.running)
        self.assertTrue(all(stream.closed for stream in backend.streams))
        self.assertEqual(backend.sessions, backend.terminated)

    def test_callback_failure_reopens_instead_of_silent_dead_stream(self):
        backend = FakeBackend(["bad_callback", "active"])
        capture, errors = self.make_capture(backend)
        capture.start()
        wait_for(lambda: capture.stream_generation == 2 and capture.chunk_count == 1)
        capture.stop()
        self.assertTrue(any(error and "回调失败" in error for error in errors))
        self.assertEqual(len(backend.calls), 2)

    def test_repeated_open_errors_stop_after_bounded_retries(self):
        backend = FakeBackend(["error"])
        capture, errors = self.make_capture(backend)
        capture.MAX_FAILURES = 3
        capture.start()
        wait_for(lambda: capture.state == "error")
        self.assertFalse(capture.running)
        self.assertEqual(len(backend.calls), 3)
        self.assertIn("连续3次", capture.last_error)
        self.assertEqual(capture.chunk_count, 0)
        self.assertEqual(backend.sessions, backend.terminated)

    def test_stop_interrupts_retry_delay_without_another_open(self):
        backend = FakeBackend(["error"])
        capture, errors = self.make_capture(backend)
        capture.RETRY_DELAYS = (5.0,)
        capture.start()
        wait_for(lambda: capture.state == "reconnecting")
        started = time.monotonic()
        capture.stop()
        self.assertLess(time.monotonic() - started, 0.5)
        self.assertEqual(len(backend.calls), 1)
        self.assertEqual(capture.state, "stopped")
        self.assertIsNone(capture.thread)

    def test_stop_timeout_keeps_worker_reference_and_prevents_double_start(self):
        backend = FakeBackend(["blocked_open"])
        capture, errors = self.make_capture(backend)
        capture.start()
        self.assertTrue(backend.open_started.wait(1))
        worker = capture.thread
        try:
            capture.stop()
            self.assertIs(capture.thread, worker)
            self.assertTrue(worker.is_alive())
            capture.start()
            self.assertIs(capture.thread, worker)
            self.assertTrue(capture._stop_event.is_set())
            self.assertEqual(len(backend.calls), 1)
        finally:
            backend.release_open.set()
            worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(capture.state, "stopped")
        self.assertEqual(capture.chunk_count, 0)
        self.assertEqual(errors, [])

    def test_device_reindex_and_default_fallback_keep_fixed_format(self):
        selected = dict(DEVICE, index=77)
        fallback = dict(DEVICE, index=88, name="Default Speakers [Loopback]",
                        defaultSampleRate=44100)
        backend = FakeBackend(["error", "active"], [selected, fallback], fallback)
        capture, errors = self.make_capture(backend)
        capture.start()
        wait_for(lambda: capture.state == "listening" and capture.chunk_count > 0)
        capture.stop()
        self.assertEqual([call["input_device_index"] for call in backend.calls], [77, 88])
        self.assertTrue(all(call["rate"] == 48000 and call["channels"] == 2
                            for call in backend.calls))
        self.assertEqual(capture.samplerate, 48000)
        self.assertEqual(capture.channels, 2)
        self.assertEqual(capture.device_name, "Default Speakers")


if __name__ == "__main__":
    unittest.main(verbosity=2)
