"""Time the grader on the three largest references (stdlib only).

    python3 -I parity/timing.py --port . --url http://127.0.0.1:18080 --out <file>

Scores the perfect, drop, mutate and evidence variants plus a fully shuffled
copy of the reference (every list reordered, the costliest row matching),
three times each, one request at a time, and records the client wall time.
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from variants import output_text  # noqa: E402


def shuffle(value: Any, r: random.Random) -> Any:
    if isinstance(value, dict):
        return {key: shuffle(item, r) for key, item in value.items()}
    if isinstance(value, list):
        items = [shuffle(item, r) for item in value]
        r.shuffle(items)
        return items
    return value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:18080")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = json.loads((args.port / "grader" / "cases.json").read_text())
    largest = sorted(records, key=lambda case_id: -records[case_id]["referenceUncompressedBytes"])[:3]
    results = []
    for case_id in largest:
        record = records[case_id]
        reference = json.loads(gzip.decompress((args.port / "grader" / record["reference"]).read_bytes()))
        outputs = {
            variant: output_text(case_id, reference, variant) for variant in ("perfect", "drop", "mutate", "evidence")
        }
        outputs["shuffled"] = json.dumps(shuffle(reference["expected_output"], random.Random(case_id)))
        for variant, text in outputs.items():
            for repeat in range(3):
                body = {
                    "protocolVersion": 1,
                    "caseId": case_id,
                    "output": text,
                    "caseData": {"case": case_id},
                    "attachments": [
                        {
                            "path": "document.pdf",
                            "mediaType": "application/pdf",
                            "sha256": record["pdfSha256"],
                            "sizeBytes": 1,
                        }
                    ],
                    "toolCalls": [],
                    "finishReason": "stop",
                    "usage": {"inputTokens": 0, "outputTokens": 0},
                }
                request = urllib.request.Request(
                    f"{args.url}/evaluate", data=json.dumps(body).encode(), headers={"content-type": "application/json"}
                )
                started = time.perf_counter()
                with urllib.request.urlopen(request, timeout=900) as response:
                    score = json.loads(response.read())["score"]
                seconds = time.perf_counter() - started
                results.append(
                    {
                        "case": case_id,
                        "variant": variant,
                        "repeat": repeat,
                        "seconds": round(seconds, 2),
                        "score": score,
                        "uncompressedReferenceBytes": record["referenceUncompressedBytes"],
                    }
                )
                print(case_id, variant, repeat, round(seconds, 2), flush=True)
    args.out.write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()
