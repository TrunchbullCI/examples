"""Compare grader-container scores with upstream's runner and write parity/report.json.

    python3 -I parity/compare.py --upstream <upstream scores> --grader <grader scores> \
        [--timing <label>=<grader scores> ...] --out parity/report.json

A document matches when the container returns exactly (==, no tolerance)
the value F1, precision and recall upstream's runner computed for it, the same
set of extract_unified_* metrics with the same values, and, for the evidence
form, the same word and page grounding F1. Upstream records an evaluator
exception as a failed document that its aggregation counts as 0; the
container must then return 0 with status evaluation_error. The fenced variant
is compared with upstream's score for the unfenced object.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

GROUNDING = {"word_grounding_f1": "extract_unified_grounded_f1", "page_grounding_f1": "extract_unified_page_f1"}
VALUE = {"value_precision": "extract_unified_value_precision", "value_recall": "extract_unified_value_recall"}


def aggregate_key(aggregate: dict[str, float], suffix: str) -> float | None:
    keys = sorted(key for key in aggregate if key.endswith(suffix) and "@" not in key)
    return aggregate[keys[0]] if keys else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--grader", type=Path, required=True)
    parser.add_argument("--timing", nargs="*", default=[])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--environment", default="")
    args = parser.parse_args()
    upstream = json.loads(args.upstream.read_text())
    grader = json.loads(args.grader.read_text())
    pins = json.loads((Path(__file__).resolve().parent.parent / "grader" / "pins.json").read_text())

    mismatches: list[dict] = []
    variants: dict[str, dict] = {}
    for variant in ("perfect", "empty", "drop", "mutate", "evidence", "fenced"):
        source = "perfect" if variant == "fenced" else variant
        documents = upstream["variants"][source]["documents"]
        compared = identical = 0
        scores, passed = [], []
        for case_id, expected in sorted(documents.items()):
            got = grader.get(case_id, {}).get(variant)
            if got is None:
                mismatches.append({"case": case_id, "variant": variant, "problem": "missing grader result"})
                continue
            compared += 1
            response = got["response"]
            problems = []
            if got["status"] != 200:
                problems.append(f"HTTP {got['status']}: {response}")
            elif not expected["success"]:
                if response.get("score") != 0.0 or response.get("detailStatus") != "evaluation_error":
                    problems.append(
                        f"upstream failed ({expected['error']}) but grader returned {response.get('score')}"
                    )
            else:
                metrics = expected["metrics"]
                if response["score"] != metrics.get("extract_unified_value_f1"):
                    problems.append(f"value_f1 {response['score']} != {metrics.get('extract_unified_value_f1')}")
                if response["passed"] != (metrics.get("extract_unified_value_f1") == 1.0):
                    problems.append("passed differs from value_f1 == 1")
                if response.get("upstreamMetrics") != metrics:
                    problems.append("extract_unified_* metric set or values differ")
                returned = response.get("metrics") or {}
                for key, name in VALUE.items():
                    if returned.get(key) != metrics.get(name):
                        problems.append(f"{key} {returned.get(key)} != {metrics.get(name)}")
                for key, name in GROUNDING.items():
                    wanted = metrics.get(name) if variant == "evidence" else None
                    if returned.get(key) != wanted:
                        problems.append(f"{key} {returned.get(key)} != {wanted}")
            if problems:
                mismatches.append({"case": case_id, "variant": variant, "problems": problems})
            else:
                identical += 1
                scores.append(response["score"])
                passed.append(1.0 if response["passed"] else 0.0)
        aggregate = upstream["variants"][source]["aggregate"]
        upstream_value = aggregate_key(aggregate, "extract_unified_value_f1")
        summary = {
            "documents": compared,
            "identical": identical,
            "graderMeanValueF1": statistics.fmean(scores) if scores else None,
            "upstreamAggregateValueF1": upstream_value,
            "graderPerfectShare": statistics.fmean(passed) if passed else None,
            "upstreamPerfectShare": statistics.fmean(
                1.0 if d["success"] and d["metrics"].get("extract_unified_value_f1") == 1.0 else 0.0
                for d in documents.values()
            ),
            "upstreamFailedDocuments": sum(not d["success"] for d in documents.values()),
        }
        if variant == "evidence":
            for key, name in GROUNDING.items():
                values = [d["metrics"][name] for d in documents.values() if d["success"] and name in d["metrics"]]
                got_values = [
                    grader[c]["evidence"]["response"]["metrics"][key]
                    for c in documents
                    if key in ((grader.get(c, {}).get("evidence") or {}).get("response", {}).get("metrics") or {})
                ]
                summary[key] = {
                    "documentsEmitting": len(values),
                    "upstreamMean": statistics.fmean(values) if values else None,
                    "graderMean": statistics.fmean(got_values) if got_values else None,
                    "upstreamAggregate": aggregate_key(aggregate, name),
                }
        if (
            summary["upstreamAggregateValueF1"] is not None
            and summary["graderMeanValueF1"] is not None
            and identical == compared
            and not math.isclose(summary["upstreamAggregateValueF1"], summary["graderMeanValueF1"], abs_tol=1e-12)
        ):
            mismatches.append({"variant": variant, "problem": "aggregate value F1 differs"})
        variants[variant] = summary

    timing = {}
    for item in args.timing:
        label, path = item.split("=", 1)
        results = json.loads(Path(path).read_text())
        if isinstance(results, list):  # parity/timing.py
            rows = sorted(((entry["seconds"], entry["case"], entry["variant"]) for entry in results), reverse=True)
        else:  # parity/grader_scores.py
            rows = sorted(
                (
                    (entry["seconds"], case_id, variant)
                    for case_id, by_variant in results.items()
                    for variant, entry in by_variant.items()
                ),
                reverse=True,
            )
        seconds = [row[0] for row in rows]
        timing[label] = {
            "requests": len(rows),
            "maxSeconds": seconds[0],
            "p95Seconds": statistics.quantiles(seconds, n=20)[-1] if len(seconds) >= 20 else seconds[0],
            "medianSeconds": statistics.median(seconds),
            "over60Seconds": sum(value > 60 for value in seconds),
            "slowest": [{"case": c, "variant": v, "seconds": s} for s, c, v in rows[:10]],
        }

    report = {
        "result": "identical" if not mismatches else "mismatch",
        "upstreamCommit": pins["upstreamCommit"],
        "datasetRevision": pins["datasetRevision"],
        "method": (
            "Six deterministic synthetic predictions per case (parity/variants.py) scored by upstream's "
            "EvaluationRunner with the extract-bench evaluate defaults (parity/upstream_scores.py, outside Docker, "
            "references rebuilt from the Hugging Face rows) and by the grader container over HTTP "
            "(parity/grader_scores.py). Equality is exact."
        ),
        "environment": args.environment,
        "skippedOutputs": upstream["skipped"],
        "variants": variants,
        "mismatches": mismatches[:50],
        "mismatchCount": len(mismatches),
        "timing": timing,
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "result": report["result"],
                "mismatchCount": len(mismatches),
                "variants": {k: (v["documents"], v["identical"]) for k, v in variants.items()},
            }
        )
    )


if __name__ == "__main__":
    main()
