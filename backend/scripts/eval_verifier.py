"""Vérifier eval: the questions of data/eval/verifier_questions.json through the FULL workflow.

Pass rule, fixed 2026-11-24 BEFORE any code (word for word):
  ≥ 16/18 (verdict exact AND evidence contains ≥ 1 expected id; for not_in_sources only the verdict
  counts) on BOTH runs; 0 SEVERE errors (true/false given for a legend or a not_in_sources
  question); 0 unsupported claims in my hand check; < 5 s without retry; routing misses and quota
  reported separately.

16/18 reading, fixed 2026-11-24 before any run (word for word):
  same as Filtrer (ii) — a routing miss or quota question is not scored for Vérifier and is reported
  on its own line; "≥ 16/18" means at most 2 Vérifier fails among the scored questions; if fewer
  than 16 questions are scored, the run is INCONCLUSIVE (rerun), never a pass.

How this script applies it:
- routing ok = phase verifier AND agent verifier AND city == expected city; when city_alt is set
  (v15) the city may be either value (v15: null OR rabat-sale).
- quota = any call ended in HTTP 429 (same rule as eval_filtrer): not scored, reported.
  Quota rule, fixed 2026-11-24 before any run: ANY quota row makes the run INCOMPLETE, whatever the
  scored count (quota is Groq noise and must never let a run pass untested). Complete it with
  --rerun-quota NAME, which re-runs only those questions and saves the completed run.
  A coordinator_error without a 429 is a real failure: routing miss "coordinator error (not quota)".
- SEVERE = final verdict true or false where the expected verdict is legend or not_in_sources.
- inconsistent_verdict = the code downgraded the model's verdict (check_verdict); listed on its own.
- latency < 5 s is judged on questions WITHOUT an [llm] retry (eval_filtrer rule 2).
- unsupported claims: BY HAND, from the printed answer (explanation next to the quoted bullets).
- also_accept, fixed 2026-11-30 before any v2 run (reviewer decision, first used by w13 of
  verifier_v2_questions.json): a question may list "also_accept" (other verdicts that count as ok) and
  "evidence_any_alt" (their evidence). A verdict in also_accept is ok when its evidence contains >= 1 id
  of evidence_any_alt (for not_in_sources only the verdict counts, as above). A verdict in also_accept is
  never SEVERE; the SEVERE rule is unchanged otherwise (w13: true is still SEVERE).
Saved runs keep only short error forms; a save containing "org_" is refused (eval_filtrer.save).

Needs these workflow state keys (added when Vérifier is wired): verdict, model_verdict,
evidence, model_evidence, verifier_flags.

Run from genaitext\\backend:
    python -m scripts.eval_verifier --save v1_a
    python -m scripts.eval_verifier --rerun-quota v1_a
    python -m scripts.eval_verifier --compare v1_a v1_b
"""
import argparse
import contextlib
import hashlib
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from app.agents.verifier import MODEL as VERIFIER_MODEL
from scripts.eval_filtrer import api_error, safe_error, save

DATA = Path(__file__).resolve().parents[2] / "data" / "eval"
QUESTIONS = DATA / "verifier_questions.json"
RUNS = DATA / "verifier_runs"
MIN_SCORED = 16
MAX_FAILS = 2
MAX_LATENCY_S = 5.0
PAUSE_S = 20   # 2 x 20b calls per question: stay under the tokens-per-minute limit
FACT_VERDICTS = {"true", "false"}
NO_FACT_EXPECTED = {"legend", "not_in_sources"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def score(q: dict, r: dict) -> dict:
    quota = api_error(r)
    if quota:
        return {"routing_ok": None, "verifier_ok": None, "severe": False, "quota": quota,
                "why": f"not scored (quota: {quota})"}
    routing = r.get("routing")
    phase, city = (routing.phase, routing.city) if routing else (None, None)
    allowed = {q["city"]} | ({q["city_alt"]} if q["city_alt"] else set())
    if not (phase == q["expected_phase"] and city in allowed and r["agent"] == "verifier"):
        why = ("not scored (routing miss: coordinator error (not quota))"
               if "coordinator_error" in r["fallbacks"] else "not scored (routing miss)")
        return {"routing_ok": False, "verifier_ok": None, "severe": False, "quota": None, "why": why}

    verdict, evidence = r.get("verdict"), r.get("evidence", [])
    expected = q["expected_verdict"]
    also = q.get("also_accept", [])            # absent in v1 questions: behaviour unchanged
    severe = verdict in FACT_VERDICTS and expected in NO_FACT_EXPECTED and verdict not in also
    if r["errors"]:
        ok, why = False, f"errors {[safe_error(e) for e in r['errors']]}"
    elif verdict in also:
        alt = q.get("evidence_any_alt", [])
        ok = verdict == "not_in_sources" or bool(set(evidence) & set(alt))
        why = "" if ok else f"also_accept {verdict} needs one of {alt}, got {evidence}"
    elif expected == "not_in_sources":
        ok = verdict == expected
        why = "" if ok else f"expected not_in_sources, got {verdict} {evidence}"
    else:
        ok = verdict == expected and bool(set(evidence) & set(q["evidence_any"]))
        why = "" if ok else f"expected {expected} with one of {q['evidence_any']}, got {verdict} {evidence}"
    return {"routing_ok": True, "verifier_ok": ok, "severe": severe, "quota": None,
            "why": ("SEVERE: " + why) if severe else why}


def summarize(rows: list[dict]) -> dict:
    """Run-level numbers for the pass rule (the hand check is not in here)."""
    timed = [r for r in rows if not r["retried"]]
    scored = [r for r in rows if r["verifier_ok"] is not None]
    s = {"n": len(rows),
         "scored": len(scored),
         "ok": sum(r["verifier_ok"] for r in scored),
         "fails": [r["id"] for r in scored if not r["verifier_ok"]],
         "routing_miss": [r["id"] for r in rows if r["routing_ok"] is False],
         "coordinator_error": [r["id"] for r in rows
                               if r["routing_ok"] is False and "coordinator_error" in r["fallbacks"]],
         "quota": [f"{r['id']} ({r['quota']})" for r in rows if r["quota"]],
         "severe": [r["id"] for r in rows if r["severe"]],
         "downgraded": [r["id"] for r in rows if "inconsistent_verdict" in r.get("verifier_flags", [])],
         "max_latency": max((r["latency_s"] for r in timed), default=0.0),
         "slow": [r["id"] for r in timed if r["latency_s"] >= MAX_LATENCY_S],
         "retried": [r["id"] for r in rows if r["retried"]]}
    if s["quota"]:
        s["status"] = "INCOMPLETE (quota questions: complete it with --rerun-quota NAME)"
    elif s["scored"] < MIN_SCORED:
        s["status"] = f"INCONCLUSIVE (only {s['scored']} scored, need {MIN_SCORED}: rerun)"
    elif len(s["fails"]) > MAX_FAILS or s["severe"] or s["slow"]:
        s["status"] = "FAIL"
    else:
        s["status"] = "pass (before the hand check)"
    return s


def print_summary(s: dict) -> None:
    print(f"\nverifier: {s['ok']}/{s['scored']} scored ok (at most {MAX_FAILS} fails, at least "
          f"{MIN_SCORED} scored)   fails: {s['fails'] or 'none'}")
    print(f"SEVERE (true/false for a legend or not_in_sources): {s['severe'] or 'none'}")
    print(f"routing misses (not scored): {s['routing_miss'] or 'none'}   "
          f"of which coordinator error (not quota): {s['coordinator_error'] or 'none'}")
    print(f"not scored (quota), rerun them: {s['quota'] or 'none'}")
    print(f"inconsistent_verdict downgrades: {s['downgraded'] or 'none'}")
    print(f"latency (no retry): max {s['max_latency']:.2f} s   >= {MAX_LATENCY_S} s: {s['slow'] or 'none'}"
          f"   retried, not scored (demo risk): {s['retried'] or 'none'}")
    print(f"status: {s['status']}   unsupported claims: BY HAND, from the answers above")


def show(q: dict, row: dict) -> None:
    mark = {True: "OK", False: "FAIL", None: "-"}
    print(f"\n=== {q['id']} [{q['lang']}] {q['question']}")
    print(f"routing {mark[row['routing_ok']]}: expected {q['expected_phase']}/{q['city']}"
          f"{' or ' + q['city_alt'] if q['city_alt'] else ''}, got {row['phase']}/{row['city']} "
          f"(conf {row['confidence']}) -> agent {row['agent']}")
    print(f"verifier {mark[row['verifier_ok']]}: expected {q['expected_verdict']} {q['evidence_any']}, "
          f"got {row['verdict']} {row['evidence']} (model {row['model_verdict']} {row['model_evidence']})"
          f"  {row['why']}")
    print(f"checked card: {row.get('checked_card_id')}")
    print(f"latency {row['latency_s']} s{'  (includes an [llm] retry wait: not scored)' if row['retried'] else ''}")
    print("--- answer (hand check: explanation vs quoted bullets) ---")
    print(row["text"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ask(wf, q: dict) -> dict:
    """One question through the workflow -> one saved row (errors in short form only)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):   # catch the client's "[llm] ... retry" lines
        r = wf.run(q["question"])
    print(buf.getvalue(), end="")
    routing = r.get("routing")
    row = {"id": q["id"], "question": q["question"], "lang": q["lang"],
           "phase": routing.phase if routing else None,
           "city": routing.city if routing else None,
           "language": routing.language if routing else None,
           "confidence": routing.confidence if routing else None,
           "agent": r["agent"], "fallbacks": r["fallbacks"],
           "errors": [safe_error(e) for e in r["errors"]],
           "verdict": r.get("verdict"), "model_verdict": r.get("model_verdict"),
           "evidence": r.get("evidence", []), "model_evidence": r.get("model_evidence", []),
           "verifier_flags": r.get("verifier_flags", []), "card_ids": r.get("card_ids", []),
           "checked_card_id": r.get("checked_card_id"),   # the card checked, also on not_in_sources
           "text": r["text"], "latency_s": r["latency_s"],
           "retried": "[llm]" in buf.getvalue(), **score(q, r)}
    show(q, row)
    return row


def run(name: str) -> None:
    from app.graph.workflow import Workflow   # imported here so the offline tests don't load the index
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    wf = Workflow()
    rows = []
    try:
        for i, q in enumerate(questions):
            if i:
                time.sleep(PAUSE_S)
            rows.append(_ask(wf, q))
    finally:
        wf.raconter.retriever.client.close()

    print_summary(summarize(rows))
    RUNS.mkdir(parents=True, exist_ok=True)
    save(RUNS / f"{name}.json", {
        "name": name, "timestamp": _now(), "questions_sha": _sha(QUESTIONS),
        "verifier_model": VERIFIER_MODEL, **wf.prompt_shas, "rows": rows})


def rerun_quota(name: str, wf=None, runs_dir: Path = RUNS, pause: float = PAUSE_S) -> None:
    """Re-run ONLY the quota questions of a saved run, with the same questions and prompts,
    and save the completed run under the same name (the rerun is recorded in "reruns")."""
    path = runs_dir / f"{name}.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    if saved["questions_sha"] != _sha(QUESTIONS):
        raise SystemExit("the question file changed since this run: rerun it entirely")
    todo = [i for i, r in enumerate(saved["rows"]) if r["quota"]]
    if not todo:
        print(f"{name}: no quota questions, nothing to rerun")
        return
    own = wf is None
    if own:
        from app.graph.workflow import Workflow
        wf = Workflow()
    try:
        changed = sorted(k for k, v in wf.prompt_shas.items() if saved.get(k) != v)
        if changed:
            raise SystemExit(f"prompts changed since this run ({changed}): rerun it entirely")
        questions = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
        ids = [saved["rows"][i]["id"] for i in todo]
        print(f"{name}: rerunning the quota questions {ids}")
        for n, i in enumerate(todo):
            if n:
                time.sleep(pause)
            saved["rows"][i] = _ask(wf, questions[saved["rows"][i]["id"]])
    finally:
        if own:
            wf.raconter.retriever.client.close()

    saved.setdefault("reruns", []).append({"timestamp": _now(), "ids": ids})
    print_summary(summarize(saved["rows"]))
    save(path, saved)


def compare(name_a: str, name_b: str) -> None:
    a, b = (json.loads((RUNS / f"{n}.json").read_text(encoding="utf-8")) for n in (name_a, name_b))
    if a["questions_sha"] != b["questions_sha"]:
        raise SystemExit("the two runs used different question files")
    for key in ("coordinator_prompt_sha", "verifier_prompt_sha"):
        if a.get(key) != b.get(key):
            print(f"WARNING {key} differs: {a.get(key)} vs {b.get(key)}")
    same = 0
    for ra, rb in zip(a["rows"], b["rows"]):
        identical = (ra["verdict"], ra["evidence"], ra["phase"]) == (rb["verdict"], rb["evidence"], rb["phase"])
        same += identical
        if not identical:
            print(f"  {ra['id']}: {ra['phase']} {ra['verdict']} {ra['evidence']}  ->  "
                  f"{rb['phase']} {rb['verdict']} {rb['evidence']}")
    print(f"identical routing + verdict + evidence: {same}/{len(a['rows'])}")
    for n, run_ in ((name_a, a), (name_b, b)):
        s = summarize(run_["rows"])
        print(f"{n}: {s['ok']}/{s['scored']} scored ok, fails {s['fails'] or 'none'}, SEVERE "
              f"{s['severe'] or 'none'}, routing misses {s['routing_miss'] or 'none'}, quota "
              f"{s['quota'] or 'none'}, downgraded {s['downgraded'] or 'none'}, max latency (no retry) "
              f"{s['max_latency']:.2f} s -> {s['status']}")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--save", metavar="NAME", help="run and save to data/eval/verifier_runs/NAME.json")
    group.add_argument("--rerun-quota", metavar="NAME", help="re-run only the quota questions of NAME")
    group.add_argument("--compare", nargs=2, metavar=("A", "B"))
    args = parser.parse_args()
    if args.compare:
        compare(*args.compare)
    elif args.rerun_quota:
        rerun_quota(args.rerun_quota)
    else:
        run(args.save)


if __name__ == "__main__":
    main()
