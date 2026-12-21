"""Exercise registration and rebinding without intercepting keyboard input."""
import queue
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena_audio_detector.hotkey import DEFAULT_SHORTCUT, HOT_ID, ListenHotkey, format_shortcut, valid_shortcut
from arena_audio_detector.settings_store import SettingsStore


class ListenHotkeyTests(unittest.TestCase):
    def setUp(self):
        self.events = queue.Queue()
        dll = patch("ctypes.windll", create=True)
        self.api = dll.start().user32
        self.addCleanup(dll.stop)
        self.api.PeekMessageW.return_value = False
        self.hotkey = ListenHotkey(self.events)

    def start(self):
        self.hotkey.start(DEFAULT_SHORTCUT)
        self.addCleanup(self.hotkey.stop)
        return self.events.get(timeout=1)

    def test_default_alt_grave_toggles_and_unregisters(self):
        def deliver(message, *_):
            message._obj.wParam = HOT_ID
            self.hotkey.stopped.set()
            return True
        self.api.PeekMessageW.side_effect = deliver
        self.assertEqual(self.start(), ("hotkey", DEFAULT_SHORTCUT, DEFAULT_SHORTCUT))
        self.assertEqual(self.events.get(timeout=1), ("toggle",))
        self.hotkey.stop()
        self.api.RegisterHotKey.assert_called_once_with(None, HOT_ID, 0x4001, 0xC0)
        self.api.UnregisterHotKey.assert_called_once_with(None, HOT_ID)

    def test_conflict_keeps_active_key_and_retry_replaces_it(self):
        self.api.RegisterHotKey.side_effect = [True, False, True]
        self.start()
        self.hotkey.changes.put((2, 65))
        self.assertEqual(self.events.get(timeout=1), ("hotkey", (2, 65), DEFAULT_SHORTCUT))
        self.api.UnregisterHotKey.assert_not_called()
        self.hotkey.changes.put((0, 119))
        self.assertEqual(self.events.get(timeout=1), ("hotkey", (0, 119), (0, 119)))
        self.api.UnregisterHotKey.assert_called_once_with(None, HOT_ID)
        self.api.RegisterHotKey.assert_called_with(None, HOT_ID+1, 0x4000, 119)

    @patch("arena_audio_detector.hotkey.RETRY_SECONDS", 0.05)
    def test_startup_conflict_recovers_when_previous_instance_exits(self):
        self.api.RegisterHotKey.side_effect = [False, False, True]
        self.assertEqual(self.start(), ("hotkey", DEFAULT_SHORTCUT, None))
        self.assertEqual(self.events.get(timeout=1), ("hotkey", DEFAULT_SHORTCUT, DEFAULT_SHORTCUT))

    def test_startup_conflict_can_be_repaired(self):
        self.api.RegisterHotKey.side_effect = [False, True]
        self.assertEqual(self.start(), ("hotkey", DEFAULT_SHORTCUT, None))
        self.hotkey.changes.put((3, 75))
        self.assertEqual(self.events.get(timeout=1), ("hotkey", (3, 75), (3, 75)))

    def test_saved_shortcut_is_restored_without_allowing_plain_letters(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            SettingsStore(path).update(shortcut=(3, 75))
            self.assertEqual(format_shortcut(SettingsStore(path).get('shortcut')), 'Ctrl + Alt + K')
            self.assertFalse(valid_shortcut((0, 75)))
            self.assertEqual(format_shortcut(DEFAULT_SHORTCUT), 'Alt + ~')
