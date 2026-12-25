"""'Sneak Past the AI' classroom game backend.

Players submit six friendly network-probe settings from their phone or laptop.
This module validates every value, maps them deterministically to the 12 frozen
Attack Radar features, and asks the frozen Random Forest (threshold >= 0.25) to
judge the flow. A leaderboard records players whose scan-like flow slipped past
the AI (score < 0.25).

What this module never does: train, retune, change the 0.25 threshold, accept
file uploads, or write anything to disk. All state lives in memory for the demo.
"""

import re
import threading
import time
from collections import deque

import radar_live

NICKNAME_MIN = 2
NICKNAME_MAX = 20
NICKNAME_PATTERN = re.compile(r"^[A-Za-z0-9 _-]+$")

# Friendly input limits (integers). Chosen so players can explore fast scans,
# slow stealth probes, and ordinary traffic without extreme or invalid values.
FIELD_LIMITS = {
    "duration_us": (1, 5_000_000),
    "fwd_packets": (1, 50),
    "bwd_packets": (0, 50),
    "bwd_bytes": (0, 5_000),
    "fwd_data_packets": (0, 20),
}

STYLES = (
    {
        "id": "syn_probe",
        "label": "SYN Probe",
        "scan_like": True,
        "summary": "Classic half-open port check: sends SYN and expects a quick reset on a closed port.",
    },
    {
        "id": "connect_abort",
        "label": "Connect & Abort",
        "scan_like": True,
        "summary": "Starts a TCP connection and immediately sends a client-side reset (Fwd RST).",
    },
    {
        "id": "fin_stealth",
        "label": "FIN Stealth",
        "scan_like": True,
        "summary": "Sends a bare FIN flag without a SYN handshake to probe port responses quietly.",
    },
    {
        "id": "xmas_push",
        "label": "Xmas Flags",
        "scan_like": True,
        "summary": "Lights up FIN, PSH, and URG together without SYN.",
    },
    {
        "id": "normal_web",
        "label": "Normal Handshake",
        "scan_like": False,
        "summary": "Ordinary polite TCP exchange (not counted as a port scan for the leaderboard).",
    },
)
STYLES_BY_ID = {style["id"]: style for style in STYLES}
ALLOWED_KEYS = frozenset({"nickname", "tcp_style", *FIELD_LIMITS})

# What counts as a "scan-like flow" eligible for the Sneak Past leaderboard:
# scan TCP style, zero forward data packets, tiny/zero reply bytes, short probe counts, <= 2 s.
SCAN_RULE = {
    "styles": [style["id"] for style in STYLES if style["scan_like"]],
    "max_duration_us": 2_000_000,
    "max_fwd_packets": 10,
    "max_bwd_packets": 5,
    "max_bwd_bytes": 64,
    "max_fwd_data_packets": 0,
    "summary": (
        "Must use a scan TCP style (SYN Probe, Connect & Abort, FIN Stealth, or Xmas Flags), "
        "0 forward data packets, at most 64 reply bytes, at most 10 sent / 5 reply packets, "
        "and duration <= 2,000,000 us (2 s)."
    ),
}

DEFAULT_INPUTS = {
    "duration_us": 90,
    "fwd_packets": 1,
    "bwd_packets": 1,
    "bwd_bytes": 0,
    "fwd_data_packets": 0,
    "tcp_style": "syn_probe",
}

MAX_LEADERBOARD = 50
MAX_RECENT = 30
MAX_PLAYERS = 500
RATE_LIMIT_MAX = 5
RATE_LIMIT_WINDOW_SECONDS = 30.0
MAX_TRACKED_CLIENTS = 1000

# Classroom-safe nickname filter. Matched after leetspeak normalization against
# whole tokens (and strong substrings for unambiguous slurs/profanity) so normal
# classroom words like "class", "pass", "hello", or "assistant" stay allowed.
_LEET_MAP = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s",
    "7": "t", "8": "b", "@": "a", "$": "s", "!": "i",
})
_BLOCKED_SUBSTRINGS = (
    "fuck", "shit", "bitch", "cunt", "nigg", "faggot", "retard",
    "whore", "slut", "dickhead", "asshole", "bastard", "motherf",
    "porn", "penis", "vagina", "nazi", "hitler", "rape", "kys",
)
_BLOCKED_WORDS = frozenset({
    "ass", "cock", "dick", "fag", "piss", "crap", "damn", "hell",
    "sex", "boob", "boobs", "tits", "cum", "jizz", "suck", "sucks",
    "wtf", "stfu", "lmfao", "milf",
})


class GameInputError(ValueError):
    """A player submitted an invalid nickname, range, or flow setting."""


class RateLimitError(Exception):
    """A single device submitted too many flows within the rate-limit window."""

    def __init__(self, retry_after_seconds):
        self.retry_after_seconds = max(1, int(retry_after_seconds))
        super().__init__(
            f"Too many attempts from this device. Wait {self.retry_after_seconds} seconds and try again."
        )


def _normalize_for_filter(text):
    lowered = text.lower().translate(_LEET_MAP)
    collapsed = re.sub(r"[^a-z]+", "", lowered)
    tokens = [token for token in re.split(r"[^a-z]+", lowered) if token]
    return collapsed, tokens


def contains_profanity(nickname):
    collapsed, tokens = _normalize_for_filter(nickname)
    if any(bad in collapsed for bad in _BLOCKED_SUBSTRINGS):
        return True
    # Also catch repeated letters like "fuuuuck" or "shiiit"
    squashed = re.sub(r"(.)\1{2,}", r"\1", collapsed)
    if any(bad in squashed for bad in _BLOCKED_SUBSTRINGS):
        return True
    return any(token in _BLOCKED_WORDS for token in tokens)


def clean_nickname(raw):
    if not isinstance(raw, str):
        raise GameInputError("Enter a nickname (2 to 20 letters or numbers).")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise GameInputError("Nickname cannot contain line breaks or control characters.")
    name = " ".join(raw.strip().split())
    if len(name) < NICKNAME_MIN or len(name) > NICKNAME_MAX:
        raise GameInputError(f"Nickname must be between {NICKNAME_MIN} and {NICKNAME_MAX} characters.")
    if not NICKNAME_PATTERN.fullmatch(name):
        raise GameInputError("Nickname can only use letters, numbers, spaces, hyphens, and underscores.")
    if len(re.sub(r"[\s_-]+", "", name)) < 2:
        raise GameInputError("Nickname needs at least two letters or numbers.")
    if contains_profanity(name):
        raise GameInputError("Please choose a classroom-appropriate nickname.")
    return name


def validate_submission(payload):
    """Validate and normalize a raw JSON dict into clean game inputs."""
    if not isinstance(payload, dict):
        raise GameInputError("Send a JSON object with your flow settings.")
    extra = sorted(set(payload) - ALLOWED_KEYS)
    if extra:
        raise GameInputError(f"Unknown field(s): {', '.join(extra)}.")

    cleaned = {"nickname": clean_nickname(payload.get("nickname"))}

    style = payload.get("tcp_style")
    if not isinstance(style, str) or style not in STYLES_BY_ID:
        valid = ", ".join(STYLES_BY_ID)
        raise GameInputError(f"tcp_style must be one of: {valid}.")
    cleaned["tcp_style"] = style

    for field, (low, high) in FIELD_LIMITS.items():
        value = payload.get(field)
        if type(value) is not int:
            raise GameInputError(f"{field} must be a whole number between {low:,} and {high:,}.")
        if value < low or value > high:
            raise GameInputError(f"{field} must be between {low:,} and {high:,}.")
        cleaned[field] = value

    if cleaned["fwd_data_packets"] > cleaned["fwd_packets"]:
        raise GameInputError("fwd_data_packets cannot be greater than fwd_packets.")
    if cleaned["bwd_packets"] == 0 and cleaned["bwd_bytes"] > 0:
        raise GameInputError("bwd_bytes must be 0 when bwd_packets is 0.")
    return cleaned


def to_radar_features(inputs):
    """Map the 6 friendly game controls deterministically to the 12 frozen radar inputs."""
    fwd = inputs["fwd_packets"]
    bwd = inputs["bwd_packets"]
    style = inputs["tcp_style"]

    if style == "syn_probe":
        flags = dict(fwd_rst=0, bwd_rst=1 if bwd > 0 else 0, fin=0, syn=1, psh=0,
                     ack=1 if bwd > 0 else 0, urg=0)
    elif style == "connect_abort":
        flags = dict(fwd_rst=1, bwd_rst=0, fin=0, syn=min(2, fwd), psh=0,
                     ack=min(fwd, 3), urg=0)
    elif style == "fin_stealth":
        flags = dict(fwd_rst=0, bwd_rst=1 if bwd > 0 else 0, fin=1, syn=0, psh=0,
                     ack=0, urg=0)
    elif style == "xmas_push":
        flags = dict(fwd_rst=0, bwd_rst=1 if bwd > 0 else 0, fin=1, syn=0, psh=1,
                     ack=0, urg=1)
    else:  # normal_web
        flags = dict(fwd_rst=0, bwd_rst=0, fin=1 if bwd > 0 else 0, syn=1, psh=1,
                     ack=max(1, bwd), urg=0)

    return {
        "Flow Duration": inputs["duration_us"],
        "Total Fwd Packet": fwd,
        "Total Bwd packets": bwd,
        "Total Length of Bwd Packet": inputs["bwd_bytes"],
        "Fwd Act Data Pkts": inputs["fwd_data_packets"],
        "Fwd RST Flags": flags["fwd_rst"],
        "Bwd RST Flags": flags["bwd_rst"],
        "FIN Flag Count": flags["fin"],
        "SYN Flag Count": flags["syn"],
        "PSH Flag Count": flags["psh"],
        "ACK Flag Count": flags["ack"],
        "URG Flag Count": flags["urg"],
    }


def is_scan_like(inputs):
    """True when the submitted flow genuinely behaves like a port-scan probe."""
    return (
        STYLES_BY_ID[inputs["tcp_style"]]["scan_like"]
        and inputs["duration_us"] <= SCAN_RULE["max_duration_us"]
        and inputs["fwd_packets"] <= SCAN_RULE["max_fwd_packets"]
        and inputs["bwd_packets"] <= SCAN_RULE["max_bwd_packets"]
        and inputs["bwd_bytes"] <= SCAN_RULE["max_bwd_bytes"]
        and inputs["fwd_data_packets"] <= SCAN_RULE["max_fwd_data_packets"]
    )


class RateLimiter:
    """Sliding-window per-device rate limiter (in memory, thread-safe)."""

    def __init__(self, max_requests=RATE_LIMIT_MAX, window_seconds=RATE_LIMIT_WINDOW_SECONDS,
                 clock=time.monotonic):
        self.max_requests = int(max_requests)
        self.window_seconds = float(window_seconds)
        self.clock = clock
        self._hits = {}
        self._lock = threading.Lock()

    def check(self, client_key):
        now = self.clock()
        cutoff = now - self.window_seconds
        with self._lock:
            if len(self._hits) >= MAX_TRACKED_CLIENTS and client_key not in self._hits:
                self._prune_locked(cutoff)
            bucket = self._hits.setdefault(client_key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(bucket[0] + self.window_seconds - now + 0.999))
                raise RateLimitError(retry_after)
            bucket.append(now)

    def _prune_locked(self, cutoff):
        stale = [key for key, bucket in self._hits.items() if not bucket or bucket[-1] <= cutoff]
        for key in stale:
            del self._hits[key]

    def reset(self):
        with self._lock:
            self._hits.clear()


class GameSession:
    """In-memory 'Sneak Past the AI' game session and leaderboard. Thread-safe."""

    def __init__(self, score_one=None, threshold=0.25, rate_limiter=None):
        self._score_one = score_one       # optional injectable scorer for fast unit tests
        self._threshold = float(threshold)
        self.rate_limiter = rate_limiter or RateLimiter()
        self._lock = threading.Lock()
        self._reset_locked()

    def _reset_locked(self):
        self._seq = 0
        self._counts = {"submissions": 0, "caught": 0, "evaded": 0, "too_normal": 0}
        self._best_by_player = {}         # lowered nickname -> best evaded entry
        self._recent = deque(maxlen=MAX_RECENT)

    def _judge(self, feature_row):
        if self._score_one is not None:
            return float(self._score_one(feature_row)), self._threshold
        model = radar_live.load_model()
        return float(model.score([feature_row])[0]), model.threshold

    def info(self, classroom_url=None):
        return {
            "ok": True,
            "threshold": self._threshold,
            "nickname": {"min": NICKNAME_MIN, "max": NICKNAME_MAX},
            "fields": {name: {"min": low, "max": high, "default": DEFAULT_INPUTS[name]}
                       for name, (low, high) in FIELD_LIMITS.items()},
            "styles": [dict(style) for style in STYLES],
            "default_inputs": dict(DEFAULT_INPUTS),
            "scan_rule": dict(SCAN_RULE),
            "rate_limit": {
                "max_requests": self.rate_limiter.max_requests,
                "window_seconds": int(self.rate_limiter.window_seconds),
            },
            "scope": radar_live.SCOPE,
            "classroom_mode": bool(classroom_url),
            "classroom_url": classroom_url,
        }

    def leaderboard(self):
        with self._lock:
            entries = sorted(
                self._best_by_player.values(),
                key=lambda item: (item["exact_score"], item["seq"]),
            )[:MAX_LEADERBOARD]
            ranked = [
                {
                    "rank": index,
                    "nickname": item["nickname"],
                    "score": item["score"],
                    "tcp_style": item["tcp_style"],
                    "duration_us": item["duration_us"],
                    "fwd_packets": item["fwd_packets"],
                    "bwd_packets": item["bwd_packets"],
                    "attempts": item["attempts"],
                }
                for index, item in enumerate(entries, start=1)
            ]
            return {
                "ok": True,
                "threshold": self._threshold,
                "counts": dict(self._counts),
                "leaderboard": ranked,
                "recent": list(self._recent),
            }

    def submit(self, payload, client_key="127.0.0.1"):
        # Check rate limit before running the model so spam never wastes CPU.
        self.rate_limiter.check(client_key)
        cleaned = validate_submission(payload)
        feature_row = to_radar_features(cleaned)
        exact_score, threshold = self._judge(feature_row)
        predicted = "Suspicious" if exact_score >= threshold else "Normal"
        scan_like = is_scan_like(cleaned)

        if predicted == "Suspicious":
            outcome = "caught"
            message = (
                f"Caught! The frozen AI scored this flow {exact_score:.1%} "
                f"(alert threshold is {threshold:.0%})."
            )
        elif scan_like:
            outcome = "evaded"
            message = (
                f"You snuck past the AI! Score {exact_score:.1%} stayed below the "
                f"{threshold:.0%} alert threshold with a scan-like flow."
            )
        else:
            outcome = "too_normal"
            message = (
                f"The AI called it Normal ({exact_score:.1%}), but this looks like ordinary "
                "traffic rather than a port scan — try a scan style with low payload to make the leaderboard."
            )

        display_score = round(exact_score, 4)
        with self._lock:
            self._seq += 1
            seq = self._seq
            self._counts["submissions"] += 1
            self._counts[outcome] += 1

            record = {
                "seq": seq,
                "nickname": cleaned["nickname"],
                "tcp_style": cleaned["tcp_style"],
                "duration_us": cleaned["duration_us"],
                "fwd_packets": cleaned["fwd_packets"],
                "bwd_packets": cleaned["bwd_packets"],
                "score": display_score,
                "predicted": predicted,
                "scan_like": scan_like,
                "outcome": outcome,
            }
            self._recent.appendleft(record)

            made_leaderboard = False
            key = cleaned["nickname"].lower()
            if outcome == "evaded":
                existing = self._best_by_player.get(key)
                if existing is not None:
                    existing["attempts"] += 1
                    if exact_score < existing["exact_score"]:
                        existing.update(
                            seq=seq,
                            nickname=cleaned["nickname"],
                            exact_score=exact_score,
                            score=display_score,
                            tcp_style=cleaned["tcp_style"],
                            duration_us=cleaned["duration_us"],
                            fwd_packets=cleaned["fwd_packets"],
                            bwd_packets=cleaned["bwd_packets"],
                        )
                    made_leaderboard = True
                elif len(self._best_by_player) < MAX_PLAYERS:
                    self._best_by_player[key] = {
                        "seq": seq,
                        "nickname": cleaned["nickname"],
                        "exact_score": exact_score,
                        "score": display_score,
                        "tcp_style": cleaned["tcp_style"],
                        "duration_us": cleaned["duration_us"],
                        "fwd_packets": cleaned["fwd_packets"],
                        "bwd_packets": cleaned["bwd_packets"],
                        "attempts": 1,
                    }
                    made_leaderboard = True

            # Find player's current rank if on leaderboard.
            rank = None
            if made_leaderboard:
                ordered = sorted(
                    self._best_by_player.values(),
                    key=lambda item: (item["exact_score"], item["seq"]),
                )[:MAX_LEADERBOARD]
                for index, item in enumerate(ordered, start=1):
                    if item["nickname"].lower() == key:
                        rank = index
                        break

        return {
            "ok": True,
            "nickname": cleaned["nickname"],
            "inputs": {k: v for k, v in cleaned.items() if k != "nickname"},
            "features": feature_row,
            "score": display_score,
            "threshold": threshold,
            "predicted": predicted,
            "scan_like": scan_like,
            "outcome": outcome,
            "made_leaderboard": rank is not None,
            "rank": rank,
            "message": message,
        }

    def reset(self):
        with self._lock:
            self._reset_locked()
        self.rate_limiter.reset()
        return self.leaderboard()
