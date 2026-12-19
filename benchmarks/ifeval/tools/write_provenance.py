#!/usr/bin/env python3
"""Writes provenance.json, or checks it with --check.

Pins the sha256 of every vendored upstream file, of the grader context and
of the parity responses, so a changed file shows up as a provenance diff.
"""

import hashlib
import json
import sys
from pathlib import Path

PORT = Path(__file__).resolve().parent.parent
UPSTREAM = PORT / "grader" / "upstream"
PINS = json.loads((PORT / "grader" / "pins.json").read_text())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store"
    )


def tree_digest(root: Path) -> tuple[str, int]:
    """sha256 over sorted (relative path, file sha256) lines."""
    lines = [f"{path.relative_to(root).as_posix()}\t{sha256(path)}" for path in files(root)]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest(), len(lines)


def provenance() -> dict:
    inputs = UPSTREAM / "instruction_following_eval" / "data" / "input_data.jsonl"
    rows = [json.loads(line) for line in inputs.read_text().splitlines() if line.strip()]
    upstream_digest, upstream_files = tree_digest(UPSTREAM)
    grader_digest, grader_files = tree_digest(PORT / "grader")
    responses = PORT / "parity" / "input_response_data_gpt4_20231107_145030.jsonl"
    return {
        "port": {
            "repository": "https://github.com/TrunchbullCI/examples",
            "path": "benchmarks/ifeval",
            "statement": "Unofficial Trunchbull port of IFEval. Not maintained by or affiliated with Google Research, and not a replacement for the upstream project.",
        },
        "upstream": {
            "code": {
                "url": f"{PINS['upstreamRepository']}/tree/{PINS['upstreamCommit']}/{PINS['upstreamPath']}",
                "commit": PINS["upstreamCommit"],
                "license": "Apache-2.0",
                "vendoredPath": "grader/upstream",
                "vendoredFiles": upstream_files,
                "vendoredTreeSha256": upstream_digest,
                "files": {
                    path.relative_to(UPSTREAM).as_posix(): sha256(path) for path in files(UPSTREAM)
                },
                "modified": False,
                "omitted": "instructions_test.py, instructions_util_test.py, run.sh and data/input_response_data_gpt4_20231107_145030.jsonl are not in the grader context; the response file is in parity/.",
            },
            "paper": {
                "title": "Instruction-Following Evaluation for Large Language Models",
                "authors": ["Jeffrey Zhou", "Tianjian Lu", "Swaroop Mishra", "Siddhartha Brahma", "Sujoy Basu", "Yi Luan", "Denny Zhou", "Le Hou"],
                "url": "https://arxiv.org/abs/2311.07911",
            },
        },
        "grader": {
            "context": "grader",
            "committedFiles": grader_files,
            "committedTreeSha256": grader_digest,
            "punkt": PINS["punkt"],
        },
        "cases": {
            "prompts": len(rows),
            "instructions": sum(len(row["instruction_id_list"]) for row in rows),
            "source": "grader/upstream/instruction_following_eval/data/input_data.jsonl",
            "sourceSha256": sha256(inputs),
        },
        "parity": {
            "responses": "parity/input_response_data_gpt4_20231107_145030.jsonl",
            "responsesSha256": sha256(responses),
            "report": "parity/report.json",
        },
    }


def main() -> None:
    target = PORT / "provenance.json"
    text = json.dumps(provenance(), indent=2) + "\n"
    if sys.argv[1:] == ["--check"]:
        if not target.exists() or target.read_text() != text:
            sys.exit("provenance.json is stale; run tools/write_provenance.py")
        return
    target.write_text(text)


if __name__ == "__main__":
    main()
