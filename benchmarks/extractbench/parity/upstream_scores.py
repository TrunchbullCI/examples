"""Score the parity predictions with upstream ExtractBench's own runner.

Runs in an environment with the vendored upstream installed (parity/run.sh
uses "uv sync" in grader/upstream, outside Docker). It does not read the
port's gzipped references: it rebuilds the dataset directory straight from
the pinned Hugging Face rows with upstream's _write_sidecar, writes each
prediction as the .result.json a direct-model pipeline saves, and scores each
variant with EvaluationRunner.run_evaluation using the "extract-bench
evaluate run" defaults. Output: one JSON file of per-document metrics and
upstream's aggregate metrics per variant.

    python -I parity/upstream_scores.py --port . --snapshot <hf snapshot> --work <dir> --out <file>
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from variants import VARIANTS, iter_outputs  # noqa: E402

from extract_bench.data.download import _write_sidecar  # noqa: E402
from extract_bench.evaluation.runner import EvaluationRunner  # noqa: E402
from extract_bench.inference.providers.extract.agent_evidence import citations_from_agent_file  # noqa: E402
from extract_bench.schemas.extract_output import ExtractOutput  # noqa: E402
from extract_bench.schemas.pipeline_io import InferenceRequest, InferenceResult  # noqa: E402
from extract_bench.schemas.product import ProductType  # noqa: E402

MAX_OUTPUT_BYTES = 7_500_000  # the grader request (8 MB) also carries the envelope


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    shutil.rmtree(args.work, ignore_errors=True)
    dataset = args.work / "dataset"
    rows = {}
    for split in ("short", "medium", "long"):
        for line in (args.snapshot / f"{split}.jsonl").read_text("utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows[row["pdf"]] = row
    cases = [json.loads(line) for line in (args.port / "data" / "cases.jsonl").read_text().splitlines()]
    for case in cases:
        row = rows[case["document"]]
        _write_sidecar(row, dataset / case["split"], args.snapshot)

    skipped = []
    now = datetime.now(UTC)
    for case_id, record, variant, text in iter_outputs(args.port):
        if variant == "fenced":
            continue
        if len(text.encode()) > MAX_OUTPUT_BYTES:
            skipped.append({"case": case_id, "variant": variant, "bytes": len(text.encode())})
            continue
        value = json.loads(text)
        field_citations = []
        if variant == "evidence":
            field_citations, _ = citations_from_agent_file(value["field_citations"])
            value = value["extracted_data"]
        example_id = f"{record['split']}/{record['stem']}"
        result = InferenceResult(
            request=InferenceRequest(
                example_id=example_id,
                source_file_path=str(dataset / record["split"] / f"{record['stem']}.pdf"),
                product_type=ProductType.EXTRACT,
            ),
            pipeline_name=variant,
            product_type=ProductType.EXTRACT,
            raw_output={"data": value},
            output=ExtractOutput(
                task_type="extract",
                example_id=example_id,
                pipeline_name=variant,
                extracted_data=value,
                field_citations=field_citations,
            ),
            started_at=now,
            completed_at=now,
            latency_in_ms=0,
        )
        path = args.work / "output" / variant / record["split"] / f"{record['stem']}.result.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result.model_dump_json())

    by_example = {
        f"{r['split']}/{r['stem']}": case_id
        for case_id, r in json.loads((args.port / "grader" / "cases.json").read_text()).items()
    }
    report = {"skipped": skipped, "variants": {}}
    for variant in VARIANTS:
        if variant == "fenced":
            continue
        # The arguments EvaluationCLI.run passes by default (export_html=True
        # turns on collect_grounding).
        runner = EvaluationRunner(
            output_dir=args.work / "output" / variant,
            test_cases_dir=dataset,
            multi_task=True,
            enable_teds=False,
            skip_rules=False,
            layout_ontology="basic",
            verified_only=False,
            collect_grounding=True,
            omniextractbench=False,
        )
        log = io.StringIO()
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            summary = runner.run_evaluation(product_type="extract", use_rich=False)
        documents = {}
        for result in summary.per_example_results:
            documents[by_example[result.example_id]] = {
                "success": result.success,
                "error": result.error,
                "metrics": {
                    metric.metric_name: metric.value
                    for metric in result.metrics
                    if metric.metric_name.startswith("extract_unified_") and "@" not in metric.metric_name
                },
            }
        report["variants"][variant] = {
            "documents": documents,
            "aggregate": {
                key: value
                for key, value in summary.aggregate_metrics.items()
                if "extract_unified_" in key and "@" not in key
            },
            "totals": {"total": summary.total_examples, "successful": summary.successful, "failed": summary.failed},
        }
        print(variant, summary.total_examples, summary.successful, summary.failed, flush=True)
    args.out.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
