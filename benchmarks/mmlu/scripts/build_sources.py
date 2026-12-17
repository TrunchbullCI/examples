#!/usr/bin/env python3
"""Rebuild data/test/*.jsonl from upstream's pinned data.tar.

Upstream ships one headerless CSV per subject and split
(question, A, B, C, D, answer). Trunchbull transformers take at most 16
named sources, so the 57 test CSVs are folded into one JSONL file per
upstream category (data/upstream/categories.py), which also keeps each file
under the 5 MB limit for committed text. No text is changed: every CSV cell
is copied verbatim, including cells that read "None" (upstream's pandas
loader turns those into NaN; see the README).

    curl -LO https://people.eecs.berkeley.edu/~hendrycks/data.tar
    python3 -I scripts/build_sources.py data.tar            # rewrite
    python3 -I scripts/build_sources.py data.tar --check    # verify

The archive must match DATA_TAR_SHA256, and every dev, val and test CSV in
it must match data/upstream/SHA256SUMS.
"""

import ast
import csv
import hashlib
import io
import json
import os
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_TAR_SHA256 = "bec563ba4bac1d6aaf04141cd7d1605d7a5ca833e38f994051e818489592989b"
SUMS = os.path.join(ROOT, "data", "upstream", "SHA256SUMS")
CATEGORIES_PY = os.path.join(ROOT, "data", "upstream", "categories.py")
OUTPUT_DIRECTORY = os.path.join(ROOT, "data", "test")
CATEGORY_KEYS = {
    "STEM": "stem",
    "humanities": "humanities",
    "social sciences": "social_sciences",
    "other (business, health, misc.)": "other",
}


def subject_categories():
    """Subject -> category key, read from upstream's categories.py."""
    values = {}
    with open(CATEGORIES_PY, encoding="utf-8") as handle:
        for node in ast.parse(handle.read()).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                values[node.targets[0].id] = ast.literal_eval(node.value)
    by_subcategory = {}
    for category, subcategories in values["categories"].items():
        for subcategory in subcategories:
            by_subcategory[subcategory] = CATEGORY_KEYS[category]
    return {
        subject: by_subcategory[subcategories[0]]
        for subject, subcategories in values["subcategories"].items()
    }


def read_archive(path):
    with open(path, "rb") as handle:
        archive = handle.read()
    digest = hashlib.sha256(archive).hexdigest()
    if digest != DATA_TAR_SHA256:
        raise SystemExit("data.tar sha256 is %s, expected %s" % (digest, DATA_TAR_SHA256))
    files = {}
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar.getmembers():
            parts = member.name.split("/")
            if member.isfile() and len(parts) == 3 and parts[0] == "data" and parts[1] in ("dev", "val", "test"):
                files[parts[1] + "/" + parts[2]] = tar.extractfile(member).read()
    return files


def verify(files):
    expected = {}
    with open(SUMS, encoding="utf-8") as handle:
        for line in handle:
            digest, name = line.rstrip("\n").split("  ", 1)
            expected[name] = digest
    actual = {name: hashlib.sha256(content).hexdigest() for name, content in files.items()}
    if actual != expected:
        raise SystemExit("data.tar CSVs do not match data/upstream/SHA256SUMS")


def render_test(files):
    categories = subject_categories()
    outputs = {key: [] for key in CATEGORY_KEYS.values()}
    for name in sorted(n for n in files if n.startswith("test/")):
        subject = name[len("test/") : -len("_test.csv")]
        text = files[name].decode("utf-8")
        for index, row in enumerate(csv.reader(io.StringIO(text, newline=""))):
            if len(row) != 6 or row[5] not in ("A", "B", "C", "D"):
                raise SystemExit("unexpected row %s:%d: %r" % (name, index, row))
            record = {
                "subject": subject,
                "index": index,
                "question": row[0],
                "choices": row[1:5],
                "answer": row[5],
            }
            outputs[categories[subject]].append(
                json.dumps(record, ensure_ascii=False, separators=(",", ":"))
            )
    return {
        os.path.join(OUTPUT_DIRECTORY, key + ".jsonl"): "\n".join(lines) + "\n"
        for key, lines in outputs.items()
    }


def main():
    args = [arg for arg in sys.argv[1:] if arg != "--check"]
    if len(args) != 1:
        raise SystemExit("usage: build_sources.py <data.tar> [--check]")
    files = read_archive(args[0])
    verify(files)
    outputs = render_test(files)
    if "--check" in sys.argv[1:]:
        for path, content in outputs.items():
            with open(path, encoding="utf-8") as handle:
                if handle.read() != content:
                    raise SystemExit(os.path.relpath(path, ROOT) + " is stale")
        print("ok")
        return
    os.makedirs(OUTPUT_DIRECTORY, exist_ok=True)
    for path, content in outputs.items():
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    print("wrote " + ", ".join(os.path.relpath(path, ROOT) for path in sorted(outputs)))

if __name__ == "__main__":
    main()
