"""Local preferences for capture, shortcuts and display."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path

from arena_audio_detector.app_paths import user_settings_path
from arena_audio_detector.hotkey import DEFAULT_SHORTCUT, valid_shortcut
from arena_audio_detector.items_data import DEFAULT_RARITIES, RARITIES

MIN_SCALE = 70
MAX_SCALE = 160


@dataclass(frozen=True)
class OverlayOptions:
    position: tuple[int, int] | None = None
    scale: int = 100
    rarities: tuple[str, ...] = DEFAULT_RARITIES

    @classmethod
    def load(cls, saved):
        if not isinstance(saved, dict):
            return cls()
        position = saved.get("position")
        if not (isinstance(position, list) and len(position) == 2 and
                all(type(v) is int for v in position)):
            position = None
        scale = saved.get("scale")
        if type(scale) is not int or not MIN_SCALE <= scale <= MAX_SCALE:
            scale = 100
        colors = saved.get("rarities")
        selected = tuple(c for c in RARITIES if c in colors) if isinstance(colors, list) else ()
        return cls(tuple(position) if position else None, scale, selected or DEFAULT_RARITIES)


class SettingsStore:
    def __init__(self, path=None):
        self.path = Path(path or user_settings_path())
        self.data = {"selected_source": None, "license_agreed": False,
                     "shortcut": DEFAULT_SHORTCUT, "overlay": OverlayOptions()}
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                self.data["license_agreed"] = saved.get("license_agreed") is True
                if valid_shortcut(saved.get("shortcut")):
                    self.data["shortcut"] = tuple(saved["shortcut"])
                if isinstance(saved.get("selected_source"), dict):
                    self.data["selected_source"] = saved["selected_source"]
                self.data["overlay"] = OverlayOptions.load(saved.get("overlay"))
        except (OSError, ValueError):
            pass

    def get(self, key):
        return self.data[key]

    def update(self, **changes):
        data = self.data | changes
        try:
            with self.path.with_suffix(".tmp").open("w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2, default=asdict)
            self.path.with_suffix(".tmp").replace(self.path)
        except OSError as error:
            print(error)
            return False
        self.data = data
        return True
