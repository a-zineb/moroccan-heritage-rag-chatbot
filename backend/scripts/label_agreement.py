import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "data" / "eval" / "routing_questions.json"


def kappa(a: list[str], b: list[str]) -> float:
    """Cohen's kappa: agreement corrected for the agreement expected by chance."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in set(a) | set(b)) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("sheet", nargs="?", help="filled sheet: data/eval/agreement_<name>.json")
    parser.add_argument("--sheet", dest="make", nargs="+", metavar=("NAME", "ID"),
                        help="write a blank sheet: --sheet <name> q003 q011 ...")
    args = parser.parse_args()
    questions = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}

    if args.make:
        name, ids = args.make[0], args.make[1:]
        missing = [i for i in ids if i not in questions]
        if missing:
            raise SystemExit(f"unknown ids: {missing}")
        out = ROOT / "data" / "eval" / f"agreement_{name}.json"
        out.write_text(json.dumps([{"id": i, "question": questions[i]["question"], "phase": ""}
                                   for i in ids], ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {out} with {len(ids)} questions (labels hidden)")
        return

    sheet = json.loads(Path(args.sheet).read_text(encoding="utf-8"))
    empty = [s["id"] for s in sheet if not s["phase"]]
    if empty:
        raise SystemExit(f"unlabelled: {empty}")
    mine = [questions[s["id"]]["phase"] for s in sheet]
    theirs = [s["phase"] for s in sheet]
    agree = sum(x == y for x, y in zip(mine, theirs))
    print(f"agreement: {agree}/{len(sheet)} = {agree / len(sheet):.0%}   kappa = {kappa(mine, theirs):.2f}")
    for s, m in zip(sheet, mine):
        if s["phase"] != m:
            print(f"  {s['id']}: you={m:11} teammate={s['phase']:11} {s['question']}")


if __name__ == "__main__":
    main()
