#!/usr/bin/env python3
"""Replay upstream's 541 GPT-4 responses through the grader and compare.

Upstream ships input_response_data_gpt4_20231107_145030.jsonl. Its prompt
for key 2785 predates upstream's June 2024 prompt fix ("at least one
placeholder" became "at least 3 placeholders"; the kwargs already required
3), so upstream's own evaluation_main fails on it with a KeyError. Both
sides here use the current prompt text for that one response; the response
itself is unchanged.

    python3 -I parity.py responses.jsonl prepare out.jsonl
    python3 -I parity.py responses.jsonl compare <grader url> <upstream output dir>

The compare step needs upstream's eval_results_strict.jsonl and
eval_results_loose.jsonl from evaluation_main run on out.jsonl (see
README.md) and a running grader.

Two instructions are random upstream: keys 1122 and 1129 ask for a
letter_frequency of "#" and "!", which LetterFrequencyChecker rejects as
non-letters and replaces with random.choice(string.ascii_letters) on every
evaluation. Upstream's result for them changes from run to run; the grader
reseeds random and returns a fixed draw. They are reported separately and
do not count as mismatches.
"""

import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUTS = HERE.parent / "grader" / "upstream" / "instruction_following_eval" / "data" / "input_data.jsonl"
OLD = "Your answer must also contain at least one placeholder (an example"
NEW = "Your answer must also contain at least 3 placeholders (an example"
UPSTREAM_RANDOM = {(1122, "keywords:letter_frequency"), (1129, "keywords:letter_frequency")}


def responses(path):
    rows = []
    for line in Path(path).read_text().splitlines():
        row = json.loads(line)
        if row["prompt"].startswith("What is inside Shinto shrines?") and OLD in row["prompt"]:
            row["prompt"] = row["prompt"].replace(OLD, NEW)
        rows.append(row)
    return {row["prompt"]: row["response"] for row in rows}


def grade(url, key, output):
    body = json.dumps({"protocolVersion": 1, "caseId": f"ifeval-{key}", "output": output, "caseData": {"key": key}}).encode()
    request = urllib.request.Request(url.rstrip("/") + "/evaluate", data=body, headers={"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def main():
    source, command = sys.argv[1], sys.argv[2]
    by_prompt = responses(source)
    inputs = [json.loads(line) for line in INPUTS.read_text().splitlines()]
    if command == "prepare":
        Path(sys.argv[3]).write_text("".join(json.dumps({"prompt": p, "response": r}) + "\n" for p, r in by_prompt.items()))
        return
    url, upstream = sys.argv[3], Path(sys.argv[4])
    expected = {}
    for mode in ("strict", "loose"):
        for line in (upstream / f"eval_results_{mode}.jsonl").read_text().splitlines():
            row = json.loads(line)
            expected.setdefault(row["prompt"], {})[mode] = row["follow_instruction_list"]
    mismatches = []
    random_differences = []
    totals = {"prompt_strict": 0, "prompt_loose": 0, "instructions": 0, "instruction_strict": 0, "instruction_loose": 0}
    upstream_totals = {"prompt_strict": 0, "prompt_loose": 0, "instruction_strict": 0, "instruction_loose": 0}
    for example in inputs:
        result = grade(url, example["key"], by_prompt[example["prompt"]])
        entries = result["details"]["instructions"]
        want = expected[example["prompt"]]
        for index, entry in enumerate(entries):
            pair = (entry["strict"], entry["loose"])
            upstream_pair = (want["strict"][index], want["loose"][index])
            if pair == upstream_pair:
                continue
            target = random_differences if (example["key"], entry["id"]) in UPSTREAM_RANDOM else mismatches
            target.append({"key": example["key"], "instruction": entry["id"], "grader": pair, "upstream": upstream_pair})
        strict = [entry["strict"] for entry in entries]
        loose = [entry["loose"] for entry in entries]
        if result["passed"] != all(strict) or result["score"] != (1.0 if all(strict) else 0.0):
            mismatches.append({"key": example["key"], "score": result["score"]})
        totals["prompt_strict"] += result["score"]
        totals["prompt_loose"] += result["metrics"]["prompt_loose"]
        totals["instructions"] += len(strict)
        totals["instruction_strict"] += sum(strict)
        totals["instruction_loose"] += sum(loose)
        upstream_totals["prompt_strict"] += all(want["strict"])
        upstream_totals["prompt_loose"] += all(want["loose"])
        upstream_totals["instruction_strict"] += sum(want["strict"])
        upstream_totals["instruction_loose"] += sum(want["loose"])
    count = len(inputs)
    instructions = totals["instructions"]
    print(json.dumps({
        "prompts": count,
        "instructions": instructions,
        "mismatches": mismatches,
        "upstreamRandomDifferences": random_differences,
        "grader": {
            "promptStrict": totals["prompt_strict"] / count,
            "promptLoose": totals["prompt_loose"] / count,
            "instructionStrict": totals["instruction_strict"] / instructions,
            "instructionLoose": totals["instruction_loose"] / instructions,
        },
        "upstream": {
            "promptStrict": upstream_totals["prompt_strict"] / count,
            "promptLoose": upstream_totals["prompt_loose"] / count,
            "instructionStrict": upstream_totals["instruction_strict"] / instructions,
            "instructionLoose": upstream_totals["instruction_loose"] / instructions,
        },
    }, indent=2))
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
