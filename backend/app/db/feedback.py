"""Feedback store (Phase 6): the ratings users give to answers, in data/logs/feedback.db (stdlib sqlite3).

Two tables:
- answers:  one row per /chat answer -> question_id (random UUID), timestamp, agent, city.
            NO question text, NO answer text, NO IP: only what is needed to group ratings per agent.
- feedback: one row per rated answer -> question_id, rating 1-5, optional comment, timestamp.
            Rating the same answer again REPLACES the previous rating (the user changed their mind).

Why an answers table: /feedback can refuse a question_id the API never issued (404), so the table
cannot be filled with made-up ids, and "mean rating of Raconter" is one SQL query (evaluation target
"story rating >= 4/5").

Every query uses named placeholders (:name): the values are sent separately from the SQL text, so a
comment like "'); DROP TABLE feedback; --" is stored as plain text, never executed.
"""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[3] / "data" / "logs" / "feedback.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
    question_id TEXT PRIMARY KEY,
    timestamp   TEXT NOT NULL,        -- ISO 8601 UTC
    agent       TEXT NOT NULL,
    city        TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
    question_id TEXT PRIMARY KEY REFERENCES answers(question_id),
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment     TEXT,
    timestamp   TEXT NOT NULL
);
"""

INSERT_ANSWER = """
INSERT INTO answers (question_id, timestamp, agent, city) VALUES (:question_id, :timestamp, :agent, :city)
"""

# Upsert: a second rating of the same answer replaces the first one.
UPSERT_FEEDBACK = """
INSERT INTO feedback (question_id, rating, comment, timestamp)
VALUES (:question_id, :rating, :comment, :timestamp)
ON CONFLICT(question_id) DO UPDATE SET
    rating = excluded.rating, comment = excluded.comment, timestamp = excluded.timestamp
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class FeedbackStore:
    def __init__(self, path: Path = DEFAULT_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        # one short connection per call: /chat and /feedback run in worker threads, and a sqlite3
        # connection must not be shared between threads
        return sqlite3.connect(self.path)

    def record_answer(self, question_id: str, agent: str, city: str | None) -> None:
        with closing(self._connect()) as conn, conn:     # "with conn" = commit, or rollback on error
            conn.execute(INSERT_ANSWER, {"question_id": question_id, "timestamp": _now(),
                                         "agent": agent, "city": city})

    def add_feedback(self, question_id: str, rating: int, comment: str | None) -> bool:
        """False if question_id was never issued by /chat (the API answers 404)."""
        with closing(self._connect()) as conn, conn:
            known = conn.execute("SELECT 1 FROM answers WHERE question_id = :q",
                                 {"q": question_id}).fetchone()
            if known is None:
                return False
            conn.execute(UPSERT_FEEDBACK, {"question_id": question_id, "rating": rating,
                                           "comment": comment, "timestamp": _now()})
            return True

    def summary(self) -> list[tuple[str, int, float]]:
        """(agent, number of ratings, mean rating) per agent: for the report, not exposed by the API."""
        with closing(self._connect()) as conn:
            return conn.execute(
                "SELECT a.agent, COUNT(*), ROUND(AVG(f.rating), 2) FROM feedback f "
                "JOIN answers a USING (question_id) GROUP BY a.agent ORDER BY a.agent").fetchall()


if __name__ == "__main__":   # python -m app.db.feedback  -> ratings per agent
    for agent, n, mean in FeedbackStore().summary():
        print(f"{agent:12} {n:4} ratings  mean {mean}")
