"""Run isolated test windows with a private marker, never the user's detector."""
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from arena_audio_detector import single_instance as instance


CHILD = """
import os, sys, tkinter as tk, time
from arena_audio_detector import single_instance as instance
instance.WINDOW_MARKER = sys.argv[1]
root = tk.Tk()
root.withdraw()
root.protocol('WM_DELETE_WINDOW', root.destroy)
instance.mark_main_window(root)
if sys.argv[2] == 'visible':
    root.deiconify()
root.after(8000, root.destroy)
print(os.getpid(), flush=True)
if sys.argv[2] == 'stuck':
    time.sleep(5)
root.mainloop()
"""


@unittest.skipUnless(sys.platform == "win32", "Windows GUI process lifecycle")
class ReplaceInstanceTests(unittest.TestCase):
    def test_only_previous_detector_is_closed(self):
        marker = f"DetectorTest.{os.getpid()}"
        with patch.object(instance, "WINDOW_MARKER", marker), \
                patch.object(instance, "STARTUP_MUTEX", marker), \
                patch.object(instance, "CLOSE_TIMEOUT_MS", 1000):
            for mode in ("visible", "hidden", "stuck"):
                with self.subTest(mode=mode), subprocess.Popen(
                        [sys.executable, "-c", CHILD, marker, mode],
                        stdout=subprocess.PIPE, text=True) as child:
                    pid = int(child.stdout.readline())
                    self.assertIn(pid, instance._windows())
                    with instance.replace_previous():
                        self.assertEqual(child.wait(timeout=2), 1 if mode == "stuck" else 0)
