"""Reproducible, offline recognizer benchmark. No capture or audio playback.

Defaults compare all ten shipped templates against all seven environment recordings
at 18, 6, and 0 dB event-segment SNR, with and without synthetic transient noise.
These mixtures and synthetic bursts are not recordings of real combat or any map.
The full window is searched by each recognizer; acceptance uses score AND margin.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
from types import SimpleNamespace
from collections import Counter, defaultdict

# Small audio matrices are substantially slower with oversubscribed BLAS workers.
# Limit this benchmark process only, before importing NumPy.
for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
import numpy as np


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def rms(y):
    return float(np.sqrt(np.mean(np.asarray(y, dtype=np.float64) ** 2)))


def scaled(y, level):
    return (np.asarray(y, dtype=np.float32) * (level / max(rms(y), 1e-12))).astype(np.float32)


def colored_noise(rng, n, sr, kind="white"):
    y = rng.standard_normal(n)
    if kind != "white":
        f = np.fft.rfftfreq(n, 1.0 / sr)
        spec = np.fft.rfft(y)
        if kind == "pink":
            spec /= np.sqrt(np.maximum(f, sr / n))
            spec[0] = 0
        elif kind == "band":
            spec *= ((f >= 120) & (f <= 5000))
        y = np.fft.irfft(spec, n=n)
    return np.asarray(y, dtype=np.float32)


def burst(rng, n, sr, start, length, level):
    out = np.zeros(n, np.float32)
    count = max(8, min(int(length * sr), n))
    start = max(0, min(int(start), n - count))
    b = colored_noise(rng, count, sr, "band") * np.hanning(count)
    out[start:start + count] = scaled(b, level)
    return out


def case_stream(original, original_dir, args):
    rng = np.random.default_rng(args.seed)
    sr = original.TARGET_SR
    n = int(args.window_seconds * sr)
    templates = [(p.name, original.load_wav(str(p))[0])
                 for p in sorted(original_dir.glob("*.wav"))]
    backgrounds = [(p.name, original.load_wav(str(p))[0])
                   for p in sorted((original_dir / "env").glob("*.wav"))]
    if len(templates) != 10 or len(backgrounds) != 7:
        raise ValueError("Expected ten templates and seven shipped environment WAVs")
    if any(len(y) < n for _, y in backgrounds):
        raise ValueError("Background recordings must contain a full window; no looping is used")

    def pack(case_id, kind, audio, expected=(), **metadata):
        return {"id": case_id, "kind": kind, "expected": list(expected),
                "duration_seconds": len(audio) / sr,
                "peak": float(np.max(np.abs(audio))) if len(audio) else 0.0,
                **metadata}, np.asarray(audio, dtype=np.float32)

    # Clean regressions preserve the complete WAV and its original amplitude.
    for name, target in templates:
        yield pack("clean/" + name, "clean", target, [name])

    for name, raw_target in templates:
        target = scaled(raw_target, args.target_rms)
        length = len(target)
        if length >= n:
            raise ValueError("Window must be longer than every complete target")
        for env_name, env in backgrounds:
            # Reuse onset/background segment across SNRs for paired comparisons.
            bg_start = int(rng.integers(0, len(env) - n + 1))
            bg = np.array(env[bg_start:bg_start + n], copy=True)
            target_start = int(rng.integers(0, n - length + 1))
            active_bg_rms = rms(bg[target_start:target_start + length])
            if active_bg_rms <= 1e-10:
                raise ValueError("Selected environment segment is effectively silent")
            event = np.zeros(n, np.float32)
            event[target_start:target_start + length] = target
            burst_length = float(rng.uniform(0.08, 0.18))
            burst_start = target_start + int(rng.uniform(0.15, 0.65) * length)
            transient = burst(rng, n, sr, burst_start, burst_length,
                              args.target_rms * 1.6)
            for snr in args.snrs:
                gain = rms(target) / (10.0 ** (snr / 20.0)) / active_bg_rms
                noise = bg * gain
                for kind in args.positive_kinds:
                    total_noise = noise if kind == "stable" else noise + transient
                    local_noise_rms = rms(total_noise[target_start:target_start + length])
                    realized = 20.0 * math.log10(rms(target) / max(local_noise_rms, 1e-12))
                    yield pack(
                        f"{kind}/{name}/{env_name}/snr{snr:g}", kind,
                        event + total_noise, [name], environment=env_name,
                        background_start_seconds=bg_start / sr,
                        target_start_seconds=target_start / sr,
                        target_duration_seconds=length / sr,
                        requested_environment_snr_db=float(snr),
                        realized_total_snr_db=realized,
                        synthetic_burst=(kind == "burst"),
                    )

    # Multiple events are diagnostic: the single-result API can return either true
    # event; this does not claim that both events have been reported by a live app.
    for i in range(0, len(templates), 2):
        name_a, raw_a = templates[i]
        name_b, raw_b = templates[i + 1]
        a, b = scaled(raw_a, args.target_rms), scaled(raw_b, args.target_rms)
        if len(a) + len(b) > n:
            continue
        gap = min(int(0.08 * sr), n - len(a) - len(b))
        first = max(0, (n - len(a) - len(b) - gap) // 2)
        second = first + len(a) + gap
        audio = np.zeros(n, np.float32)
        audio[first:first + len(a)] += a
        audio[second:second + len(b)] += b
        yield pack(f"two_events/{name_a}/{name_b}", "two_events", audio,
                   [name_a, name_b], event_starts_seconds=[first / sr, second / sr],
                   interpretation="Either true label is correct; not a two-event recall test")

    for env_name, env in backgrounds:
        for j in range(args.negative_windows):
            start = int(rng.integers(0, len(env) - n + 1))
            bg = env[start:start + n]
            yield pack(f"background/{env_name}/{j}", "background", bg,
                       environment=env_name, background_start_seconds=start / sr)
    for kind in ("white", "pink"):
        for level in (0.003, 0.03, 0.12):
            noise = scaled(colored_noise(rng, n, sr, kind), level)
            yield pack(f"noise/{kind}/{level:g}", "noise", noise,
                       noise_type=kind, requested_rms=level)
    for j in range(4):
        duration = (0.04, 0.08, 0.15, 0.25)[j]
        start = int(rng.integers(0, n - int(duration * sr)))
        audio = burst(rng, n, sr, start, duration, 0.10)
        yield pack(f"synthetic_burst/{j}", "synthetic_burst", audio,
                   synthetic=True, burst_duration_seconds=duration)
    for j in range(4):
        audio = np.zeros(n, np.float32)
        pos = int(rng.integers(1, n - 64))
        width = (1, 4, 16, 64)[j]
        audio[pos:pos + width] = (0.2 * rng.choice([-1.0, 1.0], width))
        yield pack(f"impulse/{j}", "impulse", audio, impulse_samples=width)
    for name, target in templates:
        for frames in (1, 2):
            count = original.N_FFT + (frames - 1) * original.HOP
            center = int(np.argmax(np.abs(target)))
            a = max(0, min(center - count // 2, len(target) - count))
            segment = target[a:a + count]
            audio = np.zeros(n, np.float32)
            start = int(rng.integers(0, n - len(segment) + 1))
            audio[start:start + len(segment)] = segment
            yield pack(f"truncated/{name}/{frames}", "truncated", audio,
                       source_template=name, retained_analysis_frames=frames,
                       fragment_duration_seconds=len(segment) / sr)
    for j, level in enumerate((1e-6, 1e-8, 1e-10)):
        audio = scaled(colored_noise(rng, n, sr, "pink"), level)
        yield pack(f"near_silence/{j}", "near_silence", audio, requested_rms=level)
    yield pack("silence/zero", "silence", np.zeros(n, np.float32))


def evaluate(module, db, audio, expected, args):
    begin = time.perf_counter()
    try:
        result = module.recognize_audio(audio, module.TARGET_SR, db, return_all=True)
        elapsed = (time.perf_counter() - begin) * 1000.0
        score, margin = float(result["score"]), float(result["margin"])
        best = result["best"]
        accepted = bool(math.isfinite(score) and math.isfinite(margin)
                        and score >= args.score_threshold
                        and margin >= args.margin_threshold)
        if expected:
            outcome = "correct" if accepted and best in expected else (
                "wrong_label" if accepted else "rejected")
        else:
            outcome = "false_positive" if accepted else "true_negative"
        record = {"best": best, "score": score if math.isfinite(score) else None,
                  "margin": margin if math.isfinite(margin) else None,
                  "second": float(result["second"]) if "second" in result else None,
                  "accepted": accepted, "outcome": outcome, "latency_ms": elapsed}
        if "offset_frames" in result:
            record["offset_frames"] = int(result["offset_frames"])
        return record
    except Exception as exc:
        return {"accepted": False, "outcome": "error", "error": repr(exc),
                "latency_ms": (time.perf_counter() - begin) * 1000.0}


def summary(records, version):
    all_counts = Counter()
    by_kind = defaultdict(Counter)
    by_snr = defaultdict(Counter)
    latency = []
    for row in records:
        value = row[version]
        all_counts[value["outcome"]] += 1
        by_kind[row["kind"]][value["outcome"]] += 1
        if "requested_environment_snr_db" in row:
            key = f"{row['kind']}/{row['requested_environment_snr_db']:g}dB"
            by_snr[key][value["outcome"]] += 1
        latency.append(value["latency_ms"])
    return {"counts": dict(all_counts),
            "by_kind": {k: dict(v) for k, v in sorted(by_kind.items())},
            "by_snr": {k: dict(v) for k, v in sorted(by_snr.items())},
            "latency_ms": {"p50": float(np.percentile(latency, 50)),
                           "p95": float(np.percentile(latency, 95)),
                           "max": max(latency)} if latency else {}}



def load_matcher(name, directory, recognizer):
    previous = sys.modules.get("audio_recognizer")
    sys.modules["audio_recognizer"] = recognizer
    try:
        return load_module(name, directory / "matcher.py")
    finally:
        if previous is None:
            sys.modules.pop("audio_recognizer", None)
        else:
            sys.modules["audio_recognizer"] = previous


def stream_cases(original, original_dir, args):
    rng = np.random.default_rng(args.seed + 104729)
    sr, n = original.TARGET_SR, int(4.0 * original.TARGET_SR)
    templates = [(p.name, original.load_wav(str(p))[0])
                 for p in sorted(original_dir.glob("*.wav"))]
    backgrounds = [(p.name, original.load_wav(str(p))[0])
                   for p in sorted((original_dir / "env").glob("*.wav"))]
    for i, (name, raw) in enumerate(templates):
        env_name, env = backgrounds[i % len(backgrounds)]
        start = int(rng.integers(0, len(env) - n + 1))
        bg = np.array(env[start:start + n], copy=True)
        target = scaled(raw, args.target_rms)
        onset = int(rng.integers(int(0.5 * sr), n - len(target) - int(0.5 * sr)))
        gain = rms(target) / (10.0 ** (args.stream_snr / 20.0)) / max(
            rms(bg[onset:onset + len(target)]), 1e-12)
        noise = bg * gain
        transient = burst(rng, n, sr, onset + len(target) // 3, 0.12,
                          args.target_rms * 1.6)
        for kind in ("stable", "burst"):
            audio = noise.copy() if kind == "stable" else noise + transient
            audio[onset:onset + len(target)] += target
            yield {"id": f"stream/{kind}/{name}/{env_name}", "kind": kind,
                   "expected": [name], "environment": env_name,
                   "target_start_seconds": onset / sr,
                   "target_end_seconds": (onset + len(target)) / sr,
                   "environment_snr_db": args.stream_snr}, audio
    for env_name, env in backgrounds:
        start = int(rng.integers(0, len(env) - n + 1))
        yield {"id": "stream/background/" + env_name, "kind": "background",
               "expected": [], "environment": env_name}, env[start:start + n]


def evaluate_stream(matcher, clock, audio, metadata, sr):
    # Preserve real cooldown behavior with a simulated increasing clock. The
    # positive epoch avoids the initial "last=0" cooldown blocking the first event.
    matcher._last_match = {}
    if hasattr(matcher, "reset_diagnostics"):
        matcher.reset_diagnostics()
    detections, durations, errors = [], [], []
    first = None
    n = len(audio)
    for step in range(1, int(math.ceil(n / sr / 0.25)) + 1):
        end = min(n, int(round(step * 0.25 * sr)))
        if end < sr * 0.5:
            continue
        window = audio[max(0, end - int(2.0 * sr)):end]
        at = end / sr
        clock["now"] = 1000.0 + at
        begin = time.perf_counter()
        try:
            result = matcher.match(window, sr)
        except Exception as exc:
            errors.append({"at_seconds": at, "error": repr(exc)})
            result = None
        durations.append((time.perf_counter() - begin) * 1000.0)
        if result:
            label = result.get("file", result.get("best"))
            expected_now = bool(metadata["expected"] and
                                at >= metadata["target_start_seconds"])
            correct = expected_now and label in metadata["expected"]
            if correct and first is None:
                first = at
            detections.append({"at_seconds": at, "file": label,
                               "score": float(result["score"]),
                               "margin": float(result["margin"]),
                               "correct": bool(correct)})
    record = {"detected_expected": first is not None,
              "first_correct_at_seconds": first,
              "wrong_detections": sum(not x["correct"] for x in detections),
              "detections": detections, "errors": errors,
              "calls": len(durations),
              "latency_ms": {"p50": float(np.percentile(durations, 50)),
                             "p95": float(np.percentile(durations, 95)),
                             "max": max(durations)}}
    if first is not None:
        record["latency_from_onset_ms"] = 1000.0 * (first - metadata["target_start_seconds"])
        record["latency_from_end_ms"] = 1000.0 * (first - metadata["target_end_seconds"])
    return record


def summarize_streams(records, version):
    positives = [r for r in records if r["expected"]]
    negatives = [r for r in records if not r["expected"]]
    end_latencies = [r[version]["latency_from_end_ms"] for r in positives
                     if r[version]["detected_expected"]]
    return {"positive_streams": len(positives),
            "correctly_detected_streams": sum(r[version]["detected_expected"] for r in positives),
            "missed_streams": sum(not r[version]["detected_expected"] for r in positives),
            "negative_streams": len(negatives),
            "false_positive_negative_streams": sum(r[version]["wrong_detections"] > 0 for r in negatives),
            "wrong_detections_all_streams": sum(r[version]["wrong_detections"] for r in records),
            "errors": sum(len(r[version]["errors"]) for r in records),
            "end_latency_ms": {"p50": float(np.percentile(end_latencies, 50)),
                               "p95": float(np.percentile(end_latencies, 95))} if end_latencies else {}}


def parse_args():
    fixed = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--original-dir", type=Path,
                    default=fixed.parent / "source" / "ArenaAudioDetector")
    ap.add_argument("--fixed-dir", type=Path, default=fixed)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=20261220)
    ap.add_argument("--snrs", default="18,6,0")
    ap.add_argument("--positive-kinds", default="stable,burst")
    ap.add_argument("--window-seconds", type=float, default=2.0)
    ap.add_argument("--target-rms", type=float, default=0.035)
    ap.add_argument("--negative-windows", type=int, default=4)
    ap.add_argument("--score-threshold", type=float, default=0.40)
    ap.add_argument("--margin-threshold", type=float, default=0.20)
    ap.add_argument("--skip-streaming", action="store_true",
                    help="Skip actual AudioMatcher 250ms chunked-flow checks")
    ap.add_argument("--stream-snr", type=float, default=6.0)
    ap.add_argument("--limit", type=int, default=0,
                    help="Optional smoke-test case limit; zero runs the full benchmark")
    args = ap.parse_args()
    args.snrs = [float(v) for v in args.snrs.split(",")]
    args.positive_kinds = [v.strip() for v in args.positive_kinds.split(",")]
    if not set(args.positive_kinds) <= {"stable", "burst"}:
        ap.error("positive-kinds must contain stable and/or burst")
    if args.negative_windows < 1 or args.target_rms <= 0 or args.window_seconds <= 0:
        ap.error("negative-windows, target-rms and window-seconds must be positive")
    return args


def main():
    args = parse_args()
    original = load_module("benchmark_original_recognizer", args.original_dir / "audio_recognizer.py")
    fixed = load_module("benchmark_fixed_recognizer", args.fixed_dir / "audio_recognizer.py")
    modules = {"original": original, "fixed": fixed}
    dbs = {name: module.FingerprintDB(str(args.original_dir if name == "original" else args.fixed_dir))
           for name, module in modules.items()}
    warm, _ = original.load_wav(str(sorted(args.original_dir.glob("*.wav"))[0]))
    for name, module in modules.items():
        module.recognize_audio(warm, module.TARGET_SR, dbs[name], return_all=True)
    report = {"schema_version": 1, "complete": False,
              "seed": args.seed, "config": {k: str(v) if isinstance(v, Path) else v
                                             for k, v in vars(args).items()},
              "environment": {"python": platform.python_version(), "numpy": np.__version__,
                              "platform": platform.platform(), "blas_threads": 1},
              "interpretation": [
                  "Offline synthetic mixtures, not recordings of actual combat or a specific map.",
                  "SNR uses target-duration signal/background RMS, excluding surrounding silence.",
                  "Synthetic burst positives add transient noise after steady-environment SNR scaling.",
                  "Acceptance requires both score and margin; rank-only matches do not count.",
                  "Two-event cases accept either true label; they do not measure streaming two-event recall.",
                  "Latency includes the entire recognizer search; excludes database construction and warmup.",
                  "No microphone capture, system audio capture, playback, or audio files are produced.",
              ], "cases": [], "streaming_cases": []}
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def save():
        report["summary"] = {name: summary(report["cases"], name) for name in modules}
        report["streaming_summary"] = {name: summarize_streams(report["streaming_cases"], name)
                                       for name in modules}
        temporary = args.output.with_name(args.output.name + ".tmp")
        temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2,
                                        allow_nan=False), encoding="utf-8")
        temporary.replace(args.output)

    started = time.perf_counter()
    for index, (metadata, audio) in enumerate(case_stream(original, args.original_dir, args)):
        if args.limit and index >= args.limit:
            break
        row = dict(metadata)
        for name, module in modules.items():
            row[name] = evaluate(module, dbs[name], audio, metadata["expected"], args)
        report["cases"].append(row)
        if (index + 1) % 25 == 0:
            report["elapsed_seconds"] = time.perf_counter() - started
            save()
            print(f"Completed {index + 1} cases in {report['elapsed_seconds']:.1f}s", flush=True)
    if not args.skip_streaming and not args.limit:
        # Each matcher binds imports to its corresponding recognizer. Use a
        # private clock namespace, never modify the shared Python time module.
        matcher_modules, matchers, clocks = {}, {}, {}
        for name, module in modules.items():
            directory = args.original_dir if name == "original" else args.fixed_dir
            mm = load_matcher("benchmark_" + name + "_matcher", directory, module)
            clock = {"now": 1000.0}
            mm.time = SimpleNamespace(time=lambda c=clock: c["now"],
                                      monotonic=lambda c=clock: c["now"],
                                      perf_counter=time.perf_counter)
            matcher_modules[name], clocks[name] = mm, clock
            matchers[name] = mm.AudioMatcher(str(directory),
                                             score_threshold=args.score_threshold,
                                             margin_threshold=args.margin_threshold,
                                             cooldown=2.0)
        report["streaming_interpretation"] = [
            "4-second streams, 250ms chunk boundaries, most recent 2 seconds passed to AudioMatcher.match.",
            "Real score/margin acceptance and 2-second per-label cooldown; simulated monotonic clock.",
            "No GUI RMS gate, capture, device routing, anti-noise guard or overlay is exercised here.",
            "Detection delay is reported from both onset and end; negative end delay is early recognition.",
        ]
        for index, (metadata, audio) in enumerate(stream_cases(original, args.original_dir, args)):
            row = dict(metadata)
            for name in modules:
                row[name] = evaluate_stream(matchers[name], clocks[name], audio,
                                             metadata, modules[name].TARGET_SR)
            report["streaming_cases"].append(row)
            if (index + 1) % 5 == 0:
                report["elapsed_seconds"] = time.perf_counter() - started
                save()
                print(f"Completed {index + 1} streaming cases", flush=True)
    report["complete"] = True
    report["limited_run"] = bool(args.limit)
    report["elapsed_seconds"] = time.perf_counter() - started
    save()
    print(json.dumps({"output": str(args.output), "cases": len(report["cases"]),
                      "elapsed_seconds": report["elapsed_seconds"],
                      "summary": report["summary"],
                      "streaming_summary": report["streaming_summary"]}, ensure_ascii=False), flush=True)
    return 1 if (any(row[v]["outcome"] == "error" for row in report["cases"] for v in modules)
                 or any(row[v]["errors"] for row in report["streaming_cases"] for v in modules)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
