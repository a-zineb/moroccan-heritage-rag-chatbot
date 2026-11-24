"""Main-card vote experiment: recompute the main card from a saved retrieval run.

Read-only: uses the top 5 stored in data/eval/retrieval_runs/<run>.json, no Qdrant, no API call,
writes nothing. Run from genaitext\\backend:
    python -m scripts.eval_main_card [--run e_tangier] [--city chefchaouen]
--city keeps only the questions whose expected cards all belong to that city (the rule then applies
to that subset; the sanity check still covers every row).
"""
import argparse
import json
from collections import Counter, defaultdict

from app.agents.raconter import Raconter
from app.kb.loader import load_cards
from app.rag.retriever import Hit
from scripts.eval_retrieval import QUESTIONS, RUNS, _sha, card_of


def majority(ids: list[str]) -> str:
    """Former production rule (frozen copy, used until 2026-11-24): the card seen most often
    in the top 5; a tie goes to the card ranked first."""
    counts = Counter(card_of(c) for c in ids)
    return max(counts, key=counts.get)


def production(ids: list[str]) -> str:
    """Whatever Raconter._main_card does today, to check which rule production really uses."""
    hits = [Hit(chunk_id=c, text="", card_id=card_of(c), city="", section="", sources=[], score=0.0)
            for c in ids]
    return Raconter._main_card(hits)


def top1(ids: list[str]) -> str:
    """V1: the card of the #1 chunk."""
    return card_of(ids[0])


def rank_weighted(ids: list[str]) -> str:
    """V2: each chunk votes 1/rank; a tie goes to the card with the better best rank."""
    votes = defaultdict(float)
    for rank, c in enumerate(ids, start=1):
        votes[card_of(c)] += 1 / rank
    # dict keeps first-seen order (= best rank first) and max() keeps the first maximum
    return max(votes, key=votes.get)


RULES = {"majority": majority, "V1 top-1": top1, "V2 1/rank": rank_weighted}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default="e_tangier")
    parser.add_argument("--city", help="evaluate only the questions about this city (e.g. chefchaouen)")
    args = parser.parse_args()

    run = json.loads((RUNS / f"{args.run}.json").read_text(encoding="utf-8"))
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if run["questions_sha"] != _sha(QUESTIONS):
        raise SystemExit("the questions file changed since this run was saved")
    rows = run["rows"]
    expected = [{card_of(e) for e in q["expected"]} for q in questions]

    # results[rule][i] = (main card, correct?)
    results = {name: [(f(r["top5"]), f(r["top5"]) in expected[i]) for i, r in enumerate(rows)]
               for name, f in RULES.items()}

    # sanity check 1: one of the rules must reproduce the saved main card on every row
    # (runs saved before 2026-11-24 used the majority, later runs use V1)
    saved = [r["main_card"] for r in rows]
    saved_rule = next((n for n, res in results.items() if [c for c, _ in res] == saved), None)
    # sanity check 2: which rule does production (Raconter._main_card) follow on these rows?
    prod = [production(r["top5"]) for r in rows]
    prod_rule = next((n for n, res in results.items() if [c for c, _ in res] == prod), None)
    print(f"sanity check: run saved with {saved_rule}; production follows {prod_rule}")
    if saved_rule is None or prod_rule is None:
        raise SystemExit("STOP: no rule reproduces the saved run or the production code")

    # questions in scope: all, or only those whose expected cards all belong to --city
    city_of = {c.meta.id: c.meta.city for c in load_cards()[0]}
    scope = [i for i in range(len(rows))
             if args.city is None or all(city_of.get(c) == args.city for c in expected[i])]
    if not scope:
        raise SystemExit(f"no question about '{args.city}'")
    print(f"scope: {args.city or 'all questions'} ({len(scope)} questions)")

    groups = {"ALL": scope}
    for lang in ("en", "es", "fr"):
        groups[lang.upper()] = [i for i in scope if rows[i]["lang"] == lang]

    hit5 = sum(rows[i]["rank"] is not None for i in scope)
    print(f"hit@5 {hit5}/{len(scope)} (the vote does not change retrieval)\n")
    print(f"{'main card':10}" + "".join(f"{g:>10}" for g in groups))
    for name, res in results.items():
        print(f"{name:10}" + "".join(f"{sum(res[i][1] for i in idx):>5}/{len(idx):<4}"
                                       for idx in groups.values()))

    # guard (fixed 2026-11-24): after each new city, V1 must still beat the majority on ALL questions
    if args.city is None:
        v1_total = sum(ok for _, ok in results["V1 top-1"])
        maj_total = sum(ok for _, ok in results["majority"])
        print(f"\nGUARD: V1 {v1_total} vs majority {maj_total} -> "
              f"{'keep V1' if v1_total > maj_total else 'REVERT to majority'}")

    for name in ("V1 top-1", "V2 1/rank"):
        res, base = results[name], results["majority"]
        print(f"\n{name}: questions whose main card changes")
        changed = [i for i in scope if base[i][0] != res[i][0]]
        for i in changed:
            (b_card, b_ok), (v_card, v_ok) = base[i], res[i]
            tag = "GAINED" if v_ok and not b_ok else ("LOST" if b_ok and not v_ok else "still wrong")
            print(f"  q{rows[i]['n']:02} [{rows[i]['lang']}] {tag:11} {b_card} -> {v_card}"
                  f"   (expected rank {rows[i]['rank']})   {rows[i]['question']}")
        if not changed:
            print("  none: same main card as the majority on every question => INCONCLUSIVE, majority stays")
            continue
        gained = sum(res[i][1] and not base[i][1] for i in scope)
        lost = sum(base[i][1] and not res[i][1] for i in scope)
        fr = sum(res[i][1] for i in groups["FR"])
        fr_base = sum(base[i][1] for i in groups["FR"])
        rule = {f"hit@5 100%": hit5 == len(scope),
                "at least 1 gain": gained >= 1,
                "0 losses": lost == 0,
                f"FR >= {fr_base}": fr >= fr_base}
        print(f"  gained {gained}, lost {lost}")
        print("  rule: " + "   ".join(f"{k}: {'PASS' if v else 'FAIL'}" for k, v in rule.items()))
        print(f"  => {name} {'PASSES' if all(rule.values()) else 'FAILS'}")


if __name__ == "__main__":
    main()
