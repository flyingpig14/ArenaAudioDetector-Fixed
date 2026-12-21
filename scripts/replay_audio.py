"""Offline replay through the production capture loop. No GUI or device access."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import threading
from types import SimpleNamespace

import numpy as np

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE / "arena_audio_detector"
CORPUS = BASE / "tests" / "negative_audio"
from arena_audio_detector.audio_io import load_wav
from arena_audio_detector.audio_stream import run_match_loop
from arena_audio_detector.merchant_matcher import MerchantMatcher

RATE = 48000


class Replay:
    samplerate = RATE

    def __init__(self, audio, event, chunk_size):
        self.audio = np.pad(audio.astype(np.float32), (0, -len(audio) % chunk_size))
        self.chunk_size = chunk_size
        self.end = 0
        self.event = event

    def get_audio_chunk(self, timeout):
        if self.end >= len(self.audio):
            self.event.set()
            return None
        self.end += self.chunk_size
        return self.audio[self.end-self.chunk_size:self.end]


def main():
    config = json.loads((ROOT / "config.json").read_text())
    size = int(RATE * config["chunk_duration_ms"] / 1000)
    matcher = MerchantMatcher(ROOT / "merchant_templates")
    cases = defaultdict(list)
    rng = np.random.default_rng(4120)

    def replay(condition, name, audio, expected=None, onset=0):
        event = threading.Event()
        capture = Replay(audio, event, size)
        hits = []

        def publish(message):
            if message[0] == "result":
                hits.append((message[2]["sound_id"], round((capture.end-onset)*1000/RATE, 1)))
            if message[0] == "match_error":
                raise RuntimeError(message[2])

        events = SimpleNamespace(put=publish)
        run_match_loop(events, capture, matcher, event,
                       window_chunks=int(config["buffer_seconds"] * RATE / size),
                       cooldown=config["cooldown_ms"] / 1000, clock=lambda: capture.end / RATE)
        cases[condition].append(dict(name=name, expected=expected, hits=hits))

    for row in json.loads((CORPUS / "manifest.json").read_text()):
        y, _ = load_wav(str(CORPUS / row["file"]))
        replay("other_sounds", row["file"], np.pad(y * .7, (11184, 24000)))

    bank = ROOT / "merchant_templates"
    for row in json.loads((bank / "manifest.json").read_text())["templates"]:
        name, target = row["file"], row["group"]
        y, _ = load_wav(str(bank / name))
        for onset, gain in [(624, .7), (11184, .05), (11856, .7)]:
            audio = np.pad(y * gain, (onset, 24000))
            replay("clean", f"{name}@{onset}", audio, target, onset)
            noise = rng.standard_normal(len(audio))
            noise *= np.linalg.norm(y * gain) / np.linalg.norm(noise[onset:onset+len(y)])
            replay("white_noise_6dB", f"{name}@{onset}", audio + noise * 10**(-6/20), target, onset)

    summary = {}
    for condition, rows in cases.items():
        delays = [ms for r in rows for sound, ms in r["hits"] if sound == r["expected"]]
        summary[condition] = dict(
            cases=len(rows), correct=sum([h[0] for h in r["hits"]] == ([] if r["expected"] is None else [r["expected"]]) for r in rows),
            missed=sum(r["expected"] is not None and not r["hits"] for r in rows),
            wrong=sum(any(sound != r["expected"] for sound, _ in r["hits"]) for r in rows),
            duplicates=sum(len(r["hits"]) > 1 for r in rows))
        if delays:
            summary[condition]["onset_to_chunk_end_ms_p50_p95"] = np.round(np.percentile(delays,[50,95]),1).tolist()
    print(json.dumps(summary, indent=2))
    report = dict(scope="Known reference replay, simulated timing, no live sessions",
                  seed=4120, summary=summary, cases=cases)
    (BASE / "build").mkdir(exist_ok=True)
    (BASE / "build" / "merchant_stream_results.json").write_text(json.dumps(report, indent=2))
    return int(any(summary[name]["correct"] != count for name, count in
                   (("clean", 60), ("white_noise_6dB", 60), ("other_sounds", 56))))


if __name__ == "__main__":
    sys.exit(main())
