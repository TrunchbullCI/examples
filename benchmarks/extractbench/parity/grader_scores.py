"""Score the parity predictions through a running grader container (stdlib only).

    python3 -I parity/grader_scores.py --port . --url http://127.0.0.1:8080 --out <file>

Each output is posted to /evaluate exactly as BenchmarkAgent would send a
trial's final text. The client-side wall time of every request is recorded
for the 60 s per-attempt limit.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from variants import iter_outputs  # noqa: E402

MAX_OUTPUT_BYTES = 7_500_000


def post(url: str, body: dict) -> tuple[int, dict]:
    request = urllib.request.Request(
        f"{url}/evaluate",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=Path, required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cases", nargs="*")
    args = parser.parse_args()

    results: dict[str, dict] = {}
    for case_id, record, variant, text in iter_outputs(args.port, args.cases or None):
        if len(text.encode()) > MAX_OUTPUT_BYTES:
            continue
        body = {
            "protocolVersion": 1,
            "caseId": case_id,
            "output": text,
            "caseData": {"case": case_id},
            "attachments": [
                {
                    "path": f"documents/{case_id.replace('.', '/', 1)}.pdf",
                    "mediaType": "application/pdf",
                    "sha256": record["pdfSha256"],
                    "sizeBytes": 1,
                }
            ],
            "toolCalls": [],
            "finishReason": "stop",
            "usage": {"inputTokens": 0, "outputTokens": 0},
        }
        started = time.perf_counter()
        status, response = post(args.url, body)
        elapsed = time.perf_counter() - started
        results.setdefault(case_id, {})[variant] = {
            "status": status,
            "seconds": round(elapsed, 3),
            "requestBytes": len(json.dumps(body).encode()),
            "response": response
            if status != 200
            else {key: response.get(key) for key in ("score", "passed", "metrics", "message")}
            | {
                "upstreamMetrics": (response.get("details") or {}).get("upstreamMetrics"),
                "detailStatus": (response.get("details") or {}).get("status"),
            },
        }
        if status != 200:
            print(case_id, variant, status, response, flush=True)
    args.out.write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
