"""Safe test traffic for the live detector. Use it only between our own two laptops.

On the laptop that runs the detector:
    .\\.venv312\\Scripts\\python.exe live_test_attacks.py serve
On the other laptop (needs only Python 3.12 and this file):
    py -3.12 live_test_attacks.py scan  --target 192.168.43.10
    py -3.12 live_test_attacks.py flood --target 192.168.43.10
    py -3.12 live_test_attacks.py guess --target 192.168.43.10

Nothing here can break in anywhere. The practice server has no accounts and refuses every
password. The tests refuse to start unless that server answers, refuse internet addresses,
and have fixed limits on speed and time.
"""

import argparse
import csv
import os
import re
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from ipaddress import ip_address, ip_network
from pathlib import Path
from socketserver import StreamRequestHandler, ThreadingTCPServer

WEB_PORT, LOGIN_PORT = 8900, 8901
HELLO = b"220 NIDS practice server\r\n"
PAGE = b"HTTP/1.1 200 OK\r\nContent-Length: 2000\r\nConnection: close\r\n\r\n" + b"x" * 2000
REQUEST = b"GET / HTTP/1.1\r\nHost: practice\r\nConnection: close\r\n\r\n"
OUR_NETWORKS = [ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16",
                                        "127.0.0.0/8")]
WRONG_PASSWORD_SECONDS, GUESSES_PER_LOGIN = 3, 3   # as common FTP servers do
NEW_RUN_SECONDS = 60   # logins after a quiet minute are a new run
# option: (starting value, highest allowed value)
LIMITS = {
    "scan": {"ports": (500, 1000), "rate": (50, 100)},
    "flood": {"rate": (100, 150), "seconds": (40, 60)},
    "guess": {"guessers": (10, 15), "seconds": (45, 60)},
}
NO_SERVER = "The practice server did not answer, so no attack was sent."
RUNS_FILE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "NIDS-live" / "runs.csv"
NOTE = re.compile(r"(START|END) (scan|flood) ([a-z0-9= ]{0,60})")


def is_ours(address):
    """Only private addresses, such as a home network or a phone hotspot."""
    try:
        return any(ip_address(address) in network for network in OUR_NETWORKS)
    except ValueError:
        return False


class PracticeServer(ThreadingTCPServer):
    daemon_threads, request_queue_size = True, 200

    def verify_request(self, request, client_address):
        return is_ours(client_address[0])

    def handle_error(self, request, client_address):
        pass  # a tester that hangs up early is normal here


class WebHandler(StreamRequestHandler):
    """A small web page for the flood. Scans and floods also announce themselves here.

    It counts the connections it accepted between START and END. The recording must show the
    same number, or the detector has missed some.
    """
    timeout = 10
    lock, visits = threading.Lock(), 0

    def handle(self):
        with WebHandler.lock:
            WebHandler.visits += 1
        line = self.rfile.readline(200).decode("ascii", "replace").strip()
        note = NOTE.fullmatch(line)
        if note:
            event, kind, settings = note.groups()
            with WebHandler.lock:
                # The START and END messages are not page visits themselves.
                WebHandler.visits = 0 if event == "START" else WebHandler.visits - 1
                if event == "END":
                    settings += f" visits={WebHandler.visits}"
            save_note(event, kind, settings)
            self.wfile.write(HELLO)
        elif line.startswith("GET "):
            while self.rfile.readline(200).strip():
                pass  # read the rest of the request before answering
            self.wfile.write(PAGE)


class LoginHandler(StreamRequestHandler):
    """Looks like an FTP login that always says no.

    It notices by itself when a guessing run starts. An extra announcement would be one more
    connection to another port, and that changes the pattern the detector is tested on.
    """
    timeout = 10
    lock, last_login = threading.Lock(), -NEW_RUN_SECONDS

    def handle(self):
        with LoginHandler.lock:
            quiet = time.monotonic() - LoginHandler.last_login
            LoginHandler.last_login = time.monotonic()
            if quiet >= NEW_RUN_SECONDS:
                save_note("START", "guess", "")
        self.wfile.write(HELLO)
        for _ in range(GUESSES_PER_LOGIN):
            if not self.rfile.readline(200):
                return
            self.wfile.write(b"331 Please specify the password.\r\n")
            if not self.rfile.readline(200):
                return
            time.sleep(WRONG_PASSWORD_SECONDS)
            self.wfile.write(b"530 Login incorrect.\r\n")


def save_note(event, kind, settings, path=RUNS_FILE):
    """This laptop's clock times every run, so the other laptop's clock does not matter."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, "a", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        if new:
            writer.writerow(["time_us", "event", "kind", "settings"])
        writer.writerow([time.time_ns() // 1000, event, kind, settings])
    print(f"{time.strftime('%H:%M:%S')}  {event}  {kind}  {settings}", flush=True)


def serve():
    servers = [PracticeServer(("", port), handler)
               for port, handler in ((WEB_PORT, WebHandler), (LOGIN_PORT, LoginHandler))]
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"Practice server on ports {WEB_PORT} and {LOGIN_PORT}. Press Ctrl+C to stop.",
          flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Practice server stopped.")


def tell_server(target, event, kind, settings):
    """Tell the practice server about this run. Returns False if it is not our server."""
    try:
        with socket.create_connection((target, WEB_PORT), 3) as link:
            link.sendall(f"{event} {kind} {settings}\r\n".encode())
            return link.makefile("rb").readline(200) == HELLO
    except OSError:
        return False


def paced(action, rate, total, workers):
    """Start action(0), action(1)... at a steady rate. Returns how many connected."""
    began = time.monotonic()
    with ThreadPoolExecutor(workers) as pool:
        jobs = []
        for i in range(total):
            time.sleep(max(0, began + i / rate - time.monotonic()))
            jobs.append(pool.submit(action, i))
    return sum(job.exception() is None for job in jobs)


def scan(target, ports, rate):
    def knock(i):
        socket.create_connection((target, 1 + i), 1).close()
    return f"{paced(knock, rate, ports, 100)} of {ports} ports were open"


def flood(target, rate, seconds):
    def visit(_):
        with socket.create_connection((target, WEB_PORT), 3) as link:
            link.sendall(REQUEST)
            while link.recv(4096):
                pass
    return f"{paced(visit, rate, rate * seconds, 60)} of {rate * seconds} page visits answered"


def guess(target, guessers, seconds):
    finish, refused = time.monotonic() + seconds, []

    def keep_guessing(guesser):
        number = 0
        while time.monotonic() < finish:
            with socket.create_connection((target, LOGIN_PORT), 10) as link:
                answers = link.makefile("rb")
                if answers.readline(200) != HELLO:
                    raise OSError("not our practice server")
                for _ in range(GUESSES_PER_LOGIN):
                    number += 1
                    link.sendall(b"USER practice-user\r\n")
                    answers.readline(200)
                    link.sendall(f"PASS wrong{guesser:02}{number:03}\r\n".encode())
                    refused.append(answers.readline(200).startswith(b"530"))
    with ThreadPoolExecutor(guessers) as pool:
        jobs = [pool.submit(keep_guessing, i) for i in range(guessers)]
    failed = sum(job.exception() is not None for job in jobs)
    if not refused:
        raise SystemExit(NO_SERVER)
    return (f"{sum(refused)} made-up passwords were refused"
            + (f", but {failed} guessers lost their connection" if failed else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("serve", help="start the practice server")
    for kind, options in LIMITS.items():
        sub = actions.add_parser(kind)
        sub.add_argument("--target", required=True, help="the detector laptop's address")
        for name, (start, highest) in options.items():
            sub.add_argument(f"--{name}", type=int, default=start, help=f"1 to {highest}")
    args = parser.parse_args()
    if args.action == "serve":
        return serve()
    settings = {name: getattr(args, name) for name in LIMITS[args.action]}
    for name, value in settings.items():
        if not 1 <= value <= LIMITS[args.action][name][1]:
            parser.error(f"--{name} must be from 1 to {LIMITS[args.action][name][1]}")
    if not is_ours(args.target):
        parser.error("--target must be a private address on our own network")
    note = " ".join(f"{name}={value}" for name, value in settings.items())
    announce = args.action != "guess"  # the login server times guessing runs by itself
    if announce and not tell_server(args.target, "START", args.action, note):
        raise SystemExit(NO_SERVER)
    print(f"Running {args.action} ({note}). Press Ctrl+C to stop.", flush=True)
    try:
        print(globals()[args.action](args.target, **settings))
    finally:
        if announce:
            tell_server(args.target, "END", args.action, note)


if __name__ == "__main__":
    main()
