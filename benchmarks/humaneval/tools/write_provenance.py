#!/usr/bin/env python3
"""Writes provenance.json, or checks it with --check.

Pins the sha256 of every vendored EvalPlus file, the committed grader
context, the HumanEvalPlus release file and the generated prompts.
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


def files(root: Path, exclude: tuple[str, ...] = ()) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.name != ".DS_Store"
        and not path.relative_to(root).as_posix().startswith(exclude)
    )


def tree_digest(root: Path, exclude: tuple[str, ...] = ()) -> tuple[str, int]:
    """sha256 over sorted (relative path, file sha256) lines."""
    lines = [f"{path.relative_to(root).as_posix()}\t{sha256(path)}" for path in files(root, exclude)]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest(), len(lines)


def provenance() -> dict:
    upstream_digest, upstream_files = tree_digest(UPSTREAM)
    grader_digest, grader_files = tree_digest(PORT / "grader", exclude=("data/",))
    prompts = PORT / "data" / "prompts.jsonl"
    return {
        "port": {
            "repository": "https://github.com/TrunchbullCI/examples",
            "path": "benchmarks/humaneval",
            "statement": "Unofficial Trunchbull port of HumanEval and HumanEval+. Not maintained by or affiliated with OpenAI or the EvalPlus authors, and not a replacement for either project.",
        },
        "upstream": {
            "evalplus": {
                "url": PINS["upstreamRepository"],
                "commit": PINS["upstreamCommit"],
                "license": "Apache-2.0",
                "vendoredPath": "grader/upstream",
                "vendoredFiles": upstream_files,
                "vendoredTreeSha256": upstream_digest,
                "modified": False,
                "paper": "https://arxiv.org/abs/2305.01210",
            },
            "dataset": {
                "name": PINS["dataset"]["name"],
                "version": PINS["dataset"]["version"],
                "url": PINS["dataset"]["url"],
                "sha256": PINS["dataset"]["sha256"],
                "storage": "Protected object at grader/data/ in a Trunchbull Repository, fetched by tools/prepare.sh; never committed to Git.",
            },
            "humaneval": {
                "url": "https://github.com/openai/human-eval",
                "commit": "b9453e8f1865df0a0057a1383767caa400acfbcf",
                "license": "MIT",
                "paper": "https://arxiv.org/abs/2107.03374",
                "note": "HumanEvalPlus v0.1.10 carries HumanEval's 164 tasks, with EvalPlus's prompt and solution fixes and extended test inputs.",
            },
        },
        "grader": {
            "context": "grader",
            "committedFiles": grader_files,
            "committedTreeSha256": grader_digest,
            "requirements": "grader/requirements.txt, hashed, resolved with --exclude-newer 2025-10-03",
        },
        "cases": {
            "tasks": 164,
            "source": "data/prompts.jsonl",
            "sourceSha256": sha256(prompts),
            "generator": "tools/build_prompts.py",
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
