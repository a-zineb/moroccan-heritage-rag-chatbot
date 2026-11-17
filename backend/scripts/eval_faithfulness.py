import argparse
import hashlib
import json
import random
import re
import time
from datetime import date
from pathlib import Path

import yaml

from app.agents.raconter import PROMPT_PATH, TEMPERATURE, Raconter
from app.llm.client import MODEL_COORDINATOR, LLMError, chat
from app.rag.chunker import SOURCE_TAGS

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "data" / "eval" / "faithfulness_questions.json"
RUNS_DIR = ROOT / "data" / "eval" / "runs"
JUDGE_PROMPT = Path(__file__).resolve().parents[1] / "app" / "prompts" / "judge_faithfulness.yaml"
JUDGE_MODEL = MODEL_COORDINATOR      # gpt-oss-20b: separate budget from the 120b writer
JUDGE_PAUSE = 30                     # seconds between judge calls
KINDS = {"FACT", "BRIDGE", "NO_CLAIM"}                          # returned by the judge
LABELS = {"SUPPORTED", "UNSUPPORTED", "UNCITED", "NO_CLAIM"}   # set by code in _label()

# split after . ! ? or a closing tag, when the next sentence starts with a capital
SENTENCE_END = re.compile(r"(?<=[.!?\]])\s+(?=[A-ZÀ-ÖØ-Þ¿¡«\"])")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def split_sentences(text: str) -> list[str]:
    out = []
    for para in text.splitlines():
        out += [s.strip() for s in SENTENCE_END.split(para.strip()) if s.strip()]
    return out


def _label(sentence: str, v: dict) -> str:
    """The judge says what the sentence is and whether it is backed; whether it
    carries a source tag is read from the text, not judged."""
    if v["kind"] == "NO_CLAIM":
        return "NO_CLAIM"
    if v["kind"] == "BRIDGE":
        return "SUPPORTED" if v["supported"] else "UNSUPPORTED"
    if not SOURCE_TAGS.search(sentence):
        return "UNCITED"
    return "SUPPORTED" if v["supported"] else "UNSUPPORTED"


def judge(prompt: dict, story: dict) -> list[dict]:
    sentences = split_sentences(story["text"])
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))
    passages = story["context"]
    if story["bridge"]:
        passages += f"\n- {story['bridge']} [BRIDGE]"
    messages = [
        {"role": "system", "content": prompt["system"]},
        {"role": "user", "content": prompt["user"].format(context=passages, sentences=numbered)},
    ]
    r = chat(messages, model=JUDGE_MODEL, temperature=0.0, max_completion_tokens=4096,
             reasoning_effort="medium", response_format={"type": "json_object"})
    verdicts = json.loads(r.text)["verdicts"]
    if (len(verdicts) != len(sentences)
            or any(v.get("kind") not in KINDS
                   or not isinstance(v.get("supported"), bool)
                   or not isinstance(v.get("embellishment"), bool) for v in verdicts)):
        raise ValueError(f"judge returned {len(verdicts)} verdicts for {len(sentences)} sentences, "
                         f"or a bad kind / supported / embellishment value")
    return [{"text": s, "label": _label(s, v), "kind": v["kind"], "supported": v["supported"],
             "embellishment": v["embellishment"], "reason": v.get("reason", "")}
            for s, v in zip(sentences, verdicts)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)              # e.g. v2_t05_a
    parser.add_argument("--temperature", type=float, default=TEMPERATURE)
    parser.add_argument("--rejudge", metavar="SOURCE",
                        help="copy the stories of runs/SOURCE.json into --name and judge them "
                             "again, without regenerating")
    args = parser.parse_args()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"{args.name}.json"

    def save(run: dict):
        path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.rejudge:
        if path.exists():
            raise SystemExit(f"{path.name} already exists: choose a new --name")
        src = json.loads((RUNS_DIR / f"{args.rejudge}.json").read_text(encoding="utf-8"))
        run = {**src, "name": args.name, "rejudged_from": args.rejudge,
               "judge_prompt_sha": _sha(JUDGE_PROMPT),
               "stories": [{k: v for k, v in st.items() if k != "sentences"}
                           for st in src["stories"]]}
        save(run)
    elif path.exists():
        run = json.loads(path.read_text(encoding="utf-8"))
    else:
        run = {"name": args.name, "temperature": args.temperature, "date": str(date.today()),
               "prompt_sha": _sha(PROMPT_PATH), "judge_model": JUDGE_MODEL,
               "judge_prompt_sha": _sha(JUDGE_PROMPT), "stories": []}

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    todo = questions[len(run["stories"]):]                    # resume: skip generated ones
    if todo:                                                  # a rejudge or a finished run skips this
        agent = Raconter(temperature=run["temperature"])
        for q in todo:
            s = agent.run(q["question"], language=q["language"], city=q["city"])
            run["stories"].append({**q, "answered": s.answered, "card_id": s.card_id,
                                   "text": s.text, "raw_text": s.raw_text,
                                   "context": s.context, "bridge": s.bridge})
            save(run)
            print(f"generated {len(run['stories'])}/{len(questions)}")
            time.sleep(20)
        agent.retriever.client.close()

    prompt = yaml.safe_load(JUDGE_PROMPT.read_text(encoding="utf-8"))
    for st in run["stories"]:
        if not st["answered"] or "sentences" in st:           # refusals aren't judged
            continue
        try:
            st["sentences"] = judge(prompt, st)
        except (LLMError, ValueError, KeyError, json.JSONDecodeError) as e:
            print(f"[eval] judge error on '{st['question']}': {e}")  # retried on next run
            continue
        save(run)
        time.sleep(JUDGE_PAUSE)

    report(run)


def report(run: dict):
    judged = [s for st in run["stories"] for s in st.get("sentences", [])]
    counts = {label: sum(s["label"] == label for s in judged) for label in LABELS}
    claims = counts["SUPPORTED"] + counts["UNSUPPORTED"] + counts["UNCITED"]
    emb = [s for s in judged if s.get("embellishment", False)]   # old runs have no flag
    refused = [st["question"] for st in run["stories"] if not st["answered"]]
    not_judged = sum(st["answered"] and "sentences" not in st for st in run["stories"])

    print(f"\n=== {run['name']}  temperature={run['temperature']}  prompt={run['prompt_sha']}  "
          f"judge_prompt={run.get('judge_prompt_sha', '?')}")
    print(f"factual faithfulness: {counts['SUPPORTED']}/{claims} = "
          f"{counts['SUPPORTED'] / max(claims, 1):.1%}")
    print(f"embellishment rate: {len(emb)}/{len(judged)} = {len(emb) / max(len(judged), 1):.1%}")
    print(f"labels: {counts}")
    kinds = {k: sum(s.get("kind") == k for s in judged) for k in KINDS}   # old runs: all 0
    print(f"kinds: {kinds}")
    uncited = [s for s in judged if s["label"] == "UNCITED"]
    in_card = sum(s.get("supported", False) for s in uncited)
    print(f"UNCITED split: {in_card} stated in the card (citation lost), "
          f"{len(uncited) - in_card} not in the card (invented)")
    print(f"false refusals: {refused or 'none'}   stories not judged: {not_judged}")
    print("\nflagged sentences (check each one by hand):")
    for st in run["stories"]:
        for s in st.get("sentences", []):
            if s["label"] in ("UNSUPPORTED", "UNCITED"):
                print(f"  [{s['label']}] ({st['card_id']}) {s['text']}\n      -> {s['reason']}")
    print("\nembellished sentences:")
    for s in emb:
        print(f"  {s['text']}\n      -> {s['reason']}")
    supported = [s["text"] for s in judged if s["label"] == "SUPPORTED"]
    print("\n20 random SUPPORTED sentences (check for missed errors):")
    for t in random.Random(0).sample(supported, min(20, len(supported))):
        print(f"  {t}")


if __name__ == "__main__":
    main()
