"""Main-card vote experiment: recompute the main card from a saved retrieval run.

Read-only: uses the top 5 stored in data/eval/retrieval_runs/<run>.json, no Qdrant, no API call,
writes nothing. Run from genaitext\\backend:  python -m scripts.eval_main_card [--run e_tangier]
"""
import argparse
import json
from collections import defaultdict

from app.agents.raconter import Raconter
from app.rag.retriever import Hit
from scripts.eval_retrieval import QUESTIONS, RUNS, _sha, card_of


def majority(ids: list[str]) -> str:
    """Production rule, called through Raconter so the sanity check tests the real code."""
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

    # sanity check: the recomputed majority must be the saved main card on every row
    mismatch = [r["n"] for r, (card, _) in zip(rows, results["majority"]) if card != r["main_card"]]
    base_ok = sum(ok for _, ok in results["majority"])
    print(f"sanity check: majority {base_ok}/{len(rows)}, rows differing from the saved run: {mismatch or 'none'}")
    if mismatch:
        raise SystemExit("STOP: the recomputed majority does not reproduce the saved run")

    groups = {"ALL": range(len(rows))}
    for lang in ("en", "es", "fr"):
        groups[lang.upper()] = [i for i, r in enumerate(rows) if r["lang"] == lang]
    groups["old 72"] = range(72)
    groups["Tangier"] = range(72, len(rows))

    hit5 = sum(r["rank"] is not None for r in rows)
    print(f"hit@5 {hit5}/{len(rows)} (the vote does not change retrieval)\n")
    print(f"{'main card':10}" + "".join(f"{g:>10}" for g in groups))
    for name, res in results.items():
        print(f"{name:10}" + "".join(f"{sum(res[i][1] for i in idx):>5}/{len(idx):<4}"
                                       for idx in groups.values()))

    for name in ("V1 top-1", "V2 1/rank"):
        res, base = results[name], results["majority"]
        print(f"\n{name}: questions whose main card changes")
        for i, ((b_card, b_ok), (v_card, v_ok)) in enumerate(zip(base, res)):
            if b_card != v_card:
                tag = "GAINED" if v_ok and not b_ok else ("LOST" if b_ok and not v_ok else "still wrong")
                print(f"  q{rows[i]['n']:02} [{rows[i]['lang']}] {tag:11} {b_card} -> {v_card}"
                      f"   (expected rank {rows[i]['rank']})   {rows[i]['question']}")
        lost = sum(b_ok and not v_ok for (_, b_ok), (_, v_ok) in zip(base, res))
        total = sum(ok for _, ok in res)
        fr = sum(res[i][1] for i in groups["FR"])
        fr_base = sum(base[i][1] for i in groups["FR"])
        rule = {"1 hit@5 100%": hit5 == len(rows),
                f"2 main card > {base_ok}": total > base_ok,
                "3 no question lost": lost == 0,
                f"4 FR >= {fr_base}": fr >= fr_base}
        print("  rule: " + "   ".join(f"{k}: {'PASS' if v else 'FAIL'}" for k, v in rule.items()))
        print(f"  => {name} {'PASSES' if all(rule.values()) else 'FAILS'}")


if __name__ == "__main__":
    main()
