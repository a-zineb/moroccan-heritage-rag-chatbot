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

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "data" / "eval" / "faithfulness_questions.json"
RUNS_DIR = ROOT / "data" / "eval" / "runs"
JUDGE_PROMPT = Path(__file__).resolve().parents[1] / "app" / "prompts" / "judge_faithfulness.yaml"
JUDGE_MODEL = MODEL_COORDINATOR      # gpt-oss-20b: separate budget from the 120b writer
LABELS = {"SUPPORTED", "UNSUPPORTED", "UNCITED", "NO_CLAIM"}

# split after . ! ? or a closing tag, when the next sentence starts with a capital
SENTENCE_END = re.compile(r"(?<=[.!?\]])\s+(?=[A-ZÀ-ÖØ-Þ¿¡«\"])")


def split_sentences(text: str) -> list[str]:
    out = []
    for para in text.splitlines():
        out += [s.strip() for s in SENTENCE_END.split(para.strip()) if s.strip()]
    return out


def judge(prompt: dict, story: dict) -> list[dict]:
    sentences = split_sentences(story["text"])
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))
    messages = [
        {"role": "system", "content": prompt["system"]},
        {"role": "user", "content": prompt["user"].format(
            context=story["context"], bridge=story["bridge"] or "(none)", sentences=numbered)},
    ]
    r = chat(messages, model=JUDGE_MODEL, temperature=0.0, max_completion_tokens=4096,
             reasoning_effort="medium", response_format={"type": "json_object"})
    verdicts = json.loads(r.text)["verdicts"]
    if len(verdicts) != len(sentences) or any(v["label"] not in LABELS for v in verdicts):
        raise ValueError(f"judge returned {len(verdicts)} verdicts for {len(sentences)} sentences")
    return [{"text": s, "label": v["label"], "reason": v.get("reason", "")}
            for s, v in zip(sentences, verdicts)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)              # e.g. v1_t05_a
    parser.add_argument("--temperature", type=float, default=TEMPERATURE)
    args = parser.parse_args()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"{args.name}.json"
    if path.exists():
        run = json.loads(path.read_text(encoding="utf-8"))
    else:
        run = {"name": args.name, "temperature": args.temperature, "date": str(date.today()),
               "prompt_sha": hashlib.sha256(PROMPT_PATH.read_bytes()).hexdigest()[:10],
               "judge_model": JUDGE_MODEL, "stories": []}

    def save():
        path.write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    agent = Raconter(temperature=run["temperature"])
    for q in questions[len(run["stories"]):]:                 # resume: skip generated ones
        s = agent.run(q["question"], language=q["language"], city=q["city"])
        run["stories"].append({**q, "answered": s.answered, "card_id": s.card_id,
                               "text": s.text, "context": s.context, "bridge": s.bridge})
        save()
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
        save()
        time.sleep(10)

    report(run)


def report(run: dict):
    judged = [s for st in run["stories"] for s in st.get("sentences", [])]
    counts = {label: sum(s["label"] == label for s in judged) for label in LABELS}
    claims = counts["SUPPORTED"] + counts["UNSUPPORTED"] + counts["UNCITED"]
    refused = [st["question"] for st in run["stories"] if not st["answered"]]
    not_judged = sum(st["answered"] and "sentences" not in st for st in run["stories"])

    print(f"\n=== {run['name']}  temperature={run['temperature']}  prompt={run['prompt_sha']}")
    print(f"faithfulness: {counts['SUPPORTED']}/{claims} = {counts['SUPPORTED'] / max(claims, 1):.1%}")
    print(f"labels: {counts}")
    print(f"false refusals: {refused or 'none'}   stories not judged: {not_judged}")
    print("\nflagged sentences (check each one by hand):")
    for st in run["stories"]:
        for s in st.get("sentences", []):
            if s["label"] in ("UNSUPPORTED", "UNCITED"):
                print(f"  [{s['label']}] ({st['card_id']}) {s['text']}\n      -> {s['reason']}")
    supported = [s["text"] for s in judged if s["label"] == "SUPPORTED"]
    print("\n20 random SUPPORTED sentences (check for missed errors):")
    for t in random.Random(0).sample(supported, min(20, len(supported))):
        print(f"  {t}")


if __name__ == "__main__":
    main()
