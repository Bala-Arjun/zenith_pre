"""Run every conversation in order, with isolated state and measured response cost."""

import csv
import json
import sys

from proofcart import DATA, Catalog, respond
from setup_data import ROOT


def generate(cat, split):
    folder = ROOT / ("submission" if split == "test" else "reports")
    folder.mkdir(exist_ok=True)
    output = folder / ("R3_predictions.jsonl" if split == "test" else "dev.jsonl")
    states = {}
    with (
        (DATA / f"questions_{split}.csv").open(encoding="utf-8-sig") as src,
        output.open("w", encoding="utf8") as dest,
    ):
        questions = list(csv.DictReader(src))
        for r in questions:
            key = r["conversation_id"]
            response, states[key] = respond(
                cat, r["question_text"], states.get(key), r["question_id"]
            )
            print(json.dumps(response, ensure_ascii=False), file=dest)
    print(len(questions), output)


if __name__ == "__main__":
    engine = Catalog("--rules-only" not in sys.argv)
    for split in ("dev", "test"):
        generate(engine, split)
