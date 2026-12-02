import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from app.llm.client import safe_error

LOG_DIR = Path(__file__).resolve().parents[3] / "data" / "logs"

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS routing_log (
    id                     INTEGER PRIMARY KEY,
    timestamp              TEXT    NOT NULL,   -- ISO 8601, UTC: sorts correctly as text
    question               TEXT    NOT NULL,
    phase                  TEXT,               -- routing columns are NULL if the coordinator failed
    city                   TEXT,
    activity               TEXT,
    language               TEXT,
    confidence             REAL,
    chosen_agent           TEXT    NOT NULL,
    agent                  TEXT    NOT NULL,
    fallbacks              TEXT    NOT NULL,   -- JSON list, e.g. '["agent_not_built"]'
    errors                 TEXT    NOT NULL,   -- JSON list of truncated messages
    answered               INTEGER NOT NULL,   -- 0 or 1 (SQLite has no boolean type)
    card_id                TEXT,
    latency_s              REAL    NOT NULL,
    coordinator_prompt_sha TEXT    NOT NULL,   -- which prompt versions produced this row
    raconter_prompt_sha    TEXT    NOT NULL
)
"""

INSERT_ROW = """
INSERT INTO routing_log (
    timestamp, question, phase, city, activity, language, confidence,
    chosen_agent, agent, fallbacks, errors, answered, card_id, latency_s,
    coordinator_prompt_sha, raconter_prompt_sha
) VALUES (
    :timestamp, :question, :phase, :city, :activity, :language, :confidence,
    :chosen_agent, :agent, :fallbacks, :errors, :answered, :card_id, :latency_s,
    :coordinator_prompt_sha, :raconter_prompt_sha
)
"""


def to_record(result: dict) -> dict:
    """One flat, JSON-safe record from a workflow result."""
    routing = result.get("routing")
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "question": result["question"],
        "phase": routing.phase if routing else None,
        "city": routing.city if routing else None,              # after the city_lookup override
        "city_override": result.get("city_override"),           # JSONL only: {"from", "to", "cards"}
        "activity": routing.activity if routing else None,
        "language": routing.language if routing else None,
        "confidence": routing.confidence if routing else None,
        "chosen_agent": result["chosen_agent"],
        "agent": result["agent"],
        "fallbacks": result["fallbacks"],
        "errors": [safe_error(e) for e in result["errors"]],   # never a Groq body (org id)
        "answered": result["answered"],
        "card_id": result.get("card_id"),
        "card_ids": result.get("card_ids", []),                 # JSONL only (not a SQLite column)
        "verdict": result.get("verdict"),                       # JSONL only: verifier
        "model_verdict": result.get("model_verdict"),           # JSONL only: shows production downgrades
        "evidence": result.get("evidence", []),                 # JSONL only: quoted bullet ids
        "verifier_flags": result.get("verifier_flags", []),     # JSONL only
        "checked_card_id": result.get("checked_card_id"),       # JSONL only
        "plan_refusal": result.get("plan_refusal"),             # JSONL only: planifier
        "duration": result.get("duration"),                     # JSONL only: planifier
        "profile": result.get("profile"),                       # JSONL only: planifier
        "planifier_flags": result.get("planifier_flags", []),   # JSONL only (stops are in card_ids)
        "compare_refusal": result.get("compare_refusal"),       # JSONL only: comparer (quoted cards in card_ids)
        "aspect": result.get("aspect"),                         # JSONL only: comparer
        "compare_model_cards": result.get("compare_model_cards", []),  # JSONL only: comparer
        "aspect_missing": result.get("aspect_missing", []),     # JSONL only: comparer
        "comparer_flags": result.get("comparer_flags", []),     # JSONL only: comparer
        "session_hash": result.get("session_hash"),             # JSONL only: memory (hash, never the id)
        "inherited_city": result.get("inherited_city", False), # JSONL only: memory
        "inherited_card": result.get("inherited_card", False), # JSONL only: memory
        "latency_s": result["latency_s"],
        "coordinator_prompt_sha": result["coordinator_prompt_sha"],
        "raconter_prompt_sha": result["raconter_prompt_sha"],
        "filtrer_prompt_sha": result.get("filtrer_prompt_sha"),  # JSONL only
        "verifier_prompt_sha": result.get("verifier_prompt_sha"),  # JSONL only
        "planifier_prompt_sha": result.get("planifier_prompt_sha"),  # JSONL only
        "comparer_prompt_sha": result.get("comparer_prompt_sha"),    # JSONL only
    }


class RoutingLogger:
    def __init__(self, log_dir: Path = LOG_DIR):
        log_dir.mkdir(parents=True, exist_ok=True)
        self.jsonl_path = log_dir / "routing.jsonl"
        self.db_path = log_dir / "routing.db"
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(CREATE_TABLE)   # creates the table on first use only

    def log(self, result: dict) -> None:
        record = to_record(result)
        with self.jsonl_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        row = {**record,
               "fallbacks": json.dumps(record["fallbacks"]),
               "errors": json.dumps(record["errors"], ensure_ascii=False),
               "answered": int(record["answered"])}
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(INSERT_ROW, row)


if __name__ == "__main__":
    # Read-only: show what is in the logs, no API calls.
    logger = RoutingLogger()
    lines = logger.jsonl_path.read_text(encoding="utf-8").splitlines() if logger.jsonl_path.exists() else []
    with closing(sqlite3.connect(logger.db_path)) as conn:
        total = conn.execute("SELECT COUNT(*) FROM routing_log").fetchone()[0]
        rows = conn.execute(
            "SELECT id, timestamp, phase, agent, fallbacks, answered, latency_s, "
            "coordinator_prompt_sha, raconter_prompt_sha, question "
            "FROM routing_log ORDER BY id DESC LIMIT :limit", {"limit": 10}).fetchall()
    print(f"JSONL lines: {len(lines)}   SQLite rows: {total}")
    for (id_, ts, phase, agent, fallbacks, answered, latency, c_sha, r_sha, question) in rows:
        print(f"{id_:4}  {ts}  {phase or '-':10} {agent:10} {fallbacks:28} "
              f"answered={bool(answered)!s:5} {latency:5.2f}s  prompts={c_sha}/{r_sha}  {question[:50]}")
