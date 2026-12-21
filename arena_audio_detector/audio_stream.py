"""Run pickup/drop recognition independently of the Windows UI."""
from collections import deque
import time

import numpy as np

from arena_audio_detector.merchant_matcher import MARGIN_THRESHOLD, SCORE_THRESHOLD


def run_match_loop(events, capture, matcher, stop_event, *, window_chunks=8,
                   cooldown=2.0, clock=time.monotonic, non_red_matcher=None,
                   red_only=None):
    chunks = deque(maxlen=window_chunks)
    secondary_chunks = deque(maxlen=window_chunks)
    last_hit = {}
    generation = getattr(capture, "stream_generation", 0)

    while not stop_event.is_set():
        chunk = capture.get_audio_chunk(0.3)
        if stop_event.is_set():
            break
        if chunk is None or len(chunk) == 0:
            if getattr(capture, "state", None) == "error":
                events.put(("capture_failed", stop_event))
                break
            continue
        current = getattr(capture, "stream_generation", 0)
        if current != generation:
            chunks.clear()
            secondary_chunks.clear()
            last_hit.clear()
            generation = current
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        # Keep quiet tails until the entire reference fits in the window.
        chunks.append((chunk, rms))
        if non_red_matcher is not None and red_only is not None and red_only():
            secondary_chunks.append(chunk)
        else:
            secondary_chunks.clear()
        if not any(level >= 1e-5 for _, level in chunks):
            continue
        try:
            audio = np.concatenate([part for part, _ in chunks])
            result = matcher.match(audio, capture.samplerate)
            primary_hit = result is not None
            if not primary_hit and secondary_chunks:
                score = matcher.last_diagnostic.get("score", 0)
                if score < SCORE_THRESHOLD:
                    candidate = non_red_matcher.match(np.concatenate(secondary_chunks), capture.samplerate)
                    if candidate and candidate["score"] - score >= MARGIN_THRESHOLD:
                        result = candidate
        except Exception as exc:
            events.put(("match_error", stop_event, str(exc)))
            break
        if stop_event.is_set():
            break
        if not result:
            continue
        sound_id = result["sound_id"]
        now = clock()
        # A non-red hit can overlap a longer red reference that is still arriving.
        if primary_hit:
            chunks.clear()
        secondary_chunks.clear()
        if sound_id in last_hit and now - last_hit[sound_id] < cooldown:
            continue
        last_hit[sound_id] = now
        events.put(("result", stop_event, result))
