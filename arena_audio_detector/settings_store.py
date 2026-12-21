"""Remember the device, listening shortcut and agreement."""
import json
from pathlib import Path

from arena_audio_detector.app_paths import user_settings_path
from arena_audio_detector.hotkey import DEFAULT_SHORTCUT, valid_shortcut


class SettingsStore:
    def __init__(self, path=None):
        self.path = Path(path or user_settings_path())
        self.data = {"selected_source": None, "license_agreed": False, "shortcut": DEFAULT_SHORTCUT}
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                self.data["license_agreed"] = saved.get("license_agreed") is True
                if valid_shortcut(saved.get("shortcut")):
                    self.data["shortcut"] = tuple(saved["shortcut"])
                if isinstance(saved.get("selected_source"), dict):
                    self.data["selected_source"] = saved["selected_source"]
        except (OSError, ValueError):
            pass

    def get(self, key):
        return self.data[key]

    def update(self, **changes):
        self.data.update(changes)
        try:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as error:
            print(error)
