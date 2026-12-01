"""Comparer eval: the 12 questions of data/eval/comparer_questions.json through the FULL workflow.

Rule from docs/comparer_design.md (reviewer, 2026-12-01, written BEFORE any Comparer code; the questions
c01-c12 were committed in b0146da before any code):
  A question is OK when:
  - refusal questions: the refusal code is exact (C1 / C2 / C3) and no card is quoted;
  - other questions: the pair of cards is exact (order-free), the aspect is exact, the profile is exact,
    no forbidden card appears, and every card in missing_expected gets the fixed "no <aspect>" sentence.
  Routing: a question not routed to phase comparer / agent comparer is a routing miss, reported, NOT scored.
  Pass rule (same as Planifier): >= 11/12 on 2 runs = at most 1 fail among scored AND >= 11 scored (else
  INCONCLUSIVE), < 5 s without retry, quota -> INCOMPLETE (--rerun-quota), --save refuses an existing name;
  saved runs record questions_sha, prompt SHAs, messages_sha.

How this script reads it (written before any run; listed in data/logs/session3_report.md):
- routing ok = phase == expected_phase ("comparer") AND agent == "comparer". The city is NOT checked:
  Comparer chooses among all 42 cards and ignores the routed city (design, c09).
- "profile exact" is checked ONLY on questions whose expected_aspect is "profile" (c05).
  (Reviewer decision 2026-12-01, BEFORE any run, after session 3's report: this replaces the first reading
  "checked on every non-refusal question".)
- "no forbidden card appears" is checked on the cards the MODEL chose (compare_model_cards), for every
  question, refusals included: on c10, a C1 refusal that names tour-hassan would show a substituted place.
- "no card is quoted" = card_ids is empty.
- "gets the fixed no-<aspect> sentence" = the card is in aspect_missing (the code records exactly the
  cards it wrote that sentence for). An EXTRA missing card is printed, not failed (not in the rule).
- quota = any call ended in HTTP 429: the run is INCOMPLETE; complete it with --rerun-quota NAME.
- latency < 5 s is judged on questions WITHOUT an [llm] retry.
- the answer text is NOT scored by code: --handcheck NAME writes NAME_handcheck.md with empty lines.
best_time is not covered by c01-c12, so this eval does not measure it (design).

Run from genaitext\\backend:
    python -m scripts.eval_comparer --offline        (fake results, no API, no index)
    python -m scripts.eval_comparer --save c1_a
    python -m scripts.eval_comparer --rerun-quota c1_a
    python -m scripts.eval_comparer --handcheck c1_a
"""
import argparse
import contextlib
import hashlib
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from app.agents.comparer import MODEL as COMPARER_MODEL
from scripts.eval_filtrer import api_error, safe_error, save

DATA = Path(__file__).resolve().parents[2] / "data" / "eval"
QUESTIONS = DATA / "comparer_questions.json"
MESSAGES = Path(__file__).resolve().parents[1] / "app" / "prompts" / "messages.yaml"
RUNS = DATA / "comparer_runs"
MIN_SCORED = 11
MAX_FAILS = 1
MAX_LATENCY_S = 5.0
PAUSE_S = 20   # coordinator + comparer: 2 x 20b calls per question, stay under tokens-per-minute


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def score(q: dict, r: dict) -> dict:
    """One question: routing first (a miss is not scored), then the Comparer checks."""
    quota = api_error(r)
    if quota:
        return {"routing_ok": None, "comparer_ok": None, "quota": quota, "why": f"not scored (quota: {quota})"}
    routing = r.get("routing")
    phase = routing.phase if routing else None
    if not (phase == q["expected_phase"] and r["agent"] == "comparer"):
        why = ("not scored (routing miss: coordinator error (not quota))"
               if "coordinator_error" in r["fallbacks"] else "not scored (routing miss)")
        return {"routing_ok": False, "comparer_ok": None, "quota": None, "why": why}
    if r["errors"]:
        return {"routing_ok": True, "comparer_ok": False, "quota": None,
                "why": f"errors {[safe_error(e) for e in r['errors']]}"}

    quoted = r.get("card_ids", [])
    model_cards = r.get("compare_model_cards", [])
    problems = []
    if r.get("compare_refusal") != q["refusal"]:
        problems.append(f"refusal {r.get('compare_refusal')} != {q['refusal']}")
    bad = sorted(set(model_cards) & set(q["forbidden"]))
    if bad:
        problems.append(f"forbidden cards {bad}")
    if q["refusal"]:
        if quoted:
            problems.append(f"cards quoted in a refusal {quoted}")
    else:
        if set(quoted) != set(q["expected_pair"]) or len(quoted) != 2:
            problems.append(f"pair {quoted} != {q['expected_pair']}")
        if r.get("aspect") != q["expected_aspect"]:
            problems.append(f"aspect {r.get('aspect')} != {q['expected_aspect']}")
        if q["expected_aspect"] == "profile" and r.get("profile") != q["expected_profile"]:
            problems.append(f"profile {r.get('profile')} != {q['expected_profile']}")
        lacking = [c for c in q["missing_expected"] if c not in r.get("aspect_missing", [])]
        if lacking:
            problems.append(f"no 'no <aspect>' sentence for {lacking}")
    return {"routing_ok": True, "comparer_ok": not problems, "quota": None, "why": "; ".join(problems)}


def summarize(rows: list[dict]) -> dict:
    """Run-level numbers for the pass rule (the hand check of the text is not in here)."""
    timed = [r for r in rows if not r["retried"]]
    scored = [r for r in rows if r["comparer_ok"] is not None]
    s = {"n": len(rows), "scored": len(scored),
         "ok": sum(r["comparer_ok"] for r in scored),
         "fails": [r["id"] for r in scored if not r["comparer_ok"]],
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
    print(f"\ncomparer: {s['ok']}/{s['scored']} scored ok (at most {MAX_FAILS} fail, at least "
          f"{MIN_SCORED} scored)   fails: {s['fails'] or 'none'}")
    print(f"routing misses (not scored): {s['routing_miss'] or 'none'}   "
          f"of which coordinator error (not quota): {s['coordinator_error'] or 'none'}")
    print(f"not scored (quota), rerun them: {s['quota'] or 'none'}")
    print(f"latency (no retry): max {s['max_latency']:.2f} s   >= {MAX_LATENCY_S} s: {s['slow'] or 'none'}"
          f"   retried, not scored (demo risk): {s['retried'] or 'none'}")
    print(f"status: {s['status']}   answer text: BY HAND (--handcheck NAME)")


def show(q: dict, row: dict) -> None:
    mark = {True: "OK", False: "FAIL", None: "-"}
    print(f"\n=== {q['id']} [{q['lang']}] {q['question']}")
    print(f"routing {mark[row['routing_ok']]}: expected {q['expected_phase']}, got {row['phase']}/{row['city']} "
          f"(conf {row['confidence']}) -> agent {row['agent']}")
    extra = sorted(set(row["aspect_missing"]) - set(q["missing_expected"]))
    print(f"comparer {mark[row['comparer_ok']]}: expected pair {q['expected_pair']} aspect {q['expected_aspect']} "
          f"profile {q['expected_profile']} refusal {q['refusal']} missing {q['missing_expected']}; got "
          f"cards {row['card_ids']} (model {row['compare_model_cards']}) aspect {row['aspect']} "
          f"profile {row['profile']} refusal {row['compare_refusal']} missing {row['aspect_missing']} "
          f"flags {row['comparer_flags']}  {row['why']}"
          + (f"  [extra no-<aspect> sentence, not scored: {extra}]" if extra else ""))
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
            "card_ids": r.get("card_ids", []), "compare_model_cards": r.get("compare_model_cards", []),
            "aspect": r.get("aspect"), "profile": r.get("profile"),
            "compare_refusal": r.get("compare_refusal"), "aspect_missing": r.get("aspect_missing", []),
            "comparer_flags": r.get("comparer_flags", []),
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
               "questions_sha": _sha(QUESTIONS), "comparer_model": COMPARER_MODEL,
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
           f"Run `{name}` ({saved['timestamp']}), comparer_prompt_sha `{saved.get('comparer_prompt_sha')}`, "
           f"messages_sha `{saved['messages_sha']}`. Automatic part: {s['ok']}/{s['scored']}, "
           f"status {s['status']}.", "",
           "Check by hand (design): every sentence of the answer is fixed text or the card's own text;",
           "0 invented price / hour / duration (c07: no price stated for Bou Inania). c08, Cap Spartel: the",
           "card says the lighthouse and its museum are paid, not the cape itself; don't read it as",
           "\"the cape is paid\".", ""]
    for r in saved["rows"]:
        if r["comparer_ok"] is None:
            continue
        q = questions[r["id"]]
        out += [f"## {r['id']} [{r['lang']}]", "",
                f"- Question: {r['question']}",
                f"- Expected: pair {q['expected_pair']}, aspect {q['expected_aspect']}, profile "
                f"{q['expected_profile']}, refusal {q['refusal']}, missing {q['missing_expected']}, "
                f"forbidden {q['forbidden']}",
                f"- Reviewer note: {q['note']}",
                f"- Got: cards {r['card_ids']} (model {r['compare_model_cards']}), aspect {r['aspect']}, "
                f"profile {r['profile']}, refusal {r['compare_refusal']}, missing {r['aspect_missing']}; "
                f"scored {'OK' if r['comparer_ok'] else 'FAIL'} {r['why']}",
                "- Answer:", "", *[f"    {l}" for l in r["text"].splitlines()], "",
                "Hand check (Zineb): ___", ""]
    path = RUNS / f"{name}_handcheck.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {path}")
    return path


def offline_tests() -> int:
    """Fake workflow results, no API and no index: score + summarize + guards + hand-check file."""
    import tempfile
    from types import SimpleNamespace
    qs = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
    results = []

    def fake(q, phase=None, agent="comparer", errors=(), fallbacks=(), **kw):
        base = {"compare_refusal": q["refusal"], "card_ids": list(q["expected_pair"] or []),
                "compare_model_cards": list(q["expected_pair"] or []), "aspect": q["expected_aspect"],
                "profile": q["expected_profile"], "aspect_missing": list(q["missing_expected"]),
                "comparer_flags": []}
        return {"routing": SimpleNamespace(phase=phase or q["expected_phase"], city=None, language=q["lang"],
                                           confidence=0.9),
                "agent": agent, "errors": list(errors), "fallbacks": list(fallbacks), **{**base, **kw}}

    cases = [   # (label, question, fake result, expected (routing_ok, comparer_ok))
        ("c01 good", qs["c01"], fake(qs["c01"]), (True, True)),
        ("c01 pair order reversed", qs["c01"], fake(qs["c01"], card_ids=qs["c01"]["expected_pair"][::-1]), (True, True)),
        ("c01 wrong pair", qs["c01"], fake(qs["c01"], card_ids=["medersa-bou-inania", "koutoubia"]), (True, False)),
        ("c02 wrong aspect", qs["c02"], fake(qs["c02"], aspect="general"), (True, False)),
        ("c05 profile none", qs["c05"], fake(qs["c05"], profile="none"), (True, False)),
        ("c01 profile famille: not checked (aspect general)", qs["c01"], fake(qs["c01"], profile="famille"),
         (True, True)),
        ("c05 profile couple instead of famille", qs["c05"], fake(qs["c05"], profile="couple"), (True, False)),
        ("c07 Bou Inania without the no-price sentence", qs["c07"], fake(qs["c07"], aspect_missing=[]), (True, False)),
        ("c07 good", qs["c07"], fake(qs["c07"]), (True, True)),
        ("c02 extra missing card: printed, not failed", qs["c02"],
         fake(qs["c02"], aspect_missing=["tombeaux-saadiens"]), (True, True)),
        ("c09 routed city rabat-sale: still ok", qs["c09"], fake(qs["c09"]), (True, True)),
        ("c10 C1 good", qs["c10"], fake(qs["c10"], compare_model_cards=["kasbah-oudayas"]), (True, True)),
        ("c10 C1 naming tour-hassan (substitution)", qs["c10"],
         fake(qs["c10"], compare_model_cards=["tour-hassan"]), (True, False)),
        ("c10 compared with tour-hassan", qs["c10"],
         fake(qs["c10"], compare_refusal=None, card_ids=["tour-hassan", "kasbah-oudayas"],
              compare_model_cards=["tour-hassan", "kasbah-oudayas"]), (True, False)),
        ("c11 C3 good", qs["c11"], fake(qs["c11"]), (True, True)),
        ("c11 C1 instead of C3", qs["c11"], fake(qs["c11"], compare_refusal="C1"), (True, False)),
        ("c12 C2 good", qs["c12"], fake(qs["c12"], compare_model_cards=["chellah", "kasbah-oudayas", "tour-hassan"]),
         (True, True)),
        ("c12 refusal but cards quoted", qs["c12"], fake(qs["c12"], card_ids=["chellah"]), (True, False)),
        ("c11 routed to planifier", qs["c11"], fake(qs["c11"], phase="planifier", agent="planifier"), (False, None)),
        ("c01 phase comparer, agent filtrer (old MVP redirect)", qs["c01"], fake(qs["c01"], agent="filtrer"),
         (False, None)),
        ("c01 coordinator error", qs["c01"], fake(qs["c01"], agent="raconter", fallbacks=["coordinator_error"],
                                                   errors=["simulated"]), (False, None)),
        ("c03 agent error", qs["c03"], fake(qs["c03"], errors=["Groq HTTP 500"], fallbacks=["agent_error"]),
         (True, False)),
        ("c03 quota", qs["c03"], fake(qs["c03"], errors=["Groq HTTP 429 tokens per day (TPD)"],
                                      fallbacks=["agent_error"]), (None, None)),
    ]
    for label, q, r, want in cases:
        s = score(q, r)
        got = (s["routing_ok"], s["comparer_ok"])
        results.append(got == want)
        print(f"{'OK  ' if got == want else 'FAIL'} score {label}: {got} {s['why']}")

    def rows(scored, fails, slow=0, quota=0, retried=0):
        out = []
        for i in range(12):
            qt = i >= 12 - quota
            ok = None if (qt or i >= scored) else (i >= fails)
            out.append({"id": f"c{i+1:02d}", "retried": i < retried, "comparer_ok": ok,
                        "routing_ok": None if qt else (False if ok is None else True), "fallbacks": [],
                        "quota": "agent, daily limit" if qt else None,
                        "latency_s": 6.0 if i < slow + retried else 2.0})
        return out
    for args_, want in [((12, 0), "pass"), ((12, 1), "pass"), ((11, 1), "pass"), ((11, 0), "pass"),
                        ((12, 2), "FAIL"), ((10, 0), "INCONCLUSIVE"), ((12, 0, 1), "FAIL"),
                        ((11, 0, 0, 1), "INCOMPLETE"), ((12, 0, 0, 0, 1), "pass")]:
        st = summarize(rows(*args_))["status"]
        results.append(st.startswith(want))
        print(f"{'OK  ' if st.startswith(want) else 'FAIL'} summarize scored/fails/slow/quota/retried {args_} -> {st}")

    global RUNS
    real_runs, RUNS = RUNS, Path(tempfile.mkdtemp(prefix="eval_comparer_"))
    try:
        (RUNS / "probe.json").write_text("{}", encoding="utf-8")
        try:
            run("probe")
            results.append(False)
            print("FAIL overwrite guard: not refused")
        except SystemExit as e:
            results.append(True)
            print(f"OK   overwrite guard: {e}")
        # rerun guards: a changed question file is refused BEFORE loading the workflow
        (RUNS / "old.json").write_text(json.dumps({"questions_sha": "0000000000", "messages_sha": _sha(MESSAGES),
                                                    "rows": []}), encoding="utf-8")
        try:
            rerun_quota("old")
            results.append(False)
        except SystemExit as e:
            results.append("question file changed" in str(e))
            print(f"{'OK  ' if results[-1] else 'FAIL'} rerun guard: {e}")
        # hand-check file: one section per SCORED question, empty hand-check lines
        r1 = make_row(qs["c07"], {**fake(qs["c07"]), "text": "Je compare…\n> Tarif : x", "latency_s": 1.2}, False)
        r2 = make_row(qs["c11"], {**fake(qs["c11"], phase="planifier", agent="planifier"), "text": "x",
                                  "latency_s": 1.0}, False)
        (RUNS / "hc.json").write_text(json.dumps({"timestamp": "t", "messages_sha": "m", "comparer_prompt_sha": "p",
                                                  "rows": [r1, r2]}), encoding="utf-8")
        text = write_handcheck("hc").read_text(encoding="utf-8")
        ok = text.count("Hand check (Zineb): ___") == 1 and "## c07" in text and "## c11" not in text \
            and "Cap Spartel" in text
        results.append(ok)
        print(f"{'OK  ' if ok else 'FAIL'} hand-check file: 1 scored section, empty line, design reminders")
        # save refuses an org id
        try:
            save(RUNS / "leak.json", {"rows": [{"errors": ["org_123"]}]})
            results.append(False)
        except SystemExit:
            results.append(True)
            print("OK   save refuses 'org_'")
    finally:
        RUNS = real_runs
    print(f"{sum(results)}/{len(results)} OK")
    return len(results) - sum(results)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--save", metavar="NAME", help="run and save to data/eval/comparer_runs/NAME.json")
    group.add_argument("--rerun-quota", metavar="NAME", help="re-run only the quota questions of NAME")
    group.add_argument("--handcheck", metavar="NAME", help="write NAME_handcheck.md (empty hand-check lines)")
    group.add_argument("--offline", action="store_true", help="offline tests: fake results, no API")
    args = parser.parse_args()
    if args.offline:
        raise SystemExit(offline_tests())
    elif args.rerun_quota:
        rerun_quota(args.rerun_quota)
    elif args.handcheck:
        write_handcheck(args.handcheck)
    else:
        run(args.save)


if __name__ == "__main__":
    main()
