"""Filtrer eval: the questions of data/eval/filter_questions.json through the FULL workflow.

Routing and Filtrer are scored SEPARATELY:
- routing ok = coordinator phase == expected_phase AND city == expected city AND agent == filtrer;
- Filtrer ok = refusal question: the expected refusal (R1/R2) and no card;
               list question: every required card listed, and no card outside required + optional
               (a card in no list counts as forbidden).

Decision rules, fixed 2026-11-24 BEFORE the scored runs:
1. Routing miss -> reading (ii): Filtrer must pass every question it is scored on, in BOTH runs.
   A routing miss is not scored for Filtrer; it is reported on its own line as a coordinator
   limitation.
2. Latency < 5 s is judged on questions WITHOUT an [llm] retry. Questions where the client
   retried (HTTP 429/5xx or network) are reported, not scored, and listed as a demo risk.
3. CONSISTENT (checked BY HAND from the printout): every claim in a reason is supported by the
   card and contradicts nothing in it; an omitted detail is not an error.
Pass = rules 1-3 hold on two runs (Groq is not deterministic at temperature 0).
API errors (added 2026-11-24, after f2_b hit the daily token limit): a question where any call ended
in HTTP 429 (per-minute or daily limit) is "not scored (quota)": neither a routing miss nor a Filtrer
fail. It is listed on its own line; rerun it. A coordinator_error WITHOUT a 429 (e.g.
json_validate_failed) is a real coordinator failure: a routing miss, "coordinator error (not quota)".
Saved runs keep only a short form of each error (no Groq response body, so no organization id).

Run from genaitext\\backend:
    python -m scripts.eval_filtrer --save f1_a
    python -m scripts.eval_filtrer --compare f1_a f1_b
"""
import argparse
import contextlib
import hashlib
import io
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from app.agents.filtrer import MODEL as FILTRER_MODEL
from app.agents.filtrer import PRACTICAL
from app.graph.workflow import Workflow
from app.rag.chunker import chunk_card

DATA = Path(__file__).resolve().parents[2] / "data" / "eval"
QUESTIONS = DATA / "filter_questions.json"
RUNS = DATA / "filter_runs"
MAX_LATENCY_S = 5.0
PAUSE_S = 20   # between questions (2 x 20b calls each): stay under Groq's tokens-per-minute limit


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def _daily(text: str) -> bool:
    return "per day" in text or "TPD" in text


def api_error(r: dict) -> str | None:
    """'coordinator|agent, daily limit|HTTP 429' if a call ended in HTTP 429, else None."""
    errors = " ".join(r["errors"])
    if "HTTP 429" not in errors:
        return None
    where = "coordinator" if "coordinator_error" in r["fallbacks"] else "agent"
    return f"{where}, {'daily limit' if _daily(errors) else 'HTTP 429'}"


def safe_error(e: str) -> str:
    """Short form of an LLM error for the saved run: never the Groq response body."""
    if "HTTP 429" in e:
        return "HTTP 429 (daily limit)" if _daily(e) else "HTTP 429"
    m = re.search(r"HTTP (\d{3})", e)
    if m:
        return f"HTTP {m.group(1)}" + (" (json_validate_failed)" if "json_validate_failed" in e else "")
    return e[:80]


def score(q: dict, r: dict) -> dict:
    quota = api_error(r)
    if quota:
        return {"routing_ok": None, "filter_ok": None, "quota": quota,
                "why": f"not scored (quota: {quota})"}
    routing = r.get("routing")
    phase, city = (routing.phase, routing.city) if routing else (None, None)
    routing_ok = phase == q["expected_phase"] and city == q["city"] and r["agent"] == "filtrer"
    selected = r.get("card_ids", [])
    if not routing_ok:
        why = ("not scored (routing miss: coordinator error (not quota))"
               if "coordinator_error" in r["fallbacks"] else "not scored (routing miss)")
        return {"routing_ok": False, "filter_ok": None, "quota": None, "why": why}
    if q["refusal"]:
        ok = r.get("filter_refusal") == q["refusal"] and not selected
        return {"routing_ok": True, "filter_ok": ok, "quota": None,
                "why": "" if ok else f"expected {q['refusal']}, got {r.get('filter_refusal')} {selected}"}
    missing = [c for c in q["required"] if c not in selected]
    extra = [c for c in selected if c not in q["required"] + q["optional"]]
    ok = not missing and not extra and r.get("filter_refusal") is None and not r["errors"]
    why = "; ".join(x for x in [f"missing {missing}" if missing else "",
                                f"not allowed {extra}" if extra else "",
                                f"refusal {r.get('filter_refusal')}" if r.get("filter_refusal") else "",
                                f"errors {[safe_error(e) for e in r['errors']]}" if r["errors"] else ""] if x)
    return {"routing_ok": True, "filter_ok": ok, "quota": None, "why": why}


def cited_bullets(card, urls: set[str]) -> list[str]:
    """The card's practical bullets whose tags point to the cited sources (matched by URL,
    because the answer renumbers tags S1..Sn)."""
    ids = {s.id for s in card.meta.sources if str(s.url) in urls}
    prefix = f"{card.meta.name} ({card.meta.city}) — {PRACTICAL} : "
    return [ch.text.removeprefix(prefix) for ch in chunk_card(card)
            if ch.section == PRACTICAL and ids & set(ch.sources)]


def show(q: dict, row: dict, cards: dict) -> None:
    mark = {True: "OK", False: "FAIL", None: "-"}
    print(f"\n=== {q['id']} [{q['lang']}] {q['question']}")
    print(f"routing {mark[row['routing_ok']]}: expected {q['expected_phase']}/{q['city']}, "
          f"got {row['phase']}/{row['city']} (activity {row['activity']}, conf {row['confidence']}) "
          f"-> agent {row['agent']}")
    print(f"Filtrer {mark[row['filter_ok']]}: cards {row['card_ids']}  refusal {row['refusal']}  "
          f"{row['why']}")
    print(f"latency {row['latency_s']} s{'  (includes an [llm] retry wait: not scored)' if row['retried'] else ''}")
    urls = {s["id"]: s["url"] for s in row["sources"]}
    for it in row["items"]:   # for the hand check of "consistent"
        print(f"  - {it['card_id']}: {it['reason']}  {it['sources']}")
        bullets = cited_bullets(cards[it["card_id"]], {urls[s] for s in it["sources"]})
        if bullets:
            for b in bullets:
                print(f"        cites: {b}")
        else:
            m = cards[it["card_id"]].meta
            print(f"        (no tag) activities={m.activities} profiles={m.profiles}")
    if not row["items"]:
        print(f"  text: {row['text']}")


def run(name: str) -> None:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    wf = Workflow()
    cards = wf.filtrer.cards
    rows = []
    try:
        for i, q in enumerate(questions):
            if i:
                time.sleep(PAUSE_S)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):   # catch the client's "[llm] ... retry" lines
                r = wf.run(q["question"])
            print(buf.getvalue(), end="")
            routing = r.get("routing")
            row = {"id": q["id"], "question": q["question"], "lang": q["lang"],
                   "expected_phase": q["expected_phase"], "expected_city": q["city"],
                   "phase": routing.phase if routing else None,
                   "city": routing.city if routing else None,
                   "activity": routing.activity if routing else None,
                   "language": routing.language if routing else None,
                   "confidence": routing.confidence if routing else None,
                   "agent": r["agent"], "fallbacks": r["fallbacks"],
                   "errors": [safe_error(e) for e in r["errors"]],
                   "refusal": r.get("filter_refusal"), "card_ids": r.get("card_ids", []),
                   "items": r.get("items", []), "sources": r.get("sources", []),
                   "text": r["text"], "latency_s": r["latency_s"],
                   "retried": "[llm]" in buf.getvalue(), **score(q, r)}
            rows.append(row)
            show(q, row, cards)
    finally:
        wf.raconter.retriever.client.close()

    quota = [r for r in rows if r["quota"]]
    routed = [r for r in rows if not r["quota"]]
    routing_miss = [r["id"] for r in routed if not r["routing_ok"]]
    coord_err = [r["id"] for r in routed if "coordinator_error" in r["fallbacks"]]
    scored = [r for r in rows if r["filter_ok"] is not None]
    fails = [r["id"] for r in scored if not r["filter_ok"]]
    timed = [r for r in rows if not r["retried"]]                  # rule 2
    slow = [r["id"] for r in timed if r["latency_s"] >= MAX_LATENCY_S]
    retried = [r["id"] for r in rows if r["retried"]]
    print(f"\nrouting: {len(routed) - len(routing_miss)}/{len(routed)} ok   "
          f"misses (coordinator limitation): {routing_miss or 'none'}   "
          f"of which coordinator error (not quota): {coord_err or 'none'}")
    print(f"not scored (quota), rerun them: "
          f"{[f'{r['id']} ({r['quota']})' for r in quota] or 'none'}")
    print(f"Filtrer: {len(scored) - len(fails)}/{len(scored)} scored ok   fails: {fails or 'none'}")
    print(f"latency (no retry, n={len(timed)}): max "
          f"{max((r['latency_s'] for r in timed), default=0):.2f} s   >= {MAX_LATENCY_S} s: {slow or 'none'}")
    print(f"retried, not scored (demo risk): {retried or 'none'}")
    print("consistency: BY HAND, from the reasons and cited bullets above")

    RUNS.mkdir(parents=True, exist_ok=True)
    out = RUNS / f"{name}.json"
    save(out, {
        "name": name, "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "questions_sha": _sha(QUESTIONS), "filtrer_model": FILTRER_MODEL,
        **wf.prompt_shas, "rows": rows})


def save(out: Path, run_: dict) -> None:
    """Write the run, refusing anything that looks like a Groq organization id."""
    text = json.dumps(run_, ensure_ascii=False, indent=2)
    if "org_" in text:
        raise SystemExit(f"NOT saved: 'org_' found in the run (a raw Groq error leaked): {out}")
    out.write_text(text, encoding="utf-8")
    print(f"\nsaved {out}")


def compare(name_a: str, name_b: str) -> None:
    a, b = (json.loads((RUNS / f"{n}.json").read_text(encoding="utf-8")) for n in (name_a, name_b))
    if a["questions_sha"] != b["questions_sha"]:
        raise SystemExit("the two runs used different question files")
    for key in ("coordinator_prompt_sha", "filtrer_prompt_sha"):
        if a[key] != b[key]:
            print(f"WARNING {key} differs: {a[key]} vs {b[key]}")
    same = 0
    for ra, rb in zip(a["rows"], b["rows"]):
        identical = (ra["card_ids"] == rb["card_ids"] and ra["phase"] == rb["phase"]
                     and ra["city"] == rb["city"] and ra["refusal"] == rb["refusal"])
        same += identical
        if not identical:
            print(f"  {ra['id']}: {ra['phase']}/{ra['city']} {ra['card_ids']} {ra['refusal']}  ->  "
                  f"{rb['phase']}/{rb['city']} {rb['card_ids']} {rb['refusal']}")
    print(f"identical routing + selection: {same}/{len(a['rows'])}")
    for n, run_ in ((name_a, a), (name_b, b)):
        rows = run_["rows"]
        scored = [r for r in rows if r["filter_ok"] is not None]
        timed = [r for r in rows if not r["retried"]]
        print(f"{n}: Filtrer {sum(r['filter_ok'] for r in scored)}/{len(scored)} scored ok, "
              f"routing misses {[r['id'] for r in rows if r['routing_ok'] is False] or 'none'}, "
              f"quota {[r['id'] for r in rows if r.get('quota')] or 'none'}, "
              f"max latency (no retry) {max((r['latency_s'] for r in timed), default=0):.2f} s, "
              f"retried {[r['id'] for r in rows if r['retried']] or 'none'}")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--save", metavar="NAME", help="run and save to data/eval/filter_runs/NAME.json")
    group.add_argument("--compare", nargs=2, metavar=("A", "B"))
    args = parser.parse_args()
    if args.compare:
        compare(*args.compare)
    else:
        run(args.save)


if __name__ == "__main__":
    main()
