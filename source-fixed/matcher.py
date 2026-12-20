# -*- coding: utf-8 -*-
"""Threshold, ambiguity and cooldown checks for the audio fingerprint matcher.

The GUI sensitivity control is an input loudness gate, not a replacement for
these confidence checks. last_diagnostic contains only numeric/text metadata;
no captured audio is retained by this class.
"""
import math
from pathlib import Path
import time
import numpy as np

from audio_recognizer import FingerprintDB, recognize_audio, _resample_linear, TARGET_SR


class AudioMatcher:
    def __init__(self, template_dir, score_threshold=0.40,
                 margin_threshold=0.20, cooldown=2.0, clock=None):
        self.db = FingerprintDB(template_dir)
        self.score_threshold = float(score_threshold)
        self.margin_threshold = float(margin_threshold)
        self.cooldown = float(cooldown)
        self._clock = clock or time.monotonic
        self._last_match = {}
        self.last_diagnostic = {"status": "idle", "reason": "idle"}
        self.public = None
        public_dir = Path(template_dir) / "merchant_templates"
        if (public_dir / "manifest.json").is_file():
            from merchant_matcher import MerchantMatcher
            self.public = MerchantMatcher(public_dir)

    @staticmethod
    def _cooldown_key(name):
        # Both upstream necklace variants describe the same possible items.
        return "g1_03.wav" if name == "g1_04.wav" else name

    def match_public(self, audio, sr):
        """Supplementary public pickup/drop bank, sharing upstream cooldown."""
        if self.public is None:
            return None
        result = self.public.match(audio, sr)
        if result is None:
            return None
        now = self._clock()
        key = self._cooldown_key(result["file"])
        previous = self._last_match.get(key)
        if previous is not None and now - previous < self.cooldown:
            return None
        self._last_match[key] = now
        self.last_diagnostic = dict(result, status="accepted", reason="accepted",
                                    engine="public-templates")
        return result

    def match(self, audio, sr):
        """Return dict(file, score, margin) on a confident new match, else None."""
        started = time.perf_counter()
        diagnostic = {
            "status": "rejected", "reason": "too_short", "file": None,
            "score": None, "second": None, "margin": None,
            "score_threshold": self.score_threshold,
            "margin_threshold": self.margin_threshold,
        }

        def finish(reason, result=None):
            diagnostic["reason"] = reason
            diagnostic["status"] = "accepted" if result is not None else (
                "error" if reason == "error" else "rejected")
            diagnostic["elapsed_ms"] = (time.perf_counter() - started) * 1000.0
            self.last_diagnostic = diagnostic
            return result

        y = np.asarray(audio, dtype=np.float32)
        if y.ndim > 1:
            y = y.mean(axis=1)
        if len(y) < 1024:
            return finish("too_short")
        if not np.all(np.isfinite(y)) or not math.isfinite(float(sr)) or sr <= 0:
            return finish("invalid_audio")
        if float(np.max(np.abs(y))) < 1e-7:
            return finish("silence")
        if sr != TARGET_SR:
            y = _resample_linear(y.astype(np.float64), sr, TARGET_SR).astype(np.float32)

        try:
            result = recognize_audio(y, TARGET_SR, self.db, return_all=True)
        except Exception as exc:
            diagnostic["error"] = type(exc).__name__
            return finish("error")
        name, score, second, margin = (result["best"], result["score"],
                                       result["second"], result["margin"])
        diagnostic.update(file=name, score=score, second=second, margin=margin,
                          offset_frames=result.get("offset_frames"))
        if not all(math.isfinite(v) for v in (score, second, margin)):
            return finish("invalid_score")
        if score < self.score_threshold:
            return finish("low_score")
        if margin < self.margin_threshold:
            return finish("ambiguous")

        now = self._clock()
        key = self._cooldown_key(name)
        last = self._last_match.get(key)
        if last is not None and now - last < self.cooldown:
            return finish("cooldown")
        self._last_match[key] = now
        return finish("accepted", {"file": name, "score": score, "margin": margin})

    @property
    def template_count(self):
        return len(self.db.names) + (len(self.public.templates) if self.public else 0)
