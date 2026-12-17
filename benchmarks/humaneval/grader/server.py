"""Trunchbull grader container for the HumanEval / HumanEval+ port.

Implements the grader protocol (protocolVersion 1) on port 8080:

- GET /health returns 200 once EvalPlus has computed the expected outputs.
- POST /evaluate runs one model response against the task's tests.

For each request the server does what EvalPlus (evalplus/evalplus at
26d6d00bb1fd0fa37f39c99d5290da67891d1c5e, vendored unmodified) does for one
greedy sample of a chat model:

1. evalplus.codegen keeps a chat model's reply as the solution and cleans it
   with evalplus.sanitize.sanitize(reply, entrypoint): the Markdown code
   block is extracted and only the entry point and what it depends on are
   kept.
2. evalplus.evaluate.check_correctness runs the solution on the task's base
   inputs (HumanEval's original tests) and its plus inputs (HumanEval+),
   comparing with the expected outputs that get_groundtruth computes from
   the canonical solution on this machine at startup, with EvalPlus's
   per-input time limits (4x the canonical solution's time, at least 4 s)
   and its default fast check (stop at the first failing input).
3. Returns base pass as the score (HumanEval pass@1) and base-and-plus pass
   as the plus_pass metric (HumanEval+ pass@1), as evalplus.evaluate counts
   them.

Two differences from running evalplus.evaluate, both required by the
platform's 60-second request limit and both documented in the README:

- Plus inputs are run only when the base inputs pass. A HumanEval+ pass
  needs both, so this changes no score.
- Each check runs in its own process group under a deadline (BUDGET_SECONDS
  in total). EvalPlus allows each of the two checks up to 61 seconds; a
  check still running at the deadline is killed and counted as a timeout.
  Requests are run one at a time; one that cannot start within
  QUEUE_SECONDS is answered 503, which the platform retries.

Nothing here talks to the network. The dataset and every dependency are
baked into the image.
"""

from __future__ import annotations

import json
import multiprocessing
import os
import signal
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path("/opt/humaneval")
sys.path.insert(0, str(ROOT / "upstream"))

from evalplus.config import DEFAULT_GT_TIME_LIMIT_FACTOR, DEFAULT_MIN_TIME_LIMIT  # noqa: E402
from evalplus.data import get_human_eval_plus, get_human_eval_plus_hash  # noqa: E402
from evalplus.eval import PASS, TIMEOUT, untrusted_check  # noqa: E402
from evalplus.evaluate import check_correctness, get_groundtruth  # noqa: E402
from evalplus.sanitize import sanitize  # noqa: E402

PORT = 8080
MAX_REQUEST_BYTES = 8_000_000
BUDGET_SECONDS = 45.0
QUEUE_SECONDS = 10.0
MAX_SOLUTION_DETAIL_CHARS = 8_000
PINS = json.loads((ROOT / "pins.json").read_text())

PROBLEMS: dict[str, dict[str, Any]] = {}
EXPECTED: dict[str, dict[str, Any]] = {}
SLOT = threading.Semaphore(1)
READY = threading.Event()
FORK = multiprocessing.get_context("fork")


class GradeError(Exception):
    """A request the grader cannot score; reported as HTTP 400."""


class Busy(Exception):
    """No evaluation slot freed up in time; reported as HTTP 503."""


def resolve_case(request: dict[str, Any]) -> tuple[dict[str, Any], str]:
    if request.get("protocolVersion") != 1:
        raise GradeError("Unsupported grader protocol version.")
    case_data = request.get("caseData")
    task_id = case_data.get("taskId") if isinstance(case_data, dict) else None
    if not isinstance(task_id, str) or task_id not in PROBLEMS:
        raise GradeError("caseData.taskId must name a HumanEval task.")
    output = request.get("output")
    if output is None:
        output = ""
    if not isinstance(output, str):
        raise GradeError("output must be a string.")
    return PROBLEMS[task_id], output


def _run_check(connection: Any, kind: str, problem: dict[str, Any], solution: str) -> None:
    os.setsid()
    expected = EXPECTED[problem["task_id"]]
    if kind == "base":
        result = check_correctness(
            "humaneval",
            0,
            problem,
            solution,
            expected,
            base_only=True,
            fast_check=True,
        )["base"]
    else:
        # The plus call check_correctness makes, with the same arguments.
        result = untrusted_check(
            "humaneval",
            solution,
            problem["plus_input"],
            problem["entry_point"],
            expected=expected["plus"],
            atol=problem["atol"],
            ref_time=expected["plus_time"],
            fast_check=True,
            min_time_limit=DEFAULT_MIN_TIME_LIMIT,
            gt_time_limit_factor=DEFAULT_GT_TIME_LIMIT_FACTOR,
        )
    status, details = result
    connection.send((status, len(details), int(sum(bool(item) for item in details))))
    connection.close()


def run_check(kind: str, problem: dict[str, Any], solution: str, deadline: float) -> dict[str, Any]:
    receiver, sender = FORK.Pipe(duplex=False)
    process = FORK.Process(target=_run_check, args=(sender, kind, problem, solution))
    started = time.monotonic()
    process.start()
    sender.close()
    remaining = max(0.0, deadline - time.monotonic())
    outcome = None
    if receiver.poll(remaining):
        try:
            outcome = receiver.recv()
        except EOFError:
            outcome = None
    timed_out = outcome is None and time.monotonic() >= deadline
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    process.join(1)
    receiver.close()
    elapsed = round(time.monotonic() - started, 3)
    if outcome is None:
        return {
            "status": TIMEOUT if timed_out else "error",
            "ranInputs": 0,
            "passedInputs": 0,
            "seconds": elapsed,
            "deadlineReached": timed_out,
        }
    status, ran, passed = outcome
    return {"status": status, "ranInputs": ran, "passedInputs": passed, "seconds": elapsed, "deadlineReached": False}


def evaluate(problem: dict[str, Any], output: str) -> dict[str, Any]:
    arrived = time.monotonic()
    if not SLOT.acquire(timeout=QUEUE_SECONDS):
        raise Busy("All evaluation slots are busy.")
    try:
        deadline = time.monotonic() + BUDGET_SECONDS
        solution = sanitize(output, entrypoint=problem["entry_point"])
        base = run_check("base", problem, solution, deadline)
        plus = None
        if base["status"] == PASS:
            plus = run_check("plus", problem, solution, deadline)
    finally:
        SLOT.release()
    base_pass = base["status"] == PASS
    plus_pass = base_pass and plus is not None and plus["status"] == PASS
    return {
        "score": 1.0 if base_pass else 0.0,
        "passed": base_pass,
        "message": f"base {base['status']}, plus {plus['status'] if plus else 'not run'}",
        "metrics": {"plus_pass": 1.0 if plus_pass else 0.0},
        "details": {
            "upstreamCommit": PINS["upstreamCommit"],
            "dataset": f"HumanEvalPlus {PINS['dataset']['version']}",
            "taskId": problem["task_id"],
            "base": base,
            "plus": plus,
            "queuedSeconds": round(time.monotonic() - arrived - base["seconds"] - (plus["seconds"] if plus else 0), 3),
            "sanitizedSolution": solution[:MAX_SOLUTION_DETAIL_CHARS],
            "sanitizedSolutionTruncated": len(solution) > MAX_SOLUTION_DETAIL_CHARS,
        },
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "humaneval-grader/1"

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
        if not READY.is_set():
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "warming"})
            return
        length = int(self.headers.get("content-length") or 0)
        if length <= 0 or length > MAX_REQUEST_BYTES:
            self.send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "request size out of range"})
            return
        status, response = handle_evaluate(self.rfile.read(length))
        self.send_json(status, response)


def handle_evaluate(body: bytes) -> tuple[HTTPStatus, dict[str, Any]]:
    try:
        problem, output = resolve_case(json.loads(body))
    except (GradeError, json.JSONDecodeError, UnicodeDecodeError) as error:
        return HTTPStatus.BAD_REQUEST, {"error": str(error)}
    try:
        return HTTPStatus.OK, evaluate(problem, output)
    except Busy as error:
        return HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(error)}
    except Exception as error:  # surfaced to the platform as a grading error
        return HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(error).__name__}: {error}"[:2000]}


def warm_up() -> None:
    """Loads HumanEval+ and computes expected outputs as evalplus.evaluate does."""
    started = time.monotonic()
    problems = get_human_eval_plus()
    if len(problems) != PINS["expectedTasks"]:
        sys.stderr.write(f"Expected {PINS['expectedTasks']} tasks, found {len(problems)}\n")
        os._exit(1)
    expected = get_groundtruth(problems, get_human_eval_plus_hash(), [])
    PROBLEMS.update(problems)
    EXPECTED.update(expected)
    sys.stderr.write(f"Expected outputs ready in {time.monotonic() - started:.1f}s\n")
    READY.set()


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    threading.Thread(target=warm_up, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
