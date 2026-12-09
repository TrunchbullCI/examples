"""Fetch, verify, and package the pinned ExtractBench dataset for Trunchbull.

Run through tools/prepare.sh, which executes this file inside the grader's own
upstream image (grader/Dockerfile, target "upstream") so the reference files
are rebuilt by upstream's unmodified dataset reconstruction code with the
exact pinned dependencies:

    benchmarks/extractbench/tools/prepare.sh [cache-directory]

Steps:

1. Download short/medium/long.jsonl and docs/** from the pinned Hugging Face
   revision of llamaindex/ExtractBench. Every JSONL file must match its pinned
   sha256 and every PDF its Git LFS sha256 (or, for the few PDFs stored
   as plain Git blobs, its Git blob sha1) at that revision.
2. Rebuild each row into upstream's <stem>.test.json sidecar with
   extract_bench.data.download._write_sidecar, the function upstream's own
   "extract-bench download" uses, and gzip it (level 9, mtime 0) into
   grader/references/. The grader decompresses it and scores with upstream's
   evaluator.
3. Exclude, and list with their sizes, rows the platform cannot carry: a PDF
   over the 10,000,000-byte attachment limit, or a prompt (instruction plus
   compact JSON Schema) over the 50,000-character case prompt limit.
4. Copy each included PDF to documents/, and write data/cases.jsonl,
   data/schemas.json, grader/cases.json and tools/prepare-summary.json.

documents/ and grader/references/ are dataset content: gitignored here and
protected objects in a Trunchbull Repository (.trunchbullignore).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from extract_bench.data.download import SPLITS, _write_sidecar

MAX_ATTACHMENT_BYTES = 10_000_000
MAX_PROMPT_CHARACTERS = 50_000
# Kept byte-identical with USER_INSTRUCTION and SCHEMA_HEADING in
# transformers/index.ts; the prompt limit is checked on the exact prompt.
USER_INSTRUCTION = (
    "Extract every field from the attached document according to the schema. "
    "Return JSON only. Use null for fields not present in the document. "
    "Whenever the schema declares a list field, enumerate every row visible in "
    "the document - do not collapse rows or return an empty list when rows are "
    "present."
)
SCHEMA_HEADING = "\n\nJSON schema:\n"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utf16_length(text: str) -> int:
    """String length as JavaScript (and the case schema's limit) counts it."""
    return len(text.encode("utf-16-le")) // 2


def slug(stem: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
    if not value:
        raise SystemExit(f"Document {stem!r} has no usable case slug.")
    return value


def fetch(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".partial")
    request = urllib.request.Request(url, headers={"User-Agent": "trunchbull-extractbench-port"})
    with urllib.request.urlopen(request, timeout=300) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out)
    partial.rename(destination)


def git_blob_sha1(content: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


def document_hashes(pins: dict[str, Any]) -> dict[str, tuple[str, str, int]]:
    """Digest kind, digest and size of every docs/** file at the pinned revision.

    LFS files are pinned by their LFS sha256; the few PDFs stored as plain Git
    blobs are pinned by their Git blob sha1.
    """
    hashes: dict[str, tuple[str, str, int]] = {}
    for split in SPLITS:
        url = (
            f"https://huggingface.co/api/datasets/{pins['dataset']}/tree/"
            f"{pins['datasetRevision']}/docs/{split}?recursive=true"
        )
        while url:
            request = urllib.request.Request(url, headers={"User-Agent": "trunchbull-extractbench-port"})
            with urllib.request.urlopen(request, timeout=120) as response:
                entries = json.loads(response.read())
                link = response.headers.get("Link") or ""
            for entry in entries:
                if entry.get("type") == "file":
                    lfs = entry.get("lfs")
                    if lfs:
                        hashes[entry["path"]] = ("sha256", lfs["oid"], int(lfs["size"]))
                    else:
                        hashes[entry["path"]] = ("git-sha1", entry["oid"], int(entry["size"]))
            match = re.search(r'<([^>]+)>;\s*rel="next"', link)
            url = match.group(1) if match else ""
    return hashes


def download(pins: dict[str, Any], cache: Path) -> Path:
    snapshot = cache / pins["datasetRevision"]
    base = f"https://huggingface.co/datasets/{pins['dataset']}/resolve/{pins['datasetRevision']}/"
    for split in SPLITS:
        path = snapshot / f"{split}.jsonl"
        if not path.is_file():
            fetch(base + f"{split}.jsonl", path)
        digest = sha256(path.read_bytes())
        if digest != pins["sourceFiles"][f"{split}.jsonl"]:
            raise SystemExit(f"{split}.jsonl has sha256 {digest}, expected {pins['sourceFiles'][split + '.jsonl']}.")
    documents = document_hashes(pins)
    for relative, (kind, oid, size) in sorted(documents.items()):
        path = snapshot / relative
        if not (path.is_file() and path.stat().st_size == size):
            fetch(base + urllib.parse.quote(relative), path)
        content = path.read_bytes()
        digest = sha256(content) if kind == "sha256" else git_blob_sha1(content)
        if len(content) != size or digest != oid:
            raise SystemExit(f"{relative} does not match its {kind} {oid} at the pinned revision.")
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    port: Path = args.port
    pins = json.loads((port / "grader" / "pins.json").read_text())
    snapshot = download(pins, args.cache)

    for directory in (port / "documents", port / "grader" / "references"):
        shutil.rmtree(directory, ignore_errors=True)
    (port / "data").mkdir(exist_ok=True)

    cases: list[dict[str, Any]] = []
    schemas: dict[str, str] = {}
    grader_cases: dict[str, dict[str, Any]] = {}
    excluded: list[dict[str, Any]] = []
    rows_per_split: dict[str, int] = {}
    seen: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="extractbench-") as scratch:
        for split in SPLITS:
            rows = [
                json.loads(line)
                for line in (snapshot / f"{split}.jsonl").read_text("utf-8").splitlines()
                if line.strip()
            ]
            rows_per_split[split] = len(rows)
            for row in rows:
                if row["category"] != split:
                    raise SystemExit(f"Row {row['id']} in {split}.jsonl has category {row['category']!r}.")
                stem = Path(row["pdf"]).stem
                case_id = f"{split}.{slug(stem)}"
                if case_id in seen:
                    raise SystemExit(f"Case ID {case_id} is not unique.")
                seen.add(case_id)
                pdf = (snapshot / row["pdf"]).read_bytes()
                schema_text = json.dumps(json.loads(row["data_schema"]), ensure_ascii=False, separators=(",", ":"))
                prompt_characters = utf16_length((USER_INSTRUCTION + SCHEMA_HEADING + schema_text).strip())
                reasons = []
                if len(pdf) > MAX_ATTACHMENT_BYTES:
                    reasons.append("pdf_over_attachment_limit")
                if prompt_characters > MAX_PROMPT_CHARACTERS:
                    reasons.append("schema_over_prompt_limit")
                if reasons:
                    excluded.append(
                        {
                            "document": row["pdf"],
                            "reasons": reasons,
                            "pdfBytes": len(pdf),
                            "promptCharacters": prompt_characters,
                        }
                    )
                    continue

                # Upstream's own reconstruction of the row into its sidecar.
                sidecar = _write_sidecar(row, Path(scratch) / split, snapshot)
                reference_bytes = sidecar.read_bytes()
                sidecar.unlink()
                sidecar.with_name(f"{stem}.pdf").unlink()
                compressed = gzip.compress(reference_bytes, compresslevel=9, mtime=0)
                reference_path = f"references/{split}/{slug(stem)}.test.json.gz"
                (port / "grader" / reference_path).parent.mkdir(parents=True, exist_ok=True)
                (port / "grader" / reference_path).write_bytes(compressed)

                document_path = f"documents/{split}/{slug(stem)}.pdf"
                (port / document_path).parent.mkdir(parents=True, exist_ok=True)
                (port / document_path).write_bytes(pdf)

                schema_digest = sha256(schema_text.encode("utf-8"))
                schemas[schema_digest] = schema_text
                cases.append(
                    {
                        "case": case_id,
                        "split": split,
                        "document": row["pdf"],
                        "attachment": document_path,
                        "sha256": sha256(pdf),
                        "sizeBytes": len(pdf),
                        "schema": schema_digest,
                        "tags": row.get("tags") or [],
                    }
                )
                grader_cases[case_id] = {
                    "split": split,
                    "stem": stem,
                    "pdfSha256": sha256(pdf),
                    "reference": reference_path,
                    "referenceSha256": sha256(compressed),
                    "referenceUncompressedSha256": sha256(reference_bytes),
                    "referenceUncompressedBytes": len(reference_bytes),
                }

    cases.sort(key=lambda case: case["case"])
    (port / "data" / "cases.jsonl").write_text(
        "".join(json.dumps(case, ensure_ascii=False, sort_keys=True) + "\n" for case in cases), encoding="utf-8"
    )
    (port / "data" / "schemas.json").write_text(
        json.dumps(dict(sorted(schemas.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8"
    )
    (port / "grader" / "cases.json").write_text(json.dumps(dict(sorted(grader_cases.items())), indent=1) + "\n")

    included = {split: sum(case["split"] == split for case in cases) for split in SPLITS}
    if sum(included.values()) != pins["expectedCases"]:
        raise SystemExit(f"Prepared {sum(included.values())} cases, expected {pins['expectedCases']}.")
    references = sorted((port / "grader" / "references").rglob("*.gz"))
    summary = {
        "datasetRevision": pins["datasetRevision"],
        "upstreamCommit": pins["upstreamCommit"],
        "rows": rows_per_split,
        "cases": included,
        "totalCases": sum(included.values()),
        "uniqueSchemas": len(schemas),
        "referenceBytes": {
            "compressed": sum(path.stat().st_size for path in references),
            "uncompressed": sum(case["referenceUncompressedBytes"] for case in grader_cases.values()),
            "largestUncompressed": max(case["referenceUncompressedBytes"] for case in grader_cases.values()),
        },
        "documentBytes": sum(case["sizeBytes"] for case in cases),
        "limits": {"attachmentBytes": MAX_ATTACHMENT_BYTES, "promptCharacters": MAX_PROMPT_CHARACTERS},
        "excludedDocuments": sorted(excluded, key=lambda entry: entry["document"]),
        "generatedFiles": {
            path: sha256((port / path).read_bytes())
            for path in ("data/cases.jsonl", "data/schemas.json", "grader/cases.json")
        },
    }
    (port / "tools" / "prepare-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({key: summary[key] for key in ("cases", "totalCases", "referenceBytes", "documentBytes")}))
    print(f"excluded {len(excluded)} documents")


if __name__ == "__main__":
    main()
