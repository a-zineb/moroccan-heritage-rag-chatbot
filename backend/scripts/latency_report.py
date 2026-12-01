"""Latency report from the routing log (no API call, no index): how fast is each agent?

Reads data/logs/routing.jsonl (one JSON record per question answered by the workflow) and prints,
per agent (the agent that actually answered, after fallbacks): count, median, p95, max, and how many
answers took >= 5 s (the spec target is < 5 s). Then lists the >= 5 s records with agent + timestamp
ONLY: no question text, so the output can be pasted into a report.

p95 = nearest-rank method: sort the n latencies, take the value at position ceil(0.95 * n) (1-based).
With few records (n < 20), p95 is simply the max: read it with the count in mind.

Caveat: the log mixes every run of the workflow (evals, workflow tests, API use), and latency_s is
the whole workflow time (coordinator + agent + retrieval), including any 429 retry wait.

Run from genaitext\\backend:
    python -m scripts.latency_report
    python -m scripts.latency_report --since 2026-12-01      (records on or after that UTC date)
"""
import argparse
import json
import math
import statistics
from pathlib import Path

LOG = Path(__file__).resolve().parents[2] / "data" / "logs" / "routing.jsonl"
SLOW_S = 5.0


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def load(path: Path, since: str | None) -> tuple[list[dict], int]:
    """Records with a numeric latency (and timestamp >= since); also returns how many lines were skipped."""
    records, skipped = [], 0
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            if not isinstance(r.get("latency_s"), (int, float)) or "agent" not in r:
                skipped += 1
                continue
            if since and r.get("timestamp", "") < since:   # ISO 8601 text sorts like dates
                continue
            records.append(r)
    return records, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--log", type=Path, default=LOG)
    parser.add_argument("--since", help="only records with timestamp >= this (e.g. 2026-12-01)")
    args = parser.parse_args()

    records, skipped = load(args.log, args.since)
    if not records:
        print("no records")
        return
    by_agent: dict[str, list[float]] = {}
    for r in records:
        by_agent.setdefault(r["agent"], []).append(float(r["latency_s"]))

    first = min(r.get("timestamp", "") for r in records)
    last = max(r.get("timestamp", "") for r in records)
    print(f"{len(records)} records, {first} -> {last}" + (f", {skipped} lines skipped" if skipped else ""))
    print(f"\n{'agent':12} {'count':>5} {'median':>7} {'p95':>7} {'max':>7} {'>=5s':>5}")
    all_values = []
    for agent in sorted(by_agent):
        v = by_agent[agent]
        all_values += v
        print(f"{agent:12} {len(v):5} {statistics.median(v):7.2f} {p95(v):7.2f} {max(v):7.2f} "
              f"{sum(x >= SLOW_S for x in v):5}")
    print(f"{'ALL':12} {len(all_values):5} {statistics.median(all_values):7.2f} {p95(all_values):7.2f} "
          f"{max(all_values):7.2f} {sum(x >= SLOW_S for x in all_values):5}")

    slow = [r for r in records if r["latency_s"] >= SLOW_S]
    print(f"\nrecords >= {SLOW_S:.0f} s: {len(slow)}")
    for r in sorted(slow, key=lambda r: r.get("timestamp", "")):
        print(f"  {r.get('timestamp', '?')}  {r['agent']:12} {r['latency_s']:.2f} s")


if __name__ == "__main__":
    main()
