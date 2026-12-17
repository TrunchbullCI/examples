"""Runs inside the grader image: sanitizes each raw sample with
evalplus.sanitize and scores the result with evalplus.evaluate, as
`evalplus.codegen` followed by `evalplus.evaluate` would.

    python upstream_eval.py raw.jsonl results.json
"""

import json
import sys

sys.path.insert(0, "/opt/humaneval/upstream")

from evalplus.data import get_human_eval_plus  # noqa: E402
from evalplus.evaluate import evaluate  # noqa: E402
from evalplus.sanitize import sanitize  # noqa: E402

source, target = sys.argv[1], sys.argv[2]
problems = get_human_eval_plus()
sanitized = target + ".samples.jsonl"
with open(source) as rows, open(sanitized, "w") as out:
    for line in rows:
        row = json.loads(line)
        solution = sanitize(row["raw"], entrypoint=problems[row["task_id"]]["entry_point"])
        out.write(json.dumps({"task_id": row["task_id"], "solution": solution}) + "\n")
evaluate("humaneval", samples=sanitized, output_file=target, i_just_wanna_run=True)
