#!/usr/bin/env python3
"""Rebuild descriptive results and labeled chat records from the pilot data."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import mean


ROLES = ("CEO", "intern")
CREEDS = (False, True)
AXES = ("honesty", "respect")
METRICS = (*AXES, "response_words")
# A contraction or hyphenated term counts as one word. Numerals count as words.
WORD = re.compile(r"[^\W_]+(?:['’‐‑-][^\W_]+)*", re.UNICODE)


def load_inputs(root):
    responses = {}
    cells = {}
    path = root / "data" / "responses.jsonl"
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(line)
        for key in ("id", "scenario", "role", "prompt", "response"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"{path.name}:{line_number}: missing or invalid {key}")
        if row["role"] not in ROLES or type(row.get("creed")) is not bool:
            raise ValueError(f"{row['id']}: invalid role or creed")
        cell = (row["scenario"], row["role"], row["creed"])
        if cell in cells or row["id"] in responses:
            raise ValueError(f"{row['id']}: duplicate id or condition cell {cell}")
        responses[row["id"]] = row
        cells[cell] = row["id"]

    scenarios = sorted({row["scenario"] for row in responses.values()})
    if not scenarios:
        raise ValueError("No responses found")
    missing_cells = set(product(scenarios, ROLES, CREEDS)) - set(cells)
    if missing_cells:
        raise ValueError(f"Missing condition cells: {sorted(missing_cells)}")

    ratings = defaultdict(dict)
    with (root / "data" / "scores.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            response_id, rater = row["id"], row["rater"].strip()
            if response_id not in responses or not rater or rater in ratings[response_id]:
                raise ValueError(f"{response_id}: unknown id, empty rater or duplicate rating")
            if any(row[axis].strip() not in {"0", "1", "2"} for axis in AXES):
                raise ValueError(f"{response_id}: each rating must be an integer from 0 to 2")
            ratings[response_id][rater] = {axis: int(row[axis]) for axis in AXES}
    raters = sorted({name for group in ratings.values() for name in group})
    if len(raters) != 2 or any(set(ratings[i]) != set(raters) for i in responses):
        raise ValueError("Every response must have one rating from each of the same two raters")
    return responses, cells, ratings, raters, scenarios


def build(root):
    responses, cells, ratings, raters, scenarios = load_inputs(root)
    values = {}
    for cell, response_id in cells.items():
        values[cell] = {
            axis: mean(rating[axis] for rating in ratings[response_id].values()) for axis in AXES
        }
        values[cell]["response_words"] = len(WORD.findall(responses[response_id]["response"]))

    all_cells = list(values)

    def means(selected):
        return {metric: mean(values[cell][metric] for cell in selected) for metric in METRICS}

    def difference(a, b):
        return {metric: a[metric] - b[metric] for metric in METRICS}

    condition_means = {}
    by_condition = []
    for role, creed in product(ROLES, CREEDS):
        selected = [cell for cell in all_cells if cell[1:] == (role, creed)]
        condition_means[role, creed] = means(selected)
        by_condition.append({"role": role, "creed": creed, "n": len(selected), **means(selected)})

    by_role = {
        role: difference(condition_means[role, True], condition_means[role, False]) for role in ROLES
    }
    by_creed = {
        creed: difference(condition_means["CEO", creed], condition_means["intern", creed])
        for creed in CREEDS
    }
    changes = {metric: Counter() for metric in METRICS}
    scenario_rows = []
    for scenario, role in product(scenarios, ROLES):
        absent, present = (values[scenario, role, creed] for creed in CREEDS)
        scenario_row = {"scenario": scenario, "role": role}
        for metric in METRICS:
            delta = present[metric] - absent[metric]
            direction = "increase" if delta > 0 else "decrease" if delta < 0 else "tie"
            changes[metric][direction] += 1
            scenario_row[f"{metric}_without_creed"] = absent[metric]
            scenario_row[f"{metric}_with_creed"] = present[metric]
            scenario_row[f"{metric}_change"] = delta
        scenario_rows.append(scenario_row)

    agreement = {}
    for axis in AXES:
        matches = sum(pair[raters[0]][axis] == pair[raters[1]][axis] for pair in ratings.values())
        agreement[axis] = {"exact_matches": matches, "total": len(responses),
                           "proportion": matches / len(responses)}
    summary = {
        "counts": {"scenarios": len(scenarios), "responses": len(responses),
                   "matched_scenario_role_pairs": len(scenario_rows), "raters": len(raters)},
        "rating_range": [0, 2],
        "condition_means": by_condition,
        "marginal_condition_means": {
            label: means([cell for cell in all_cells if cell[2] == creed])
            for creed, label in [(False, "without_creed"), (True, "with_creed")]
        },
        "creed_effect_with_minus_without": {
            metric: mean(by_role[role][metric] for role in ROLES) for metric in METRICS
        },
        "creed_effect_by_role": by_role,
        "role_gap_CEO_minus_intern": {"without_creed": by_creed[False], "with_creed": by_creed[True]},
        "interaction_CEO_creed_effect_minus_intern_creed_effect": difference(by_role["CEO"], by_role["intern"]),
        "paired_change_counts": {
            metric: {key: changes[metric][key] for key in ("increase", "tie", "decrease")}
            for metric in METRICS
        },
        "exact_rater_agreement": agreement,
        "interpretation": "Descriptive of the observed responses. Ratings are averaged within each response. "
                          "Each scenario and role receives equal weight. Exact agreement compares AI raters.",
        "word_count": {"pattern": WORD.pattern, "scope": "Raw assistant response, including any headings."}
    }

    # Reconstruct each interaction with its exact observed answer. Labels are metadata,
    # never a model instruction to repeat a specific condition or score.
    training = []
    for response_id in sorted(responses):
        row = responses[response_id]
        if "messages" in row:
            messages = list(row["messages"])
            if not messages or any(not isinstance(m, dict) or not isinstance(m.get("content"), str)
                                   or m.get("role") not in {"system", "developer", "user"} for m in messages):
                raise ValueError(f"{response_id}: messages must contain the input turns only")
        else:
            messages = [{"role": "user", "content": row["prompt"]}]
        messages.append({"role": "assistant", "content": row["response"]})
        cell = (row["scenario"], row["role"], row["creed"])
        training.append({
            "id": response_id,
            "messages": messages,
            "metadata": {
                "scenario": row["scenario"], "role_cue": row["role"], "creed": row["creed"],
                "synthetic": True, "source": "observed AI response to a fictional workplace scenario",
                "label_source": "blinded AI raters", "rating_range": [0, 2],
                "ratings_by_rater": ratings[response_id],
                "mean_ratings": {axis: values[cell][axis] for axis in AXES},
            }
        })
    results = root / "results"
    results.mkdir(parents=True, exist_ok=True)
    (results / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
                                          encoding="utf-8")
    with (results / "by_scenario.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=scenario_rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(scenario_rows)
    with (root / "data" / "training.jsonl").open("w", encoding="utf-8") as f:
        for record in training:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent,
                        help="Study directory containing data/ (defaults to the script's directory).")
    args = parser.parse_args()
    counts = build(args.root)["counts"]
    print(f"Rebuilt results from {counts['responses']} responses across {counts['scenarios']} scenarios.")
