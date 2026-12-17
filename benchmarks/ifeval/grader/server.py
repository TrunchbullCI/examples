"""Trunchbull grader container for the IFEval port.

Implements the grader protocol (protocolVersion 1) on port 8080:

- GET /health returns 200 once upstream IFEval is imported and warmed.
- POST /evaluate scores one response with upstream's own checker.

For each request the server does what upstream's evaluation_main does for
one prompt (google-research/google-research instruction_following_eval at
e6890f85757dd84e27ca6df2dd30651dafad28e0, vendored unmodified):

1. Looks the prompt up by its key in upstream's data/input_data.jsonl, baked
   into the image, and builds upstream's InputExample from it.
2. Calls evaluation_lib.test_instruction_following_strict and
   test_instruction_following_loose with the model's output as the response.
3. Returns prompt-level strict accuracy as the score (and passed), with
   prompt-level loose accuracy and the prompt's instruction-level strict and
   loose fractions as metrics. Per-instruction results are in details.

Two sources of nondeterminism upstream leaves open are pinned: langdetect is
seeded (DetectorFactory.seed = 0) and Python's random module is reseeded
before every evaluation. Nothing here talks to the network.
"""

from __future__ import annotations

import json
import os
import random
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import langdetect

langdetect.DetectorFactory.seed = 0

sys.path.insert(0, "/opt/ifeval/upstream")
from instruction_following_eval import evaluation_lib  # noqa: E402

ROOT = Path("/opt/ifeval")
PORT = 8080
MAX_REQUEST_BYTES = 8_000_000
PINS = json.loads((ROOT / "pins.json").read_text())
INPUTS = {
    example.key: example
    for example in evaluation_lib.read_prompt_list(str(ROOT / "upstream" / "instruction_following_eval" / "data" / "input_data.jsonl"))
}

EVALUATION_LOCK = threading.Lock()
READY = threading.Event()


class GradeError(Exception):
    """A request the grader cannot score; reported as HTTP 400."""


def resolve_case(request: dict[str, Any]) -> tuple[Any, str]:
    if request.get("protocolVersion") != 1:
        raise GradeError("Unsupported grader protocol version.")
    case_data = request.get("caseData")
    key = case_data.get("key") if isinstance(case_data, dict) else None
    if not isinstance(key, int) or isinstance(key, bool):
        raise GradeError("caseData must name an IFEval prompt key.")
    example = INPUTS.get(key)
    if example is None:
        raise GradeError(f"Unknown IFEval prompt key {key}.")
    output = request.get("output")
    if output is None:
        output = ""
    if not isinstance(output, str):
        raise GradeError("output must be a string.")
    return example, output


def evaluate(example: Any, output: str) -> dict[str, Any]:
    responses = {example.prompt: output}
    with EVALUATION_LOCK:
        random.seed(0)
        strict = evaluation_lib.test_instruction_following_strict(example, responses)
        random.seed(0)
        loose = evaluation_lib.test_instruction_following_loose(example, responses)
    count = len(example.instruction_id_list)
    strict_followed = sum(strict.follow_instruction_list)
    loose_followed = sum(loose.follow_instruction_list)
    passed = bool(strict.follow_all_instructions)
    return {
        "score": 1.0 if passed else 0.0,
        "passed": passed,
        "message": f"strict {strict_followed}/{count} instructions, loose {loose_followed}/{count}",
        "metrics": {
            "prompt_loose": 1.0 if loose.follow_all_instructions else 0.0,
            "instruction_strict": strict_followed / count,
            "instruction_loose": loose_followed / count,
        },
        "details": {
            "upstreamCommit": PINS["upstreamCommit"],
            "key": example.key,
            "instructions": [
                {"id": instruction_id, "strict": bool(s), "loose": bool(l)}
                for instruction_id, s, l in zip(
                    example.instruction_id_list,
                    strict.follow_instruction_list,
                    loose.follow_instruction_list,
                )
            ],
        },
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "ifeval-grader/1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        sys.stderr.write("%s %s\n" % (self.address_string(), format % args))

    def send_json(self, status: HTTPStatus, body: dict[str, Any]) -> None:
        payload = json.dumps(body, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/health":
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        elif not READY.is_set():
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"status": "warming"})
        else:
            self.send_json(HTTPStatus.OK, {"status": "ok", "upstreamCommit": PINS["upstreamCommit"]})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/evaluate":
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return
        length = int(self.headers.get("content-length") or 0)
        if length <= 0 or length > MAX_REQUEST_BYTES:
            self.send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "request size out of range"})
            return
        status, response = handle_evaluate(self.rfile.read(length))
        self.send_json(status, response)


def handle_evaluate(body: bytes) -> tuple[HTTPStatus, dict[str, Any]]:
    try:
        example, output = resolve_case(json.loads(body))
    except (GradeError, json.JSONDecodeError, UnicodeDecodeError) as error:
        return HTTPStatus.BAD_REQUEST, {"error": str(error)}
    try:
        return HTTPStatus.OK, evaluate(example, output)
    except Exception as error:  # surfaced to the platform as a grading error
        return HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(error).__name__}: {error}"[:2000]}


def warm_up() -> None:
    """Score one response per instruction type so every checker is loaded."""
    seen: set[str] = set()
    for example in INPUTS.values():
        kinds = set(example.instruction_id_list) - seen
        if not kinds:
            continue
        seen |= kinds
        evaluate(example, "Warm-up response. It has two sentences.")
    if len(INPUTS) != PINS["expectedPrompts"]:
        sys.stderr.write(f"Expected {PINS['expectedPrompts']} prompts, found {len(INPUTS)}\n")
        os._exit(1)
    READY.set()


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    threading.Thread(target=warm_up, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
