import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from app.agents.raconter import Raconter
from app.kb.loader import load_cards
from app.rag.chunker import chunk_cards
from app.rag.retriever import NON_FR_BM25_WEIGHT, Retriever

DATA = Path(__file__).resolve().parents[2] / "data" / "eval"
QUESTIONS = DATA / "retrieval_questions.json"
RUNS = DATA / "retrieval_runs"
K = 5
VARIANT_WEIGHT = {"a": 1.0,                  # current hybrid for every question
                  "d": 0.0,                  # dense only when lang != fr
                  "e": NON_FR_BM25_WEIGHT}   # production rule (0.5) when lang != fr


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def card_of(chunk_id: str) -> str:
    return chunk_id.split(":", 1)[0]


def run_variant(variant: str, questions: list) -> list[dict]:
    retriever = Retriever()
    rows = []
    try:
        for i, q in enumerate(questions, start=1):
            weight = 1.0 if q["lang"] == "fr" else VARIANT_WEIGHT[variant]
            hits = retriever.search(q["question"], k=K, bm25_weight=weight)
            ids = [h.chunk_id for h in hits]
            rank = next((r for r, cid in enumerate(ids, start=1) if cid in q["expected"]), None)
            main = Raconter._main_card(hits) if hits else None   # the vote Raconter uses
            main_ok = main in {card_of(e) for e in q["expected"]}
            rows.append({"n": i, "question": q["question"], "lang": q["lang"], "rank": rank,
                         "main_card": main, "main_ok": main_ok, "top5": ids})
            mark = "OK" if rank == 1 else (f"#{rank}" if rank else "MISS")
            card_mark = "" if main_ok else f"   MAIN CARD WRONG: {main}"
            print(f"{mark:5} {q['question']}{card_mark}")
            if rank != 1:
                print(f"      got first: {ids[0] if ids else '-'}   expected: {q['expected']}")
    finally:
        retriever.client.close()
    return rows


def summary(rows: list[dict]) -> str:
    n = len(rows)
    hit1 = sum(r["rank"] == 1 for r in rows) / n
    hit5 = sum(r["rank"] is not None for r in rows) / n
    mrr = sum(1 / r["rank"] for r in rows if r["rank"]) / n
    main = sum(r["main_ok"] for r in rows) / n
    return f"hit@1 {hit1:4.0%}   hit@5 {hit5:4.0%}   MRR {mrr:.2f}   main card {main:4.0%}   (n={n})"


def report(rows: list[dict]) -> None:
    by_lang = defaultdict(list)
    for r in rows:
        by_lang[r["lang"]].append(r)
    print("\nALL  ", summary(rows))
    for lang, rs in sorted(by_lang.items()):
        print(f"{lang:5}", summary(rs))


def compare(name_a: str, name_b: str) -> None:
    a, b = (json.loads((RUNS / f"{n}.json").read_text(encoding="utf-8")) for n in (name_a, name_b))
    if a["questions_sha"] != b["questions_sha"]:
        raise SystemExit("the two runs used different question files")
    fmt = lambda r: f"#{r}" if r else "MISS"
    wins = losses = 0
    print(f"{name_a} (variant {a['variant']}) vs {name_b} (variant {b['variant']})")
    for ra, rb in zip(a["rows"], b["rows"]):
        rank_a, rank_b = ra["rank"] or 99, rb["rank"] or 99
        if rank_a == rank_b and ra["main_card"] == rb["main_card"]:
            continue
        hit1 = (rb["rank"] == 1) - (ra["rank"] == 1)
        wins, losses = wins + (hit1 > 0), losses + (hit1 < 0)
        tag = "BETTER" if rank_b < rank_a else ("WORSE" if rank_b > rank_a else "same rank")
        print(f"  q{ra['n']:02} [{ra['lang']}] {fmt(ra['rank'])} -> {fmt(rb['rank'])}  {tag:9}"
              f"  main card {ra['main_card']}{'' if ra['main_ok'] else ' (wrong)'}"
              f" -> {rb['main_card']}{'' if rb['main_ok'] else ' (wrong)'}   {ra['question']}")
    lost_main = sum(ra["main_ok"] and not rb["main_ok"] for ra, rb in zip(a["rows"], b["rows"]))
    print(f"hit@1: {wins} wins, {losses} losses (net {wins - losses:+d});  main cards lost: {lost_main}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=sorted(VARIANT_WEIGHT), default="a")
    parser.add_argument("--save", metavar="NAME", help="save the run to data/eval/retrieval_runs/NAME.json")
    parser.add_argument("--compare", nargs=2, metavar=("A", "B"), help="compare two saved runs")
    args = parser.parse_args()

    if args.compare:
        compare(*args.compare)
        return

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))

    # 1. every expected id must be a real chunk
    known = {c.id for c in chunk_cards(load_cards()[0])}
    bad = [(q["question"], e) for q in questions for e in q["expected"] if e not in known]
    if bad:
        print("Unknown chunk ids in the questions file:")
        for question, e in bad:
            print(f"   {e!r}  in  {question}")
        raise SystemExit(1)

    # 2. ask every question, find the rank of the first expected chunk and the main card
    print(f"variant {args.variant}: BM25 weight {VARIANT_WEIGHT[args.variant]} when lang != fr\n")
    rows = run_variant(args.variant, questions)

    # 3. scores
    report(rows)
    if args.save:
        RUNS.mkdir(parents=True, exist_ok=True)
        out = RUNS / f"{args.save}.json"
        out.write_text(json.dumps({"name": args.save, "variant": args.variant,
                                   "non_fr_bm25_weight": VARIANT_WEIGHT[args.variant],
                                   "questions_sha": _sha(QUESTIONS), "k": K, "rows": rows},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nsaved {out}")


if __name__ == "__main__":
    main()
