"""Write trunchbull.data.json and provenance.json from the generated files.

Run after tools/prepare.sh (and after parity/run.sh when the parity report
changes):

    python3 -I benchmarks/extractbench/tools/write_manifests.py

trunchbull.data.json pins the path, sha256 and size of every dataset file
(documents/ and grader/references/). Those files are never committed:
Trunchbull's official-Repository tooling verifies regenerated files against
the manifest, commits protected-object pointers in their place, and uploads
the bytes to R2. provenance.json records upstream code, dataset and paper
pins, the exclusions, and hashes of every committed generated file and of the
vendored upstream tree, so a reviewer can confirm the port byte for byte.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

PORT = Path(__file__).resolve().parent.parent
DATA_DIRECTORIES = ("documents", "grader/references")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_digest(root: Path, exclude: tuple[str, ...] = ()) -> tuple[str, int]:
    """sha256 over sorted (relative path, file sha256) lines."""
    lines = sorted(
        f"{path.relative_to(root).as_posix()}\t{sha256(path)}"
        for path in root.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and not any(path.relative_to(root).as_posix().startswith(prefix) for prefix in exclude)
    )
    return hashlib.sha256("\n".join(lines).encode()).hexdigest(), len(lines)


def main() -> None:
    pins = json.loads((PORT / "grader" / "pins.json").read_text())
    summary = json.loads((PORT / "tools" / "prepare-summary.json").read_text())

    files = []
    for directory in DATA_DIRECTORIES:
        for path in sorted((PORT / directory).rglob("*")):
            if path.is_file():
                files.append(
                    {
                        "path": path.relative_to(PORT).as_posix(),
                        "sha256": sha256(path),
                        "sizeBytes": path.stat().st_size,
                    }
                )
    if len(files) != 2 * summary["totalCases"]:
        raise SystemExit("Generated data is missing or stale; run tools/prepare.sh first.")
    manifest = {
        "schemaVersion": 1,
        "generator": "tools/prepare.sh",
        "source": {
            "kind": "huggingface-dataset",
            "url": f"https://huggingface.co/datasets/{pins['dataset']}",
            "revision": pins["datasetRevision"],
        },
        "files": sorted(files, key=lambda file: file["path"]),
    }
    (PORT / "trunchbull.data.json").write_text(json.dumps(manifest, indent=1) + "\n")

    upstream_digest, upstream_files = tree_digest(PORT / "grader" / "upstream")
    grader_digest, grader_files = tree_digest(PORT / "grader", exclude=("references/",))
    references_digest, reference_files = tree_digest(PORT / "grader" / "references")
    documents_digest, document_files = tree_digest(PORT / "documents")
    parity_path = PORT / "parity" / "report.json"
    parity = json.loads(parity_path.read_text()) if parity_path.is_file() else None

    provenance = {
        "port": {
            "repository": "https://github.com/TrunchbullCI/examples",
            "path": "benchmarks/extractbench",
            "statement": (
                "Unofficial Trunchbull port of ExtractBench. Not maintained by or affiliated with "
                "LlamaIndex, and not a replacement for the upstream project."
            ),
        },
        "upstream": {
            "code": {
                "url": pins["upstreamRepository"],
                "commit": pins["upstreamCommit"],
                "version": pins["upstreamVersion"],
                "license": "Apache-2.0",
                "vendoredPath": "grader/upstream",
                "vendoredFiles": upstream_files,
                "vendoredTreeSha256": upstream_digest,
                "modified": False,
                "scorer": (
                    "extract_bench.evaluation.evaluators.extract.ExtractEvaluator at this commit, which includes "
                    "upstream's Dec 8, 2026 scoring changes (#212 German dotted dates, #214 typographic quotes). "
                    "Upstream's Harbor export pins scorer revision 2f27f100730afc7c395602e26a2a87e07ea66b31 instead."
                ),
            },
            "dataset": {
                "url": f"https://huggingface.co/datasets/{pins['dataset']}",
                "revision": pins["datasetRevision"],
                "declaredLicense": "Apache-2.0",
                "sourceFiles": pins["sourceFiles"],
                "storage": (
                    "Dataset files (PDFs and reference sidecars) are never committed: tools/prepare.sh regenerates "
                    "them; in a Trunchbull Repository they are protected objects in R2 with pointers in Git "
                    "(.trunchbullignore)."
                ),
            },
            "paper": {
                "title": "ExtractBench: A Benchmark for Schema-Guided Enterprise Document Extraction",
                "authors": ["Boyang Zhang", "Adrian Lyjak", "Eli Stewart", "Zhaoqi Li", "Simon Suo"],
                "url": "https://arxiv.org/abs/2607.29677",
            },
            "attribution": (
                "ExtractBench code, dataset and leaderboard are by LlamaIndex. Report dataset issues upstream."
            ),
        },
        "cases": {
            "upstreamRows": summary["rows"],
            "included": summary["cases"],
            "total": summary["totalCases"],
            "uniqueSchemas": summary["uniqueSchemas"],
            "limits": summary["limits"],
            "excludedDocuments": summary["excludedDocuments"],
        },
        "generatedFiles": {
            **summary["generatedFiles"],
            "trunchbull.data.json": sha256(PORT / "trunchbull.data.json"),
            "tools/prepare-summary.json": sha256(PORT / "tools" / "prepare-summary.json"),
        },
        "dataFiles": {
            "documents": {"files": document_files, "treeSha256": documents_digest, "bytes": summary["documentBytes"]},
            "references": {
                "files": reference_files,
                "treeSha256": references_digest,
                "compressedBytes": summary["referenceBytes"]["compressed"],
                "uncompressedBytes": summary["referenceBytes"]["uncompressed"],
                "format": "upstream <stem>.test.json sidecar, gzip level 9, mtime 0",
            },
        },
        "grader": {
            "context": "grader",
            "committedTreeSha256": grader_digest,
            "committedFiles": grader_files,
        },
        "parity": None
        if parity is None
        else {
            "report": "parity/report.json",
            "reportSha256": sha256(parity_path),
            "result": parity.get("result"),
        },
    }
    (PORT / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print("trunchbull.data.json", len(files), "files", sum(file["sizeBytes"] for file in files), "bytes")


if __name__ == "__main__":
    main()
