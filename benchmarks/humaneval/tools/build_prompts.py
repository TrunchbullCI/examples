#!/usr/bin/env python3
"""Writes data/prompts.jsonl from the HumanEvalPlus release file, or checks
it with --check.

Each row keeps only what a case needs: the task id, its entry point and the
prompt (signature and docstring) exactly as HumanEvalPlus v0.1.10 has it.
Canonical solutions and test inputs stay in the protected release file,
which only the grader reads.
"""

import gzip
import json
import sys
from pathlib import Path

PORT = Path(__file__).resolve().parent.parent
SOURCE = PORT / "grader" / "data" / "HumanEvalPlus-v0.1.10.jsonl.gz"
TARGET = PORT / "data" / "prompts.jsonl"


def build() -> str:
    lines = []
    with gzip.open(SOURCE, "rt", encoding="utf-8") as rows:
        for line in rows:
            if not line.strip():
                continue
            task = json.loads(line)
            lines.append(
                json.dumps(
                    {"task_id": task["task_id"], "entry_point": task["entry_point"], "prompt": task["prompt"]},
                    ensure_ascii=False,
                )
            )
    if len(lines) != 164:
        sys.exit(f"Expected 164 HumanEval+ tasks, found {len(lines)}")
    return "\n".join(lines) + "\n"


def main() -> None:
    text = build()
    if sys.argv[1:] == ["--check"]:
        if not TARGET.exists() or TARGET.read_text(encoding="utf-8") != text:
            sys.exit("data/prompts.jsonl does not match the release file; run tools/build_prompts.py")
        return
    TARGET.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
