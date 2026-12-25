"""The test attacks stay on our own network, inside fixed limits, against our own server."""

import contextlib
import io
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import live_test_attacks as attacks


def run(*arguments):
    """Run the command line and return what it printed. SystemExit is passed on."""
    out = io.StringIO()
    with mock.patch("sys.argv", ["live_test_attacks.py", *arguments]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        attacks.main()
    return out.getvalue()


class SafetyTests(unittest.TestCase):
    def test_only_private_addresses_are_ours(self):
        for address in ("192.168.43.10", "10.1.2.3", "172.20.10.2", "127.0.0.1"):
            self.assertTrue(attacks.is_ours(address), address)
        for address in ("8.8.8.8", "172.32.0.1", "192.169.0.1", "example.com", "::1", ""):
            self.assertFalse(attacks.is_ours(address), address)

    def test_bad_targets_and_settings_are_refused_before_anything_is_sent(self):
        with mock.patch("socket.create_connection") as connect:
            for command in (["flood", "--target", "8.8.8.8"],
                            ["scan", "--target", "example.com"],
                            ["flood", "--target", "127.0.0.1", "--rate", "151"],
                            ["flood", "--target", "127.0.0.1", "--seconds", "61"],
                            ["scan", "--target", "127.0.0.1", "--ports", "0"],
                            ["guess", "--target", "127.0.0.1", "--guessers", "16"]):
                with self.subTest(command), self.assertRaises(SystemExit):
                    run(*command)
            connect.assert_not_called()

    def test_starting_values_are_inside_the_limits(self):
        for options in attacks.LIMITS.values():
            for start, highest in options.values():
                self.assertLessEqual(start, highest)

    def test_without_the_practice_server_nothing_is_sent(self):
        with socket.create_server(("127.0.0.1", 0)) as other:   # some other program
            def answer():
                for _ in range(2):
                    link, _ = other.accept()
                    with link:
                        link.sendall(b"220 A real server\r\n")
                        received.append(link.recv(200))
            received = []
            thread = threading.Thread(target=answer, daemon=True)
            thread.start()
            port = other.getsockname()[1]
            with mock.patch.multiple(attacks, WEB_PORT=port, LOGIN_PORT=port):
                for command in (["flood"], ["guess", "--guessers", "1", "--seconds", "1"]):
                    with self.assertRaisesRegex(SystemExit, "did not answer"):
                        run(command[0], "--target", "127.0.0.1", *command[1:])
            thread.join(5)
        self.assertTrue(received[0].startswith(b"START flood"))   # only the question
        self.assertEqual(received[1], b"")                        # no user name or password


class PracticeServerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.runs = Path(folder.name) / "new" / "runs.csv"
        ports = {}
        for name, handler in (("WEB_PORT", attacks.WebHandler), ("LOGIN_PORT", attacks.LoginHandler)):
            server = attacks.PracticeServer(("127.0.0.1", 0), handler)
            threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            ports[name] = server.server_address[1]
        real_note = attacks.save_note
        for patch in (mock.patch.multiple(attacks, WRONG_PASSWORD_SECONDS=0.01, **ports,
                                          save_note=lambda *a: real_note(*a, path=self.runs)),
                      mock.patch.object(attacks.LoginHandler, "last_login", -1e9)):
            patch.start()
            self.addCleanup(patch.stop)

    def events(self):
        lines = self.runs.read_text(encoding="utf-8").splitlines()[1:]
        return [line.split(",")[1:] for line in lines]

    def test_flood_is_answered_and_its_start_and_end_are_noted(self):
        text = run("flood", "--target", "127.0.0.1", "--rate", "20", "--seconds", "1")
        self.assertIn("20 of 20 page visits answered", text)
        self.assertEqual(self.events(), [["START", "flood", "rate=20 seconds=1"],
                                         ["END", "flood", "rate=20 seconds=1 visits=20"]])

    def test_only_the_page_visits_of_this_run_are_counted(self):
        def send(*lines):
            for line in lines:
                with socket.create_connection(("127.0.0.1", attacks.WEB_PORT), 3) as link:
                    link.sendall(line)
                    while link.recv(4096):
                        pass
        visit = attacks.REQUEST
        send(visit, b"START flood rate=1\r\n", visit, visit, b"something else\r\n",
             b"END flood rate=1\r\n", visit, b"START scan ports=1\r\n", b"END scan ports=1\r\n")
        self.assertEqual([event[2] for event in self.events()],
                         ["rate=1", "rate=1 visits=3", "ports=1", "ports=1 visits=0"])

    def test_every_password_is_refused_and_one_run_is_noted_once(self):
        text = run("guess", "--target", "127.0.0.1", "--guessers", "3", "--seconds", "1")
        self.assertRegex(text, r"[1-9]\d* made-up passwords were refused\n")
        self.assertEqual(self.events(), [["START", "guess", ""]])

    def test_scan_knocks_on_every_port_once(self):
        connect, seen = socket.create_connection, []

        def knock(address, timeout):
            if address[1] == attacks.WEB_PORT:
                return connect(address, timeout)
            seen.append(address[1])
            raise ConnectionRefusedError
        with mock.patch("socket.create_connection", knock):
            text = run("scan", "--target", "127.0.0.1", "--ports", "30", "--rate", "100")
        self.assertEqual(sorted(seen), list(range(1, 31)))
        self.assertIn("0 of 30 ports were open", text)

    def test_strange_notes_are_not_written_down(self):
        with socket.create_connection(("127.0.0.1", attacks.WEB_PORT), 3) as link:
            link.sendall(b"START scan =cmd|calc!A1\r\n")
            self.assertEqual(link.recv(200), b"")
        self.assertFalse(self.runs.exists())


if __name__ == "__main__":
    unittest.main()
