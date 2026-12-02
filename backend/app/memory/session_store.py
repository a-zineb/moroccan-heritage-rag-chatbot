"""Conversation memory v1: what the API remembers about a chat session (docs/memory_design.md, point 2).

Per session_id, ONLY the last ANSWERED turn's {city, card_id, agent, language, time}: no question text,
no answer text. Held in the server process memory (a dict): no file, no database, lost on restart (accepted).
- expires 30 min after the turn was stored (TTL_S);
- at most 1000 sessions (MAX_SESSIONS): storing a 1001st drops the session stored longest ago.

Run the offline tests from genaitext\\backend (no API, no index):
    python -m app.memory.session_store
"""
import hashlib
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable

TTL_S = 30 * 60
MAX_SESSIONS = 1000


@dataclass(frozen=True)
class Turn:
    city: str | None
    card_id: str | None   # raconter main card / verifier checked card; None for filtrer, planifier, comparer
    agent: str
    language: str
    time: float           # clock() value when stored


def session_hash(session_id: str | None) -> str | None:
    """What the logs keep instead of the id (design point 4): a short one-way hash."""
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:12] if session_id else None


class SessionStore:
    def __init__(self, ttl_s: float = TTL_S, max_sessions: int = MAX_SESSIONS,
                 clock: Callable[[], float] = time.monotonic):
        self.ttl_s = ttl_s
        self.max_sessions = max_sessions
        self.clock = clock                       # injectable: tests move time without sleeping
        self._turns: OrderedDict[str, Turn] = OrderedDict()
        self._lock = threading.Lock()            # the API runs /chat in worker threads

    def get(self, session_id: str | None) -> Turn | None:
        """The session's last answered turn, or None (no id, unknown id, or expired)."""
        if not session_id:
            return None
        with self._lock:
            turn = self._turns.get(session_id)
            if turn is None:
                return None
            if self.clock() - turn.time > self.ttl_s:
                del self._turns[session_id]      # expired: forget it
                return None
            return turn

    def put(self, session_id: str | None, city: str | None, card_id: str | None,
            agent: str, language: str) -> None:
        if not session_id:
            return
        with self._lock:
            self._turns.pop(session_id, None)    # re-insert at the end = most recent
            self._turns[session_id] = Turn(city, card_id, agent, language, self.clock())
            while len(self._turns) > self.max_sessions:
                self._turns.popitem(last=False)  # drop the oldest

    def __len__(self) -> int:
        return len(self._turns)


def offline_test() -> int:
    fails = 0

    def check(ok: bool, what: str) -> None:
        nonlocal fails
        fails += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {what}")

    now = [1000.0]
    s = SessionStore(clock=lambda: now[0])
    check(s.get(None) is None and s.get("") is None, "no session id -> nothing")
    s.put(None, "fes", "medina-fes", "raconter", "fr")
    check(len(s) == 0, "put without a session id stores nothing")
    s.put("a" * 32, "rabat-sale", "chellah", "raconter", "fr")
    t = s.get("a" * 32)
    check(t is not None and (t.city, t.card_id, t.agent, t.language) == ("rabat-sale", "chellah", "raconter", "fr"),
          "stored turn read back")
    check(set(Turn.__dataclass_fields__) == {"city", "card_id", "agent", "language", "time"},
          "a turn holds only city, card_id, agent, language, time (no question, no answer text)")
    check(s.get("b" * 32) is None, "session isolation: another id sees nothing")
    now[0] += TTL_S              # exactly 30 min: still there
    check(s.get("a" * 32) is not None, "kept at exactly 30 min")
    now[0] += 1
    check(s.get("a" * 32) is None and len(s) == 0, "expired after 30 min (and removed)")
    s.put("a" * 32, "fes", None, "filtrer", "fr")
    s.put("a" * 32, "tangier", "kasbah-tanger", "raconter", "en")
    check(s.get("a" * 32).city == "tangier" and len(s) == 1, "a new answered turn replaces the old one")

    cap = SessionStore(clock=lambda: now[0])
    for i in range(MAX_SESSIONS + 5):
        cap.put(f"{i:032x}", "fes", None, "filtrer", "fr")
    check(len(cap) == MAX_SESSIONS, f"cap: {MAX_SESSIONS + 5} sessions stored -> {len(cap)} kept")
    check(cap.get(f"{0:032x}") is None and cap.get(f"{4:032x}") is None and cap.get(f"{5:032x}") is not None,
          "cap drops the 5 oldest sessions first")
    cap.put(f"{5:032x}", "fes", None, "filtrer", "fr")       # session 5 becomes the most recent
    cap.put("f" * 32, "fes", None, "filtrer", "fr")         # one more: drops session 6, not 5
    check(cap.get(f"{5:032x}") is not None and cap.get(f"{6:032x}") is None,
          "an updated session counts as recent for the cap")

    h = session_hash("a" * 32)
    check(h is not None and len(h) == 12 and "a" * 12 not in h and session_hash(None) is None,
          "session_hash: 12 hex chars, not the id, None without an id")
    print(f"\nsession_store offline: {'all OK' if not fails else f'{fails} FAIL'}")
    return fails


if __name__ == "__main__":
    raise SystemExit(1 if offline_test() else 0)
