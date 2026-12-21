"""Offline template recognition for the packaged application."""
from pathlib import Path

from arena_audio_detector.app_paths import resource_path
from arena_audio_detector.audio_io import load_wav
from arena_audio_detector.merchant_matcher import MerchantMatcher


def run(report):
    matcher = MerchantMatcher(resource_path("merchant_templates"))
    failed = []
    for template in matcher.templates:
        audio, sr = load_wav(str(matcher.directory / template["reference"]))
        result = matcher.match(audio, sr)
        if not result or result["sound_id"] != template["sound_id"]:
            failed.append(template["reference"])
    Path(report).write_text(f"Templates: {len(matcher.templates)}\nFailed: {failed}\n", encoding="utf-8")
    return not failed
