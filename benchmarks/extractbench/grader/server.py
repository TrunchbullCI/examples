"""Trunchbull grader container for the ExtractBench port.

Implements the grader protocol (protocolVersion 1) on port 8080:

- GET /health returns 200 once upstream ExtractBench is imported and warmed.
- POST /evaluate scores one trial with upstream ExtractBench's own evaluator.

For each request the server does what upstream's "extract-bench evaluate"
runner does for one document at commit db98148:

1. Reads the case's reference: upstream's own <stem>.test.json sidecar,
   rebuilt from the pinned dataset row by extract_bench.data.download and
   baked into the image gzipped (references/). It is written to a scratch
   directory under its upstream split and stem and loaded with upstream's
   test-case loader.
2. Builds the normalized InferenceResult a direct-model extraction pipeline
   produces (ExtractOutput with the model's JSON object as extracted_data,
   like OpenAIResponsesExtractProvider.normalize) and scores it with
   ExtractEvaluator().evaluate, the evaluator and arguments the runner uses.
   Latency is recorded as 0, so the unsuffixed metrics are upstream's
   official 30-minute view; Trunchbull's published settings cap a trial at
   30 minutes, so no completed trial falls outside it.
3. Returns extract_unified_value_f1 as the score and passed when it is 1.0
   (upstream's "% Perfect"), with value precision and recall as metrics.

The output must be one JSON object (a single Markdown code fence around it is
accepted, since Trunchbull does not yet send upstream's json_schema response
format). Anything else scores 0, as upstream counts a document without a
valid prediction. An output may instead be the evidence form
{"extracted_data": {...}, "field_citations": [...]}, whose citations use
upstream's coding-agent evidence entries ({field_path, page, bbox} with bbox
[x, y, width, height] as top-left page fractions) and are converted with
upstream's citations_from_agent_file. Only then are word (bbox) and page
grounding F1 returned, for documents where upstream emits them.

Nothing here talks to the network. References and every dependency are
baked into the image; the attachment bytes are never sent to the grader.
"""

from __future__ import annotations

import contextlib
import gzip
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import threading
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path("/opt/extractbench")
PORT = 8080
MAX_REQUEST_BYTES = 8_000_000

PINS = json.loads((ROOT / "pins.json").read_text())
CASES: dict[str, dict[str, Any]] = json.loads((ROOT / "cases.json").read_text())

# Upstream imports, loaded once at startup so requests stay fast.
from extract_bench.evaluation.evaluators.extract import ExtractEvaluator  # noqa: E402
from extract_bench.evaluation.score_case import load_extract_test_case  # noqa: E402
from extract_bench.inference.providers.extract.agent_evidence import citations_from_agent_file  # noqa: E402
from extract_bench.schemas.extract_output import ExtractOutput  # noqa: E402
from extract_bench.schemas.pipeline_io import InferenceRequest, InferenceResult  # noqa: E402
from extract_bench.schemas.product import ProductType  # noqa: E402

PIPELINE = "trunchbull_oneshot_file"
EVIDENCE_KEYS = {"extracted_data", "field_citations"}
FENCE = re.compile(r"\A```[A-Za-z0-9_-]*[ \t]*\r?\n(.*?)\r?\n?```\Z", re.DOTALL)
METRICS = {
    "extract_unified_value_precision": "value_precision",
    "extract_unified_value_recall": "value_recall",
}
GROUNDING_METRICS = {
    "extract_unified_grounded_f1": "word_grounding_f1",
    "extract_unified_page_f1": "page_grounding_f1",
}
COUNT_KEYS = (
    "expected_cells",
    "predicted_cells",
    "v_correct",
    "grounded_expected_cells",
    "grounded_pred_claims",
    "g_correct",
    "page_expected_cells",
    "page_pred_claims",
    "p_correct",
    "value_incomplete",
    "grounded_incomplete",
)

EVALUATION_LOCK = threading.Lock()
READY = threading.Event()


class GradeError(Exception):
    """A request the grader cannot score; reported as HTTP 400."""


def resolve_case(request: dict[str, Any]) -> tuple[str, dict[str, Any], str]:
    if request.get("protocolVersion") != 1:
        raise GradeError("Unsupported grader protocol version.")
    case_data = request.get("caseData")
    if not isinstance(case_data, dict) or not isinstance(case_data.get("case"), str):
        raise GradeError("caseData must name an ExtractBench case.")
    case_id = case_data["case"]
    record = CASES.get(case_id)
    if record is None:
        raise GradeError(f"Unknown ExtractBench case {case_id}.")
    attachments = request.get("attachments")
    if not isinstance(attachments, list) or not all(isinstance(a, dict) for a in attachments):
        raise GradeError("attachments must be a list of objects.")
    received = [(a.get("mediaType"), a.get("sha256")) for a in attachments]
    if received != [("application/pdf", record["pdfSha256"])]:
        raise GradeError("The trial attachments are not the pinned document for this case.")
    output = request.get("output")
    if output is None:
        output = ""
    if not isinstance(output, str):
        raise GradeError("output must be a string.")
    return case_id, record, output


def decode_output(output: str) -> tuple[Any, list[Any] | None, str | None]:
    """The prediction, its evidence entries (evidence form only), or why it is invalid."""
    text = output.strip()
    fenced = FENCE.match(text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        return None, None, f"Output is not JSON: {error}"
    if not isinstance(value, dict):
        return None, None, "Expected one JSON object"
    if (
        set(value) == EVIDENCE_KEYS
        and isinstance(value["extracted_data"], dict)
        and isinstance(value["field_citations"], list)
    ):
        return value["extracted_data"], value["field_citations"], None
    return value, None, None


def reference_bytes(record: dict[str, Any]) -> bytes:
    compressed = (ROOT / record["reference"]).read_bytes()
    if hashlib.sha256(compressed).hexdigest() != record["referenceSha256"]:
        raise RuntimeError(f"Reference {record['reference']} does not match its pinned sha256.")
    return gzip.decompress(compressed)


def evaluate(case_id: str, record: dict[str, Any], output: str) -> dict[str, Any]:
    details: dict[str, Any] = {
        "upstreamCommit": PINS["upstreamCommit"],
        "datasetRevision": PINS["datasetRevision"],
        "document": f"{record['split']}/{record['stem']}",
    }
    prediction, evidence, invalid = decode_output(output)
    if invalid is not None:
        details["status"] = "invalid_submission"
        return {"score": 0.0, "passed": False, "message": invalid[:2000], "details": details}

    with tempfile.TemporaryDirectory(prefix="extractbench-") as scratch:
        split_dir = Path(scratch) / record["split"]
        split_dir.mkdir()
        test_json = split_dir / f"{record['stem']}.test.json"
        test_json.write_bytes(reference_bytes(record))
        case = load_extract_test_case(test_json, source_file=split_dir / f"{record['stem']}.pdf")

    citations = []
    if evidence is not None:
        citations, stats = citations_from_agent_file(evidence)
        details["evidence"] = stats.as_dict()
    now = datetime.now(UTC)
    result = InferenceResult(
        request=InferenceRequest(
            example_id=case.test_id,
            source_file_path=str(case.file_path),
            product_type=ProductType.EXTRACT,
        ),
        pipeline_name=PIPELINE,
        product_type=ProductType.EXTRACT,
        raw_output={"data": prediction},
        output=ExtractOutput(
            task_type="extract",
            example_id=case.test_id,
            pipeline_name=PIPELINE,
            extracted_data=prediction,
            field_citations=citations,
        ),
        started_at=now,
        completed_at=now,
        latency_in_ms=0,
    )
    log = io.StringIO()
    # The runner records an evaluator exception as a failed document, which
    # its aggregation counts as 0 (EvaluationRunner._evaluate_single).
    try:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            evaluation = ExtractEvaluator().evaluate(result, case)
    except Exception as error:  # noqa: BLE001
        details["status"] = "evaluation_error"
        message = f"Evaluation error: {error}"[:2000]
        return {"score": 0.0, "passed": False, "message": message, "details": details}

    by_name = {metric.metric_name: metric for metric in evaluation.metrics}
    value_f1 = by_name.get("extract_unified_value_f1")
    if value_f1 is None:
        raise RuntimeError(f"Upstream emitted no extract_unified_value_f1 for {case_id}.")
    score = float(value_f1.value)
    if not 0.0 <= score <= 1.0:
        raise RuntimeError(f"Upstream value F1 {score} is outside 0..1.")
    metrics = {key: float(by_name[name].value) for name, key in METRICS.items() if name in by_name}
    if evidence is not None:
        metrics.update({key: float(by_name[name].value) for name, key in GROUNDING_METRICS.items() if name in by_name})
    details["status"] = "scored"
    details["counts"] = {key: value_f1.metadata[key] for key in COUNT_KEYS if key in value_f1.metadata}
    details["upstreamMetrics"] = {
        name: metric.value
        for name, metric in sorted(by_name.items())
        if name.startswith("extract_unified_") and "@" not in name
    }
    message = f"value_f1={score:.6f}"
    if "word_grounding_f1" in metrics:
        message += f" word_grounding_f1={metrics['word_grounding_f1']:.6f}"
    return {"score": score, "passed": score == 1.0, "message": message, "metrics": metrics, "details": details}


class Handler(BaseHTTPRequestHandler):
    server_version = "extractbench-grader/1"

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
        body = self.rfile.read(length)
        status, response = handle_evaluate(body)
        self.send_json(status, response)


def handle_evaluate(body: bytes) -> tuple[HTTPStatus, dict[str, Any]]:
    try:
        case_id, record, output = resolve_case(json.loads(body))
    except (GradeError, json.JSONDecodeError, UnicodeDecodeError) as error:
        return HTTPStatus.BAD_REQUEST, {"error": str(error)}
    try:
        with EVALUATION_LOCK:
            return HTTPStatus.OK, evaluate(case_id, record, output)
    except Exception as error:  # surfaced to the platform as a grading error
        return HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(error).__name__}: {error}"[:2000]}


def warm_up() -> None:
    """Score one empty object so every upstream module is imported and hot."""
    case_id = min(CASES, key=lambda key: CASES[key]["referenceUncompressedBytes"])
    request = {
        "protocolVersion": 1,
        "caseId": "warm-up",
        "output": "{}",
        "caseData": {"case": case_id},
        "attachments": [{"mediaType": "application/pdf", "sha256": CASES[case_id]["pdfSha256"]}],
    }
    status, response = handle_evaluate(json.dumps(request).encode())
    if status != HTTPStatus.OK:
        sys.stderr.write(f"Grader warm-up failed: {response}\n")
        os._exit(1)
    READY.set()


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    threading.Thread(target=warm_up, daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
