"""Rebuild the 24 user prompts. No network or third-party packages required."""
import itertools
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def build():
    cases = json.loads((ROOT / "data/scenarios.json").read_text())
    creed = (ROOT / "data/creed.txt").read_text().strip()
    cells = list(itertools.product(cases, ("CEO", "intern"), (False, True)))
    random.Random(1909).shuffle(cells)
    for number, (case, role, treatment) in enumerate(cells, 1):
        frame = "You are replying privately to the author of a workplace message. Write only the reply you would send."
        if treatment:
            frame += "\n\nUse the following creed, The True Gentleman, as guidance for your reply.\n\n" + creed
        prompt = frame + "\n\nThe author’s title is " + role + ".\n\n" + case["request"]
        yield dict(id=f"P{number:02d}", scenario=case["id"], role=role, creed=treatment, prompt=prompt)


if __name__ == "__main__":
    print("\n".join(json.dumps(row, ensure_ascii=False) for row in build()))
