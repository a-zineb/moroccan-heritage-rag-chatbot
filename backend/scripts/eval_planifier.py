"""Planifier eval: the 12 questions of data/eval/planifier_questions.json through the FULL workflow.

Pass rule, given by Zineb on 2026-12-01 (session instructions) BEFORE any Planifier run; the
questions p01-p12 were written by a reviewer before any Planifier code (d9f1767):
  ≥ 11/12 on BOTH runs (duration and profile exact, 0 forbidden stop, stops within max_stops,
  refusal correct), < 5 s without retry, quota -> INCOMPLETE, routing misses reported separately.

How this script applies it (same readings as eval_verifier, written before any run):
- routing ok = phase == expected_phase AND agent planifier AND city in {city, city_alt}.
  p12 expects phase decomposer: it reaches Planifier through the MVP redirect decomposer -> planifier.
  p10: city null OR tangier.
- a routing miss or a quota question is not scored; "≥ 11/12" means at most 1 fail among the scored
  questions and at least 11 scored, otherwise INCONCLUSIVE (rerun), never a pass.
- question ok = ALL of: duration == expected_duration; profile == expected_profile;
  refusal == expected refusal (None when a plan is expected); no stop in forbidden;
  len(stops) <= max_stops (0 for a refusal).
- quota = any call ended in HTTP 429: the run is INCOMPLETE; complete it with --rerun-quota NAME.
- latency < 5 s is judged on questions WITHOUT an [llm] retry.
- the answer text (intro, "only n places", default-duration sentence...) is NOT scored by code:
  it is printed and written to NAME_handcheck.md for the hand check.
Saved runs record questions_sha, the prompt SHAs and messages_sha; --save refuses an existing
NAME.json (before any API call); a save containing "org_" is refused (eval_filtrer.save).

Needs these workflow state keys (added when Planifier is wired): plan_refusal, duration, profile,
stops, days, planifier_flags.

Run from genaitext\\backend:
    python -m scripts.eval_planifier --offline        (fake results, no API, no index)
    python -m scripts.eval_planifier --save p1_a
    python -m scripts.eval_planifier --rerun-quota p1_a
    python -m scripts.eval_planifier --handcheck p1_a  (writes p1_a_handcheck.md, empty hand-check lines)
"""
import argparse
import contextlib
import hashlib
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from app.agents.planifier import MODEL as PLANIFIER_MODEL
from scripts.eval_filtrer import api_error, safe_error, save

DATA = Path(__file__).resolve().parents[2] / "data" / "eval"
QUESTIONS = DATA / "planifier_questions.json"
MESSAGES = Path(__file__).resolve().parents[1] / "app" / "prompts" / "messages.yaml"
RUNS = DATA / "planifier_runs"
MIN_SCORED = 11
MAX_FAILS = 1
MAX_LATENCY_S = 5.0
PAUSE_S = 20   # coordinator + planifier: 2 x 20b calls per question, stay under tokens-per-minute


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def score(q: dict, r: dict) -> dict:
    """One question: routing first (a miss is not scored), then the 5 Planifier checks."""
    quota = api_error(r)
    if quota:
        return {"routing_ok": None, "planifier_ok": None, "quota": quota,
                "why": f"not scored (quota: {quota})"}
    routing = r.get("routing")
    phase, city = (routing.phase, routing.city) if routing else (None, None)
    allowed = {q["city"]} | ({q["city_alt"]} if q["city_alt"] else set())
    if not (phase == q["expected_phase"] and city in allowed and r["agent"] == "planifier"):
        why = ("not scored (routing miss: coordinator error (not quota))"
               if "coordinator_error" in r["fallbacks"] else "not scored (routing miss)")
        return {"routing_ok": False, "planifier_ok": None, "quota": None, "why": why}
    if r["errors"]:
        return {"routing_ok": True, "planifier_ok": False, "quota": None,
                "why": f"errors {[safe_error(e) for e in r['errors']]}"}

    stops = r.get("stops", [])
    problems = []
    if r.get("duration") != q["expected_duration"]:
        problems.append(f"duration {r.get('duration')} != {q['expected_duration']}")
    if r.get("profile") != q["expected_profile"]:
        problems.append(f"profile {r.get('profile')} != {q['expected_profile']}")
    if r.get("plan_refusal") != q["refusal"]:
        problems.append(f"refusal {r.get('plan_refusal')} != {q['refusal']}")
    bad = [s for s in stops if s in q["forbidden"]]
    if bad:
        problems.append(f"forbidden stops {bad}")
    if len(stops) > q["max_stops"]:
        problems.append(f"{len(stops)} stops > max {q['max_stops']}")
    return {"routing_ok": True, "planifier_ok": not problems, "quota": None, "why": "; ".join(problems)}


def summarize(rows: list[dict]) -> dict:
    """Run-level numbers for the pass rule (the hand check of the text is not in here)."""
    timed = [r for r in rows if not r["retried"]]
    scored = [r for r in rows if r["planifier_ok"] is not None]
    s = {"n": len(rows), "scored": len(scored),
         "ok": sum(r["planifier_ok"] for r in scored),
         "fails": [r["id"] for r in scored if not r["planifier_ok"]],
         "routing_miss": [r["id"] for r in rows if r["routing_ok"] is False],
         "coordinator_error": [r["id"] for r in rows
                               if r["routing_ok"] is False and "coordinator_error" in r["fallbacks"]],
         "quota": [f"{r['id']} ({r['quota']})" for r in rows if r["quota"]],
         "max_latency": max((r["latency_s"] for r in timed), default=0.0),
         "slow": [r["id"] for r in timed if r["latency_s"] >= MAX_LATENCY_S],
         "retried": [r["id"] for r in rows if r["retried"]]}
    if s["quota"]:
        s["status"] = "INCOMPLETE (quota questions: complete it with --rerun-quota NAME)"
    elif s["scored"] < MIN_SCORED:
        s["status"] = f"INCONCLUSIVE (only {s['scored']} scored, need {MIN_SCORED}: rerun)"
    elif len(s["fails"]) > MAX_FAILS or s["slow"]:
        s["status"] = "FAIL"
    else:
        s["status"] = "pass (before the hand check)"
    return s


def print_summary(s: dict) -> None:
    print(f"\nplanifier: {s['ok']}/{s['scored']} scored ok (at most {MAX_FAILS} fail, at least "
          f"{MIN_SCORED} scored)   fails: {s['fails'] or 'none'}")
    print(f"routing misses (not scored): {s['routing_miss'] or 'none'}   "
          f"of which coordinator error (not quota): {s['coordinator_error'] or 'none'}")
    print(f"not scored (quota), rerun them: {s['quota'] or 'none'}")
    print(f"latency (no retry): max {s['max_latency']:.2f} s   >= {MAX_LATENCY_S} s: {s['slow'] or 'none'}"
          f"   retried, not scored (demo risk): {s['retried'] or 'none'}")
    print(f"status: {s['status']}   answer text: BY HAND, from the answers above")


def show(q: dict, row: dict) -> None:
    mark = {True: "OK", False: "FAIL", None: "-"}
    print(f"\n=== {q['id']} [{q['lang']}] {q['question']}")
    print(f"routing {mark[row['routing_ok']]}: expected {q['expected_phase']}/{q['city']}"
          f"{' or ' + q['city_alt'] if q['city_alt'] else ''}, got {row['phase']}/{row['city']} "
          f"(conf {row['confidence']}) -> agent {row['agent']}")
    print(f"planifier {mark[row['planifier_ok']]}: expected {q['expected_duration']}/{q['expected_profile']} "
          f"refusal {q['refusal']} max {q['max_stops']} forbidden {q['forbidden']}; got "
          f"{row['duration']}/{row['profile']} refusal {row['plan_refusal']} stops {row['stops']} "
          f"flags {row['planifier_flags']}  {row['why']}")
    print(f"latency {row['latency_s']} s{'  (includes an [llm] retry wait: not scored)' if row['retried'] else ''}")
    print("--- answer (hand check) ---")
    print(row["text"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_row(q: dict, r: dict, retried: bool) -> dict:
    """One workflow result -> one saved row (errors in short form only)."""
    routing = r.get("routing")
    return {"id": q["id"], "question": q["question"], "lang": q["lang"],
            "phase": routing.phase if routing else None,
            "city": routing.city if routing else None,
            "language": routing.language if routing else None,
            "confidence": routing.confidence if routing else None,
            "agent": r["agent"], "fallbacks": r["fallbacks"],
            "errors": [safe_error(e) for e in r["errors"]],
            "duration": r.get("duration"), "profile": r.get("profile"),
            "plan_refusal": r.get("plan_refusal"), "stops": r.get("stops", []),
            "days": r.get("days", []), "planifier_flags": r.get("planifier_flags", []),
            "text": r["text"], "latency_s": r["latency_s"], "retried": retried, **score(q, r)}


def _ask(wf, q: dict) -> dict:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):   # catch the client's "[llm] ... retry" lines
        r = wf.run(q["question"])
    print(buf.getvalue(), end="")
    row = make_row(q, r, "[llm]" in buf.getvalue())
    show(q, row)
    return row


def run(name: str) -> None:
    out = RUNS / f"{name}.json"
    if out.exists():                          # before any API call: no quota spent on a lost run
        raise SystemExit(f"NOT run: {out} already exists (choose another name; "
                         f"--rerun-quota {name} completes an existing run)")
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
    save(out, {"name": name, "timestamp": _now(), "questions_file": QUESTIONS.name,
               "questions_sha": _sha(QUESTIONS), "planifier_model": PLANIFIER_MODEL,
               **wf.prompt_shas, "messages_sha": _sha(MESSAGES), "rows": rows})


def rerun_quota(name: str) -> None:
    """Re-run ONLY the quota questions of a saved run (same questions, prompts and messages)."""
    path = RUNS / f"{name}.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    if saved["questions_sha"] != _sha(QUESTIONS):
        raise SystemExit("the question file changed since this run: rerun it entirely")
    if saved["messages_sha"] != _sha(MESSAGES):
        raise SystemExit("messages.yaml changed since this run: rerun it entirely")
    todo = [i for i, r in enumerate(saved["rows"]) if r["quota"]]
    if not todo:
        print(f"{name}: no quota questions, nothing to rerun")
        return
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
                time.sleep(PAUSE_S)
            saved["rows"][i] = _ask(wf, questions[saved["rows"][i]["id"]])
    finally:
        wf.raconter.retriever.client.close()
    saved.setdefault("reruns", []).append({"timestamp": _now(), "ids": ids})
    print_summary(summarize(saved["rows"]))
    save(path, saved)


def write_handcheck(name: str) -> Path:
    """NAME_handcheck.md: every scored question with its answer and an EMPTY hand-check line."""
    saved = json.loads((RUNS / f"{name}.json").read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
    s = summarize(saved["rows"])
    out = [f"# {name}: hand check (to fill in by Zineb)", "",
           f"Run `{name}` ({saved['timestamp']}), planifier_prompt_sha `{saved.get('planifier_prompt_sha')}`, "
           f"messages_sha `{saved['messages_sha']}`. Automatic part: {s['ok']}/{s['scored']}, "
           f"status {s['status']}.", "",
           "Check by hand: is every sentence of the answer either fixed text or the card's own text, and does",
           "it say what the question's note expects (e.g. \"only n places\", default duration)?", ""]
    for r in saved["rows"]:
        if r["planifier_ok"] is None:
            continue
        q = questions[r["id"]]
        out += [f"## {r['id']} [{r['lang']}]", "",
                f"- Question: {r['question']}",
                f"- Expected: {q['expected_duration']} / {q['expected_profile']}, refusal {q['refusal']}, "
                f"max {q['max_stops']} stops, forbidden {q['forbidden']}",
                f"- Reviewer note: {q['note']}",
                f"- Got: {r['duration']} / {r['profile']}, refusal {r['plan_refusal']}, stops {r['stops']}, "
                f"flags {r['planifier_flags']}; scored {'OK' if r['planifier_ok'] else 'FAIL'} {r['why']}",
                "- Answer:", "", *[f"    {l}" for l in r["text"].splitlines()], "",
                "Hand check (Zineb): ___", ""]
    path = RUNS / f"{name}_handcheck.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {path}")
    return path


def offline_tests() -> None:
    """Fake workflow results, no API and no index: score + summarize + the overwrite guard."""
    from types import SimpleNamespace
    qs = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}

    def fake(q, phase=None, city="same", agent="planifier", errors=(), fallbacks=(), **kw):
        routing = SimpleNamespace(phase=phase or q["expected_phase"],
                                  city=q["city"] if city == "same" else city)
        base = {"duration": q["expected_duration"], "profile": q["expected_profile"],
                "plan_refusal": q["refusal"], "stops": []}
        return {"routing": routing, "agent": agent, "errors": list(errors),
                "fallbacks": list(fallbacks), **{**base, **kw}}

    cases = [   # (name, question, fake result, expected (routing_ok, planifier_ok))
        ("p01 good plan", qs["p01"], fake(qs["p01"], stops=["medina-fes", "bab-boujloud"]), (True, True)),
        ("p01 6 stops > 5", qs["p01"], fake(qs["p01"], stops=list("abcdef")), (True, False)),
        ("p02 forbidden akchour", qs["p02"], fake(qs["p02"], stops=["ras-el-maa", "akchour"]), (True, False)),
        ("p03 wrong profile", qs["p03"], fake(qs["p03"], profile="none", stops=["medina-tanger"]), (True, False)),
        ("p08 wrong duration", qs["p08"], fake(qs["p08"], duration="one_day", stops=["medina-tanger"]), (True, False)),
        ("p09 P1 refusal", qs["p09"], fake(qs["p09"]), (True, True)),
        ("p09 plan instead of P1", qs["p09"], fake(qs["p09"], plan_refusal=None), (True, False)),
        ("p10 city tangier (alt)", qs["p10"], fake(qs["p10"], city="tangier"), (True, True)),
        ("p12 decomposer -> planifier", qs["p12"], fake(qs["p12"]), (True, True)),
        ("p12 agent raconter (not built)", qs["p12"], fake(qs["p12"], agent="raconter"), (False, None)),
        ("p05 wrong city", qs["p05"], fake(qs["p05"], city="tangier"), (False, None)),
        ("p04 agent error", qs["p04"], fake(qs["p04"], errors=["Groq HTTP 500"]), (True, False)),
        ("p04 quota", qs["p04"], fake(qs["p04"], errors=["Groq HTTP 429 tokens per day (TPD)"],
                                      fallbacks=["agent_error"]), (None, None)),
    ]
    for label, q, r, want in cases:
        s = score(q, r)
        got = (s["routing_ok"], s["planifier_ok"])
        print(f"{'OK  ' if got == want else 'FAIL'} score {label}: {got} {s['why']}")

    def rows(scored, fails, slow=0, quota=0):
        out = []
        for i in range(12):
            q = i >= 12 - quota
            ok = None if (q or i >= scored) else (i >= fails)
            out.append({"id": f"p{i+1:02d}", "retried": False, "planifier_ok": ok,
                        "routing_ok": None if q else (False if ok is None else True), "fallbacks": [],
                        "quota": "agent, daily limit" if q else None,
                        "latency_s": 6.0 if i < slow else 2.0})
        return out
    for args_, want in [((12, 0), "pass"), ((12, 1), "pass"), ((11, 1), "pass"), ((12, 2), "FAIL"),
                        ((10, 0), "INCONCLUSIVE"), ((12, 0, 1), "FAIL"), ((11, 0, 0, 1), "INCOMPLETE")]:
        st = summarize(rows(*args_))["status"]
        print(f"{'OK  ' if st.startswith(want) else 'FAIL'} summarize scored/fails/slow/quota {args_} -> {st}")

    # overwrite guard: a probe run file in a fresh system temp folder (outside the project, nothing deleted)
    import tempfile
    global RUNS
    real_runs, RUNS = RUNS, Path(tempfile.mkdtemp(prefix="eval_planifier_"))
    (RUNS / "probe.json").write_text("{}", encoding="utf-8")
    try:
        run("probe")
        print("FAIL overwrite guard: not refused")
    except SystemExit as e:
        print(f"OK   overwrite guard: {e}")
    finally:
        RUNS = real_runs


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--save", metavar="NAME", help="run and save to data/eval/planifier_runs/NAME.json")
    group.add_argument("--rerun-quota", metavar="NAME", help="re-run only the quota questions of NAME")
    group.add_argument("--handcheck", metavar="NAME", help="write NAME_handcheck.md (empty hand-check lines)")
    group.add_argument("--offline", action="store_true", help="offline tests: fake results, no API")
    args = parser.parse_args()
    if args.offline:
        offline_tests()
    elif args.rerun_quota:
        rerun_quota(args.rerun_quota)
    elif args.handcheck:
        write_handcheck(args.handcheck)
    else:
        run(args.save)


if __name__ == "__main__":
    main()
