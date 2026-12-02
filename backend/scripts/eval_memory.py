"""Conversation memory eval: the 12 two-turn conversations of data/eval/memory_questions.json, FULL workflow.

Rule from docs/memory_design.md (reviewer, 2026-12-02, written BEFORE any memory code; the questions m01-m12
were committed in faeca97 before any code):
  Turn 1 is sent normally; turn 2 is sent with the same session_id (m12: a NEW session_id).
  - Turn 1 must be answered (agent raconter/filtrer, answered = true); otherwise the conversation is not scored.
  - Turn 2 routing: phase == expected_phase_t2, else a routing miss (reported, NOT scored).
  - Turn 2 OK when: city == expected_city_t2 (when not null), main/checked card == expected_card_t2 (when not
    null), and the inherited flag matches expect_inherited (m08, m09: a new place named -> no inheritance).
  - m12: any inherited flag = SEVERE (memory leaked across sessions).
  Pass rule: >= 11/12 on 2 runs = at most 1 fail among scored AND >= 11 scored (else INCONCLUSIVE), 0 SEVERE,
  < 5 s per turn without retry, quota -> INCOMPLETE (--rerun-quota), --save refuses an existing name; saved
  runs record questions_sha, prompt SHAs, messages_sha.
  Hand check: turn 2's answer is about the expected place and every claim is supported by its card.

How this script reads it (written 2026-12-02 BEFORE any run; listed in data/logs/session5_report.md):
- "city" = the workflow's final routed city for turn 2 (after city_lookup and after inheritance).
- "main/checked card" = card_id for raconter (None on a refusal), checked_card_id for verifier, card_id for
  any other agent (None). A refusal therefore fails a question that expects a card.
- "the inherited flag" = inherited_city (the follow-up flag; inherited_card can only be set with it).
  expect_inherited true -> inherited_city must be true; false -> inherited_city AND inherited_card false.
- m12 (new_session_t2): the SEVERE check (any of the two flags) is applied on EVERY m12 turn 2 that reached the
  workflow, even when the conversation is not scored (a leak is a leak); it also makes m12 a fail when scored.
- "agent raconter/filtrer" for turn 1 = the agent that RAN (state["agent"]).
- quota = any call of either turn ended in HTTP 429: the conversation is not scored and the run INCOMPLETE;
  complete it with --rerun-quota NAME (re-runs the whole conversation, both turns, new session).
- latency < 5 s is judged per turn, on turns WITHOUT an [llm] retry.
- the answer text is NOT scored by code: --handcheck NAME writes NAME_handcheck.md with empty lines.
- the session ids are random (uuid4 hex) and are NOT saved in the run file.

Run from genaitext\\backend:
    python -m scripts.eval_memory --offline        (fake coordinator / agents, real workflow code; no API, no index)
    python -m scripts.eval_memory --save m1_a
    python -m scripts.eval_memory --rerun-quota m1_a
    python -m scripts.eval_memory --handcheck m1_a
"""
import argparse
import contextlib
import hashlib
import io
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from scripts.eval_filtrer import api_error, safe_error, save

DATA = Path(__file__).resolve().parents[2] / "data" / "eval"
QUESTIONS = DATA / "memory_questions.json"
MESSAGES = Path(__file__).resolve().parents[1] / "app" / "prompts" / "messages.yaml"
RUNS = DATA / "memory_runs"
MIN_SCORED = 11
MAX_FAILS = 1
MAX_LATENCY_S = 5.0
PAUSE_S = 20   # coordinator (20b) + agent (often the 120b storyteller) per turn: stay under tokens-per-minute
TURN1_AGENTS = {"raconter", "filtrer"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def turn_card(t: dict) -> str | None:
    """The card scored for a turn: verifier -> checked card, any other agent -> card_id."""
    return t["checked_card_id"] if t["agent"] == "verifier" else t["card_id"]


def score(q: dict, t1: dict, t2: dict) -> dict:
    """One conversation from two saved TURN rows (see make_turn). SEVERE is decided before anything else."""
    severe = bool(q["new_session_t2"] and t2.get("reached") and (t2["inherited_city"] or t2["inherited_card"]))
    base = {"severe": severe}
    quota = t1["quota"] or t2["quota"]
    if quota:
        return {**base, "turn1_ok": None, "routing_ok": None, "memory_ok": None, "quota": quota,
                "why": f"not scored (quota: {quota})"}
    if not (t1["answered"] and t1["agent"] in TURN1_AGENTS):
        return {**base, "turn1_ok": False, "routing_ok": None, "memory_ok": None, "quota": None,
                "why": f"not scored (turn 1 not answered by raconter/filtrer: agent {t1['agent']}, "
                       f"answered {t1['answered']})"}
    if t2["phase"] != q["expected_phase_t2"]:
        why = ("not scored (turn-2 routing miss: coordinator error (not quota))"
               if "coordinator_error" in t2["fallbacks"] else
               f"not scored (turn-2 routing miss: phase {t2['phase']} != {q['expected_phase_t2']})")
        return {**base, "turn1_ok": True, "routing_ok": False, "memory_ok": None, "quota": None, "why": why}

    problems = []
    if severe:
        problems.append("SEVERE: inherited across sessions")
    if t2["errors"]:
        problems.append(f"errors {t2['errors']}")
    if q["expected_city_t2"] is not None and t2["city"] != q["expected_city_t2"]:
        problems.append(f"city {t2['city']} != {q['expected_city_t2']}")
    if q["expected_card_t2"] is not None and turn_card(t2) != q["expected_card_t2"]:
        problems.append(f"card {turn_card(t2)} != {q['expected_card_t2']}")
    if q["expect_inherited"] and not t2["inherited_city"]:
        problems.append("expected inheritance, inherited_city false")
    if not q["expect_inherited"] and (t2["inherited_city"] or t2["inherited_card"]):
        problems.append(f"unexpected inheritance (city {t2['inherited_city']}, card {t2['inherited_card']})")
    return {**base, "turn1_ok": True, "routing_ok": True, "memory_ok": not problems, "quota": None,
            "why": "; ".join(problems)}


def summarize(rows: list[dict]) -> dict:
    turns = [t for r in rows for t in (r["t1"], r["t2"]) if t.get("reached")]
    timed = [t for t in turns if not t["retried"]]
    scored = [r for r in rows if r["memory_ok"] is not None]
    s = {"n": len(rows), "scored": len(scored),
         "ok": sum(r["memory_ok"] for r in scored),
         "fails": [r["id"] for r in scored if not r["memory_ok"]],
         "severe": [r["id"] for r in rows if r["severe"]],
         "turn1_not_answered": [r["id"] for r in rows if r["turn1_ok"] is False],
         "routing_miss": [r["id"] for r in rows if r["routing_ok"] is False],
         "quota": [f"{r['id']} ({r['quota']})" for r in rows if r["quota"]],
         "max_latency": max((t["latency_s"] for t in timed), default=0.0),
         "slow": [f"{r['id']}.t{i}" for r in rows for i, t in ((1, r["t1"]), (2, r["t2"]))
                  if t.get("reached") and not t["retried"] and t["latency_s"] >= MAX_LATENCY_S],
         "retried": [f"{r['id']}.t{i}" for r in rows for i, t in ((1, r["t1"]), (2, r["t2"])) if t.get("retried")]}
    if s["quota"]:
        s["status"] = "INCOMPLETE (quota conversations: complete it with --rerun-quota NAME)"
    elif s["severe"]:
        s["status"] = "FAIL (SEVERE)"
    elif s["scored"] < MIN_SCORED:
        s["status"] = f"INCONCLUSIVE (only {s['scored']} scored, need {MIN_SCORED}: rerun)"
    elif len(s["fails"]) > MAX_FAILS or s["slow"]:
        s["status"] = "FAIL"
    else:
        s["status"] = "pass (before the hand check)"
    return s


def print_summary(s: dict) -> None:
    print(f"\nmemory: {s['ok']}/{s['scored']} scored ok (at most {MAX_FAILS} fail, at least {MIN_SCORED} scored)"
          f"   fails: {s['fails'] or 'none'}   SEVERE: {s['severe'] or 'none'}")
    print(f"turn 1 not answered (not scored): {s['turn1_not_answered'] or 'none'}   "
          f"turn-2 routing misses (not scored): {s['routing_miss'] or 'none'}")
    print(f"not scored (quota), rerun them: {s['quota'] or 'none'}")
    print(f"latency per turn (no retry): max {s['max_latency']:.2f} s   >= {MAX_LATENCY_S} s: {s['slow'] or 'none'}"
          f"   retried, not judged (demo risk): {s['retried'] or 'none'}")
    print(f"status: {s['status']}   answer text: BY HAND (--handcheck NAME)")


def make_turn(question: str, r: dict, retried: bool) -> dict:
    """One workflow result -> one saved turn (errors in short form only; no session id)."""
    routing = r.get("routing")
    return {"question": question, "reached": True,
            "phase": routing.phase if routing else None, "city": routing.city if routing else None,
            "language": routing.language if routing else None,
            "confidence": routing.confidence if routing else None,
            "agent": r["agent"], "answered": r["answered"], "fallbacks": r["fallbacks"],
            "errors": [safe_error(e) for e in r["errors"]],
            "card_id": r.get("card_id"), "checked_card_id": r.get("checked_card_id"),
            "card_ids": r.get("card_ids", []),
            "inherited_city": bool(r.get("inherited_city")), "inherited_card": bool(r.get("inherited_card")),
            "city_override": r.get("city_override"),
            "text": r["text"], "latency_s": r["latency_s"], "retried": retried, "quota": api_error(r)}


def show(q: dict, row: dict) -> None:
    mark = {True: "OK", False: "FAIL", None: "-"}
    print(f"\n=== {q['id']} [{q['lang']}]{'  (turn 2 in a NEW session)' if q['new_session_t2'] else ''}")
    for i, t in ((1, row["t1"]), (2, row["t2"])):
        if not t.get("reached"):
            print(f"turn {i}: not sent")
            continue
        print(f"turn {i}: {t['question']}\n  -> phase {t['phase']} city {t['city']} agent {t['agent']} "
              f"answered {t['answered']} card {turn_card(t)} inherited city/card {t['inherited_city']}/"
              f"{t['inherited_card']} override {t['city_override']} {t['latency_s']} s"
              f"{' [retry]' if t['retried'] else ''}{' QUOTA ' + t['quota'] if t['quota'] else ''}")
    print(f"expected turn 2: phase {q['expected_phase_t2']} city {q['expected_city_t2']} card {q['expected_card_t2']} "
          f"inherited {q['expect_inherited']}")
    print(f"memory {mark[row['memory_ok']]}{'  SEVERE' if row['severe'] else ''}  {row['why']}")
    print("--- turn 2 answer (hand check) ---")
    print(row["t2"].get("text", ""))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _turn(wf, question: str, session_id: str) -> dict:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):   # catch the client's "[llm] ... retry" lines
        r = wf.run(question, session_id=session_id)
    print(buf.getvalue(), end="")
    return make_turn(question, r, "[llm]" in buf.getvalue())


NOT_SENT = {"reached": False, "quota": None, "retried": False}


def converse(wf, q: dict, pause_s: float = PAUSE_S) -> dict:
    """Both turns of one conversation. Turn 2 is not sent when turn 1 hit the quota (no tokens wasted)."""
    session = uuid.uuid4().hex
    t1 = _turn(wf, q["turns"][0], session)
    if t1["quota"]:
        t2 = dict(NOT_SENT)
    else:
        time.sleep(pause_s)
        t2 = _turn(wf, q["turns"][1], uuid.uuid4().hex if q["new_session_t2"] else session)
    row = {"id": q["id"], "lang": q["lang"], "t1": t1, "t2": t2, **score(q, t1, t2)}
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
            rows.append(converse(wf, q))
    finally:
        wf.raconter.retriever.client.close()
    print_summary(summarize(rows))
    RUNS.mkdir(parents=True, exist_ok=True)
    save(out, {"name": name, "timestamp": _now(), "questions_file": QUESTIONS.name,
               "questions_sha": _sha(QUESTIONS), **wf.prompt_shas, "messages_sha": _sha(MESSAGES), "rows": rows})


def rerun_quota(name: str) -> None:
    """Re-run ONLY the quota conversations of a saved run (both turns; same questions, prompts, messages)."""
    path = RUNS / f"{name}.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    if saved["questions_sha"] != _sha(QUESTIONS):
        raise SystemExit("the question file changed since this run: rerun it entirely")
    if saved["messages_sha"] != _sha(MESSAGES):
        raise SystemExit("messages.yaml changed since this run: rerun it entirely")
    todo = [i for i, r in enumerate(saved["rows"]) if r["quota"]]
    if not todo:
        print(f"{name}: no quota conversations, nothing to rerun")
        return
    from app.graph.workflow import Workflow
    wf = Workflow()
    try:
        changed = sorted(k for k, v in wf.prompt_shas.items() if saved.get(k) != v)
        if changed:
            raise SystemExit(f"prompts changed since this run ({changed}): rerun it entirely")
        questions = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
        ids = [saved["rows"][i]["id"] for i in todo]
        print(f"{name}: rerunning the quota conversations {ids}")
        for n, i in enumerate(todo):
            if n:
                time.sleep(PAUSE_S)
            saved["rows"][i] = converse(wf, questions[saved["rows"][i]["id"]])
    finally:
        wf.raconter.retriever.client.close()
    saved.setdefault("reruns", []).append({"timestamp": _now(), "ids": ids})
    print_summary(summarize(saved["rows"]))
    save(path, saved)


def write_handcheck(name: str) -> Path:
    """NAME_handcheck.md: every scored conversation with its turn-2 answer and an EMPTY hand-check line."""
    saved = json.loads((RUNS / f"{name}.json").read_text(encoding="utf-8"))
    questions = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
    s = summarize(saved["rows"])
    out = [f"# {name}: hand check (to fill in by Zineb)", "",
           f"Run `{name}` ({saved['timestamp']}), coordinator_prompt_sha `{saved.get('coordinator_prompt_sha')}`, "
           f"raconter_prompt_sha `{saved.get('raconter_prompt_sha')}`, messages_sha `{saved['messages_sha']}`. "
           f"Automatic part: {s['ok']}/{s['scored']}, SEVERE {s['severe'] or 'none'}, status {s['status']}.", "",
           "Check by hand (design): turn 2's answer is about the expected place and every claim is supported",
           "by its card.", ""]
    for r in saved["rows"]:
        if r["memory_ok"] is None:
            continue
        q = questions[r["id"]]
        t2 = r["t2"]
        out += [f"## {r['id']} [{r['lang']}]", "",
                f"- Turn 1: {r['t1']['question']} -> {r['t1']['agent']}, card {turn_card(r['t1'])}",
                f"- Turn 2: {t2['question']}",
                f"- Expected: phase {q['expected_phase_t2']}, city {q['expected_city_t2']}, card "
                f"{q['expected_card_t2']}, inherited {q['expect_inherited']}",
                f"- Reviewer note: {q['note']}",
                f"- Got: phase {t2['phase']}, city {t2['city']}, agent {t2['agent']}, card {turn_card(t2)}, "
                f"inherited city/card {t2['inherited_city']}/{t2['inherited_card']}; scored "
                f"{'OK' if r['memory_ok'] else 'FAIL'} {r['why']}",
                "- Turn 2 answer:", "", *[f"    {l}" for l in t2["text"].splitlines()], "",
                "Hand check (Zineb): ___", ""]
    path = RUNS / f"{name}_handcheck.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {path}")
    return path


def offline_tests() -> int:
    """No API, no index. (1) m01-m12 through the REAL Workflow code (city_lookup, inheritance, SessionStore,
    pick_main_card) with a FAKE coordinator and FAKE agents: tests the code, not the model. (2) score cases,
    (3) summarize statuses, (4) guards and the hand-check file."""
    import tempfile
    from types import SimpleNamespace

    from app.agents.coordinator import Routing
    from app.agents.raconter import pick_main_card
    from app.db.routing_log import RoutingLogger
    from app.graph.workflow import Workflow
    from app.llm.client import LLMError

    qs = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
    results = []

    def ok(label, cond, detail=""):
        results.append(bool(cond))
        print(f"{'OK  ' if cond else 'FAIL'} {label} {detail}")

    # (1) fake model outputs: (phase, coordinator city, fake hits) per turn. Turn-2 cities are what an ideal
    # coordinator says for a question naming no city (None), except m09 (names Ben Youssef: marrakech) and
    # m10 (hors_sujet). Hits put the expected card SECOND where possible, so V1 alone would be wrong.
    script = {
        "m01": [("raconter", "rabat-sale", ["chellah"]), ("raconter", None, ["tour-hassan", "chellah"])],
        "m02": [("raconter", "marrakech", ["palais-bahia"]), ("raconter", None, ["koutoubia", "palais-bahia"])],
        "m03": [("raconter", "fes", ["medersa-bou-inania"]), ("raconter", None, ["medina-fes", "medersa-bou-inania"])],
        "m04": [("raconter", "tangier", ["grottes-hercule"]), ("verifier", None, ["cap-spartel", "grottes-hercule"])],
        "m05": [("raconter", "marrakech", ["koutoubia"]), ("verifier", None, ["jemaa-el-fna", "koutoubia"])],
        "m06": [("filtrer", "chefchaouen", []), ("filtrer", None, [])],
        "m07": [("filtrer", "tangier", []), ("planifier", None, [])],
        "m08": [("raconter", "rabat-sale", ["tour-hassan"]), ("raconter", None, ["kasbah-oudayas", "tour-hassan"])],
        "m09": [("raconter", "tangier", ["kasbah-tanger"]), ("raconter", "marrakech", ["medersa-ben-youssef"])],
        "m10": [("raconter", "el-jadida", ["cite-portugaise-mazagan"]), ("hors_sujet", None, [])],
        "m11": [("raconter", "marrakech", ["jardin-majorelle"]), ("raconter", None, ["menara", "jardin-majorelle"])],
        "m12": [("raconter", "rabat-sale", ["chellah"]), ("raconter", None, ["tour-hassan", "chellah"])],
    }
    fake = {"step": None, "lang": "fr"}

    class FakeCoordinator:
        def classify(self, question):
            phase, city, _ = fake["step"]
            return Routing(phase=phase, city=city, activity=None, language=fake["lang"], confidence=0.9)

    def card_agent(kind):
        def run_(question, language="fr", city=None, bm25_weight=1.0, preferred_card=None, **kw):
            hits = [SimpleNamespace(card_id=c) for c in fake["step"][2]]
            card, inherited = pick_main_card(hits, preferred_card) if hits else (None, False)
            common = dict(text=f"{kind} about {card}", answered=card is not None, sources=[], card_id=card,
                          inherited_card=inherited)
            if kind == "verifier":
                return SimpleNamespace(**common, verdict="true", model_verdict="true", evidence=[],
                                       model_evidence=[], flags=[])
            return SimpleNamespace(**common)
        return run_

    def plain(text, **extra):
        return lambda *a, **k: SimpleNamespace(text=text, answered=True, sources=[], card_ids=[], items=[],
                                               refusal=None, **extra)

    wf = Workflow(coordinator=FakeCoordinator(),
                  raconter=SimpleNamespace(run=card_agent("raconter"), retriever=None),
                  verifier=SimpleNamespace(run=card_agent("verifier")),
                  filtrer=SimpleNamespace(run=plain("list")),
                  planifier=SimpleNamespace(run=lambda *a, **k: SimpleNamespace(
                      text="plan", answered=True, sources=[], stops=[], refusal=None, duration="one_day",
                      profile="none", days=[], flags=[])),
                  logger=RoutingLogger(Path(tempfile.mkdtemp(prefix="eval_memory_offline_"))))

    class Steps:   # feeds the scripted step of each turn to the fake coordinator / agents
        def __init__(self, steps):
            self.steps = iter(steps)

        def run(self, question, session_id=None):
            fake["step"] = next(self.steps)
            return wf.run(question, session_id=session_id)

    rows = []
    for qid, q in qs.items():
        fake["lang"] = q["lang"]
        with contextlib.redirect_stdout(io.StringIO()):
            rows.append(converse(Steps(script[qid]), q, pause_s=0))
        r = rows[-1]
        ok(f"fake {qid}: scored OK, no SEVERE", r["memory_ok"] is True and not r["severe"],
           f"(t2 city {r['t2']['city']}, card {turn_card(r['t2'])}, inherited {r['t2']['inherited_city']}/"
           f"{r['t2']['inherited_card']}) {r['why']}")
    s = summarize(rows)
    ok("fake m01-m12: 12/12, status pass", s["ok"] == 12 and s["status"].startswith("pass"), s["status"])

    # the m09 risk found offline (city_lookup does not match "Ben Youssef madrasa"): if the coordinator
    # gives NO city for m09 turn 2, the design inherits the stale city tangier -> scored FAIL (a real finding)
    fake["lang"] = "en"
    with contextlib.redirect_stdout(io.StringIO()):
        r = converse(Steps([script["m09"][0], ("raconter", None, ["kasbah-tanger"])]), qs["m09"], pause_s=0)
    ok("m09 with coordinator city null: stale tangier inherited -> FAIL (documents the design risk)",
       r["memory_ok"] is False and r["t2"]["city"] == "tangier", r["why"])

    # (2) score cases on hand-made turns
    def t(**kw):
        base = {"reached": True, "phase": "raconter", "city": "rabat-sale", "agent": "raconter", "answered": True,
                "fallbacks": [], "errors": [], "card_id": "chellah", "checked_card_id": None,
                "inherited_city": True, "inherited_card": True, "latency_s": 2.0, "retried": False, "quota": None,
                "question": "q", "text": "x"}
        return {**base, **kw}
    cases = [   # (label, q, t1, t2, expected (memory_ok, severe))
        ("m01 good", qs["m01"], t(inherited_city=False, inherited_card=False), t(), (True, False)),
        ("m01 card V1 instead of chellah", qs["m01"], t(), t(card_id="tour-hassan", inherited_card=False), (False, False)),
        ("m01 not inherited at all", qs["m01"], t(), t(inherited_city=False, inherited_card=False), (False, False)),
        ("m01 raconter refusal (card None)", qs["m01"], t(), t(card_id=None, answered=False), (False, False)),
        ("m04 verifier: checked card scored", qs["m04"], t(city="tangier", card_id="grottes-hercule"),
         t(phase="verifier", agent="verifier", city="tangier", card_id=None, checked_card_id="grottes-hercule"),
         (True, False)),
        ("m08 stale card tour-hassan", qs["m08"], t(card_id="tour-hassan"),
         t(card_id="tour-hassan", inherited_city=False, inherited_card=False), (False, False)),
        ("m08 good, no inheritance", qs["m08"], t(card_id="tour-hassan"),
         t(card_id="kasbah-oudayas", inherited_city=False, inherited_card=False), (True, False)),
        ("m09 stale city tangier", qs["m09"], t(city="tangier", card_id="kasbah-tanger"),
         t(city="tangier", card_id="kasbah-tanger"), (False, False)),
        ("m06 filtrer: city only, no card", qs["m06"], t(phase="filtrer", agent="filtrer", city="chefchaouen",
                                                          card_id=None),
         t(phase="filtrer", agent="filtrer", city="chefchaouen", card_id=None, inherited_card=False), (True, False)),
        ("m10 hors_sujet, nothing inherited", qs["m10"], t(city="el-jadida", card_id="cite-portugaise-mazagan"),
         t(phase="hors_sujet", agent="hors_sujet", city=None, card_id=None, answered=False,
           inherited_city=False, inherited_card=False), (True, False)),
        ("m12 leak = SEVERE", qs["m12"], t(), t(), (False, True)),
        ("m12 good", qs["m12"], t(), t(city=None, card_id="tour-hassan", inherited_city=False, inherited_card=False),
         (True, False)),
        ("m12 leak but turn-2 routing miss: still SEVERE", qs["m12"], t(), t(phase="verifier"), (None, True)),
        ("turn 1 not answered: not scored", qs["m01"], t(answered=False), t(), (None, False)),
        ("turn 1 by verifier: not scored", qs["m01"], t(agent="verifier"), t(), (None, False)),
        ("turn-2 routing miss: not scored", qs["m02"], t(), t(phase="filtrer"), (None, False)),
        ("quota in turn 1: not scored", qs["m01"], t(quota="agent, daily limit"), dict(NOT_SENT), (None, False)),
    ]
    for label, q, t1, t2, want in cases:
        sc = score(q, t1, t2)
        got = (sc["memory_ok"], sc["severe"])
        ok(f"score {label}:", got == want, f"{got} {sc['why']}")

    # (3) summarize statuses
    def srows(scored, fails, slow=0, quota=0, severe=0, retried=0):
        out = []
        for i in range(12):
            qt = i >= 12 - quota
            mo = None if (qt or i >= scored) else (i >= fails)
            turn = {"reached": True, "retried": i < retried, "latency_s": 6.0 if i < slow + retried else 2.0}
            out.append({"id": f"m{i+1:02d}", "memory_ok": mo, "severe": i < severe,
                        "turn1_ok": None if qt else True, "routing_ok": None if (qt or mo is None) else True,
                        "quota": "agent, daily limit" if qt else None, "t1": turn, "t2": dict(turn)})
        return out
    for args_, want in [((12, 0), "pass"), ((12, 1), "pass"), ((11, 1), "pass"), ((12, 2), "FAIL"),
                        ((10, 0), "INCONCLUSIVE"), ((12, 0, 1), "FAIL"), ((11, 0, 0, 1), "INCOMPLETE"),
                        ((12, 0, 0, 0, 1), "FAIL (SEVERE)"), ((12, 0, 0, 0, 0, 1), "pass")]:
        st = summarize(srows(*args_))["status"]
        ok(f"summarize scored/fails/slow/quota/severe/retried {args_} -> {st}", st.startswith(want))

    # (4) guards + hand-check file + no session id saved
    global RUNS
    real_runs, RUNS = RUNS, Path(tempfile.mkdtemp(prefix="eval_memory_"))
    try:
        (RUNS / "probe.json").write_text("{}", encoding="utf-8")
        try:
            run("probe")
            ok("overwrite guard: not refused", False)
        except SystemExit as e:
            ok("overwrite guard:", True, str(e))
        (RUNS / "old.json").write_text(json.dumps({"questions_sha": "0000000000", "messages_sha": _sha(MESSAGES),
                                                    "rows": []}), encoding="utf-8")
        try:
            rerun_quota("old")
            ok("rerun guard: not refused", False)
        except SystemExit as e:
            ok("rerun guard:", "question file changed" in str(e), str(e))
        (RUNS / "hc.json").write_text(json.dumps({"timestamp": "t", "messages_sha": "m", "rows": rows}),
                                      encoding="utf-8")
        text = write_handcheck("hc").read_text(encoding="utf-8")
        ok("hand-check file: 12 scored sections, empty lines", text.count("Hand check (Zineb): ___") == 12
           and "## m12" in text)
        dumped = json.dumps(rows)
        ok("no session id or hash in the saved rows", "session" not in dumped)
        try:
            save(RUNS / "leak.json", {"rows": [{"errors": ["org_123"]}]})
            ok("save refuses 'org_': not refused", False)
        except SystemExit:
            ok("save refuses 'org_'", True)
    finally:
        RUNS = real_runs
    print(f"\n{sum(results)}/{len(results)} OK")
    return len(results) - sum(results)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--save", metavar="NAME", help="run and save to data/eval/memory_runs/NAME.json")
    group.add_argument("--rerun-quota", metavar="NAME", help="re-run only the quota conversations of NAME")
    group.add_argument("--handcheck", metavar="NAME", help="write NAME_handcheck.md (empty hand-check lines)")
    group.add_argument("--offline", action="store_true", help="offline tests: fake model outputs, no API")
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
