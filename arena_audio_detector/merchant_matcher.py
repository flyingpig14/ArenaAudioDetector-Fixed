"""Matching of public merchant pickup/drop references.

This bank uses whole-reference normalized waveform correlation. Scores describe similarity to
these public clips, not validated accuracy in a live game. Pickup and drop
variants compete by item group, never against each other.
"""
import json
from pathlib import Path
import numpy as np
from arena_audio_detector.audio_io import load_wav
from arena_audio_detector.merchant_odds import NON_RED_SOUNDS

MATCH_SR = 12000
SCORE_THRESHOLD = 0.62
MARGIN_THRESHOLD = 0.15


def _prepare(audio, sample_rate):
    """Remove low-frequency rumble and resample on a fixed-rate time grid.

    A fixed time grid (rather than endpoint-to-endpoint stretching) preserves
    alignment when the same sound occurs at different offsets in a window.
    The band-pass also suppresses frequencies that would alias at MATCH_SR.
    """
    y = np.asarray(audio, dtype=np.float64)
    if y.ndim == 2:
        y = y.mean(axis=1)
    sample_rate = float(sample_rate)
    upper = min(4200.0, sample_rate * .45)
    lower = min(250.0, upper * .25)
    axis = np.arange(81, dtype=np.float64) - 40
    kernel = (2 * upper / sample_rate * np.sinc(2 * upper / sample_rate * axis)
              - 2 * lower / sample_rate * np.sinc(2 * lower / sample_rate * axis))
    window = np.hanning(81)
    kernel *= window
    # A short windowed-sinc kernel leaks DC; explicitly remove its DC gain
    # so steady low-frequency ambience cannot dominate the denominator.
    kernel -= kernel.sum() * window / window.sum()
    y = np.convolve(y, kernel, mode="same")
    count = int(len(y) * MATCH_SR / sample_rate)
    return np.interp(np.arange(count) * sample_rate / MATCH_SR,
                     np.arange(len(y)), y)


def _trim_reference(y):
    # Remove only near-silent margins. Match the entire remaining reference;
    # accepting a few matching samples would create arbitrary false matches.
    frame = MATCH_SR // 100
    energy = np.convolve(y * y, np.ones(frame) / frame, mode="same")
    active = np.flatnonzero(energy > energy.max() * .001)
    if not len(active):
        raise ValueError("Silent public reference")
    start, stop = max(0, active[0] - frame), min(len(y), active[-1] + frame + 1)
    return y[start:stop]


class MerchantMatcher:
    def __init__(self, directory, *, non_red=False):
        self.directory = Path(directory)
        manifest = json.loads((self.directory / "manifest.json").read_text(encoding="utf-8"))
        self.templates = []
        self._fft_cache = {}
        self.last_diagnostic = {"status": "idle", "reason": "idle"}
        for item in manifest["templates"]:
            if (item["group"] in NON_RED_SOUNDS) != non_red:
                continue
            path = self.directory / item["file"]
            y, sr = load_wav(str(path), target_sr=48000)
            y = _trim_reference(_prepare(y, sr))
            if len(y) < int(.08 * MATCH_SR):
                raise ValueError("Public reference is too short: " + path.name)
            self.templates.append({"sound_id": item["group"], "reference": item["file"],
                                   "audio": y, "energy": float(np.dot(y, y))})
        if not self.templates:
            raise ValueError("Empty public reference bank")
        self._max_length = max(len(t["audio"]) for t in self.templates)

    def match(self, audio, sr):
        self.last_diagnostic = {"status": "rejected", "reason": "invalid_audio"}
        try:
            y = np.asarray(audio, dtype=np.float64)
            sample_rate = float(sr)
        except (TypeError, ValueError):
            return None
        if (y.ndim not in (1, 2) or len(y) < 128 or
                not np.isfinite(sample_rate) or sample_rate < 8000 or
                not np.all(np.isfinite(y))):
            return None
        # Only the application's recent rolling window is relevant.
        y = y[-int(sample_rate * 2.5):]
        if not y.size or np.max(np.abs(y)) < 1e-7:
            self.last_diagnostic["reason"] = "silence"
            return None
        q = _prepare(y, sample_rate)
        fft_length = 1 << (len(q) + self._max_length - 1).bit_length()
        if fft_length not in self._fft_cache:
            if len(self._fft_cache) >= 3:
                self._fft_cache.pop(next(iter(self._fft_cache)))
            self._fft_cache[fft_length] = [np.fft.rfft(t["audio"][::-1], fft_length)
                                           for t in self.templates]
        query_fft = np.fft.rfft(q, fft_length)
        cumulative_energy = np.r_[0.0, np.cumsum(q * q)]
        groups = {}
        for template, template_fft in zip(self.templates, self._fft_cache[fft_length]):
            length = len(template["audio"])
            if len(q) < length:
                continue
            numerator = np.fft.irfft(query_fft * template_fft, fft_length)[length - 1:len(q)]
            query_energy = cumulative_energy[length:] - cumulative_energy[:-length]
            denominator = np.sqrt(np.maximum(query_energy * template["energy"], 1e-30))
            correlations = numerator / denominator
            correlations[query_energy < length * 1e-14] = 0.0
            index = int(np.argmax(correlations))
            score = float(np.clip(correlations[index], -1.0, 1.0))
            # A loud click can dominate total energy. Require matching detail
            # in separated 20ms blocks as well as a whole-reference score.
            # This prevents a copied 4ms transient from standing in for a sound.
            if score >= SCORE_THRESHOLD:
                block = MATCH_SR // 50
                blocks = length // block
                reference_blocks = template["audio"][:blocks * block].reshape(blocks, block)
                query_blocks = q[index:index + blocks * block].reshape(blocks, block)
                reference_energy = np.sum(reference_blocks ** 2, axis=1)
                query_block_energy = np.sum(query_blocks ** 2, axis=1)
                detail_score = np.sum(reference_blocks * query_blocks, axis=1) / np.sqrt(
                    np.maximum(reference_energy * query_block_energy, 1e-30))
                corroborated = np.flatnonzero((detail_score >= .35) &
                    (reference_energy > reference_energy.max() * .001))
                if len(corroborated) < 2 or corroborated[-1] - corroborated[0] < 2:
                    score = 0.0
            result_key = template["sound_id"]
            previous = groups.get(result_key)
            if previous is None or score > previous["score"]:
                groups[result_key] = {"sound_id": result_key, "score": score,
                                      "reference": template["reference"],
                                      "offset_seconds": index / MATCH_SR}
        ranked = sorted(groups.values(), key=lambda result: -result["score"])
        if not ranked:
            self.last_diagnostic["reason"] = "too_short"
            return None
        best = ranked[0]
        second = ranked[1]["score"] if len(ranked) > 1 else 0.0
        margin = best["score"] - second
        reason = ("low_score" if best["score"] < SCORE_THRESHOLD else
                  "ambiguous" if margin < MARGIN_THRESHOLD else "accepted")
        self.last_diagnostic = dict(best, second=second, margin=margin,
                                    score_threshold=SCORE_THRESHOLD,
                                    margin_threshold=MARGIN_THRESHOLD,
                                    reason=reason,
                                    status="accepted" if reason == "accepted" else "rejected")
        if reason != "accepted":
            return None
        return dict(best, margin=margin)
