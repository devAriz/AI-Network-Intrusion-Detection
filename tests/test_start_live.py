"""start_live_demo.cmd: only the parts that are safe to test without starting anything."""

import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "start_live_demo.cmd"


@unittest.skipUnless(SCRIPT.exists(), "needs start_live_demo.cmd")
class StartLiveTests(unittest.TestCase):
    def test_an_unknown_option_is_explained_and_starts_nothing(self):
        done = subprocess.run(["cmd", "/c", str(SCRIPT), "wifi2"], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual(done.returncode, 1)
        self.assertIn('I do not know the option "wifi2"', done.stdout)
        self.assertNotIn("starting", done.stdout)

    def test_it_never_connects_to_the_practice_server(self):
        # A connection to port 8901 would be written down as the start of a guessing run.
        code = [line for line in SCRIPT.read_text(encoding="ascii").splitlines()
                if not line.startswith(("rem", "echo"))]
        self.assertFalse([line for line in code if "8901" in line or "curl" in line or "socket" in line])

    def test_windows_line_endings(self):
        # Labels such as :wait are not always found in a .cmd file with Unix line endings.
        data = SCRIPT.read_bytes()
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))


if __name__ == "__main__":
    unittest.main()
