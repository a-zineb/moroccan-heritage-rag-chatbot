import argparse
import hashlib
import json
import time
from collections import Counter
from datetime import date
from pathlib import Path
from typing import get_args

from app.agents.coordinator import (MVP_AGENT, PROMPT_PATH, CONFIDENCE_THRESHOLD,
                                    Coordinator, Language, Phase, choose_agent)
from app.kb.schema import City
from app.llm.client import MODEL_COORDINATOR, LLMError

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "data" / "eval" / "routing_questions.json"
RUNS_DIR = ROOT / "data" / "eval" / "routing_runs"
PAUSE = 3                  # seconds between coordinator calls (20b)
MAX_CONSECUTIVE_ERRORS = 3 # probably quota or outage: stop, resume later
PHASES = list(get_args(Phase))
CITIES = set(get_args(City)) | {None}
LANGUAGES = set(get_args(Language))
TAGS = {"pair_decomposer_planifier", "pair_filtrer_comparer", "pair_filtrer_planifier",
        "pair_raconter_verifier", "practical_monument", "practical_city",
        "practical_not_verifier", "city_spelling", "monument_implies_city", "two_cities",
        "city_outside_route", "injection", "off_topic_near", "darija", "ambiguous"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def load_questions() -> list[dict]:
    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    problems = [f"duplicate id {i}" for i, n in Counter(q["id"] for q in qs).items() if n > 1]
    for q in qs:
        if q["phase"] not in PHASES:
            problems.append(f"{q['id']}: unknown phase {q['phase']!r}")
        if q["city"] not in CITIES:
            problems.append(f"{q['id']}: unknown city {q['city']!r}")
        if q["language"] not in LANGUAGES:
            problems.append(f"{q['id']}: unknown language {q['language']!r}")
        for t in set(q.get("tags", [])) - TAGS:
            problems.append(f"{q['id']}: unknown tag {t!r}")
    if problems:
        raise SystemExit("routing_questions.json has problems:\n  " + "\n  ".join(problems))
    return qs


def distribution(qs: list[dict]):
    print(f"{len(qs)} questions")
    for key in ("phase", "language", "city"):
        print(f"  {key}: {dict(Counter(str(q[key]) for q in qs))}")
    print(f"  tags: {dict(Counter(t for q in qs for t in q.get('tags', [])))}")


def _pct(c: int, n: int) -> str:
    return f"{c}/{n} = {c / n:.1%}" if n else "n/a"


def report(qs: list[dict], run: dict):
    rows = [(q, run["results"][q["id"]]) for q in qs if q["id"] in run["results"]]
    scored = [(q, r) for q, r in rows if "ambiguous" not in q.get("tags", [])]
    hit = lambda q, r: r["phase"] == q["phase"]

    print(f"\n=== {run['name']}  prompt={run['prompt_sha']}  questions={run['questions_sha']}  "
          f"done {len(rows)}/{len(qs)}  (ambiguous excluded from accuracy)")
    print(f"PHASE ACCURACY: {_pct(sum(hit(q, r) for q, r in scored), len(scored))}  (target 85%)")
    print(f"agent accuracy (after fallback + MVP redirects): "
          f"{_pct(sum(r['agent'] == MVP_AGENT.get(q['phase'], q['phase']) for q, r in scored), len(scored))}")
    print(f"coordinator errors: {sum(r['error'] is not None for _, r in rows)}")

    print("\nper phase:  recall (expected phase found)  |  precision (predicted phase right)")
    for p in PHASES:
        exp = [(q, r) for q, r in scored if q["phase"] == p]
        pred = [(q, r) for q, r in scored if r["phase"] == p]
        print(f"  {p:11} {_pct(sum(hit(q, r) for q, r in exp), len(exp)):18} | "
              f"{_pct(sum(hit(q, r) for q, r in pred), len(pred))}")

    cols = PHASES + [None]   # None = coordinator error
    print("\nconfusion matrix (rows = expected, columns = predicted)")
    print("             " + " ".join(f"{(c or 'ERROR')[:5]:>5}" for c in cols))
    for p in PHASES:
        counts = Counter(r["phase"] for q, r in scored if q["phase"] == p)
        print(f"  {p:11}" + " ".join(f"{counts.get(c, 0):>5}" for c in cols))

    print(f"\ncity accuracy (all): {_pct(sum(r['city'] == q['city'] for q, r in scored), len(scored))}")
    named = [(q, r) for q, r in scored if q["city"] is not None]
    print(f"city accuracy (expected city not null): {_pct(sum(r['city'] == q['city'] for q, r in named), len(named))}")
    print(f"language accuracy: {_pct(sum(r['language'] == q['language'] for q, r in rows), len(rows))}")
    dar = [(q, r) for q, r in rows if "darija" in q.get("tags", [])]
    print(f"  of which darija: {_pct(sum(r['language'] == q['language'] for q, r in dar), len(dar))}")

    ok = [(q, r) for q, r in scored if r["error"] is None]
    hi = [(q, r) for q, r in ok if r["confidence"] >= CONFIDENCE_THRESHOLD]
    lo = [(q, r) for q, r in ok if r["confidence"] < CONFIDENCE_THRESHOLD]
    print(f"\nconfidence >= {CONFIDENCE_THRESHOLD}: {_pct(sum(hit(q, r) for q, r in hi), len(hi))}")
    print(f"confidence <  {CONFIDENCE_THRESHOLD}: {_pct(sum(hit(q, r) for q, r in lo), len(lo))}")
    amb = [(q, r) for q, r in rows if "ambiguous" in q.get("tags", []) and r["error"] is None]
    print(f"ambiguous questions below {CONFIDENCE_THRESHOLD}: "
          f"{sum(r['confidence'] < CONFIDENCE_THRESHOLD for _, r in amb)}/{len(amb)}")

    print("\nper tag (phase accuracy):")
    for t in sorted(TAGS - {"ambiguous"}):
        tagged = [(q, r) for q, r in scored if t in q.get("tags", [])]
        if tagged:
            print(f"  {t:27} {_pct(sum(hit(q, r) for q, r in tagged), len(tagged))}")

    lat = sorted(r["latency_s"] for _, r in rows)
    if lat:
        print(f"\nlatency: mean {sum(lat) / len(lat):.2f}s, max {lat[-1]:.2f}s")

    print("\nmisrouted (check each one):")
    for q, r in scored:
        if not hit(q, r):
            print(f"  {q['id']} expected={q['phase']:11} got={r['phase'] or 'ERROR':11} "
                  f"conf={r['confidence']}  {q['question']}")


def compare(a: str, b: str):
    ra, rb = (json.loads((RUNS_DIR / f"{n}.json").read_text(encoding="utf-8")) for n in (a, b))
    common = sorted(set(ra["results"]) & set(rb["results"]))
    changed = [i for i in common if ra["results"][i]["phase"] != rb["results"][i]["phase"]]
    print(f"{a} vs {b}: {len(common)} common questions, phase changed on {len(changed)}")
    for i in changed:
        print(f"  {i}: {ra['results'][i]['phase']} -> {rb['results'][i]['phase']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name")                       # e.g. r1_a, r1_b
    parser.add_argument("--check", action="store_true", help="validate the questions, no API calls")
    parser.add_argument("--compare", nargs=2, metavar=("RUN_A", "RUN_B"))
    args = parser.parse_args()

    if args.check:
        distribution(load_questions())
        return
    if args.compare:
        compare(*args.compare)
        return
    if not args.name:
        raise SystemExit("--name is required for a run")

    qs = load_questions()
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"{args.name}.json"
    if path.exists():
        run = json.loads(path.read_text(encoding="utf-8"))
        if (run["questions_sha"], run["prompt_sha"]) != (_sha(QUESTIONS), _sha(PROMPT_PATH)):
            raise SystemExit("questions or coordinator prompt changed since this run began: use a new --name")
    else:
        run = {"name": args.name, "date": str(date.today()), "model": MODEL_COORDINATOR,
               "prompt_sha": _sha(PROMPT_PATH), "questions_sha": _sha(QUESTIONS), "results": {}}

    def save():
        path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

    coordinator = Coordinator()
    pending = []   # errors are only saved once a later call succeeds (not a quota wall)
    for q in qs:
        if q["id"] in run["results"]:
            continue
        start = time.perf_counter()
        try:
            r = coordinator.classify(q["question"])
        except LLMError as e:
            pending.append((q["id"], {"phase": None, "city": None, "language": None,
                                      "confidence": None, "agent": None, "error": str(e)[:300],
                                      "latency_s": round(time.perf_counter() - start, 2)}))
            print(f"[eval] {q['id']} error: {str(e)[:120]}")
            if len(pending) == MAX_CONSECUTIVE_ERRORS:
                raise SystemExit(f"{MAX_CONSECUTIVE_ERRORS} errors in a row (quota or outage?): "
                                 "stopped without saving them. Resume later with the same --name.")
            time.sleep(PAUSE)
            continue
        for qid, res in pending:
            run["results"][qid] = res
        pending = []
        run["results"][q["id"]] = {"phase": r.phase, "city": r.city, "language": r.language,
                                   "confidence": r.confidence, "agent": choose_agent(r), "error": None,
                                   "latency_s": round(time.perf_counter() - start, 2)}
        save()
        print(f"{len(run['results'])}/{len(qs)}  {q['id']}  {r.phase}")
        time.sleep(PAUSE)
    report(qs, run)


if __name__ == "__main__":
    main()
