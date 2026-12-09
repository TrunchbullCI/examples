"""Deterministic synthetic predictions for the parity check (stdlib only).

Each case's reference sidecar (grader/references) yields these outputs:

- perfect:   the reference expected_output.
- empty:     {}.
- drop:      about 15% of list rows removed and 10% of scalars set to null.
- mutate:    scalars reformatted or changed (case, whitespace, typographic
             quotes, number formatting, small numeric errors), some lists
             reversed, and an extra key added.
- evidence:  the evidence form {"extracted_data", "field_citations"} with the
             reference values and citations built from the reference's
             evidence boxes; some boxes moved, some pages wrong, some omitted.
- fenced:    the perfect object inside a Markdown json code fence. Upstream
             never sees fences (it uses structured output), so this variant is
             compared with upstream's perfect score.

Every random choice is seeded by the case ID and variant, so both sides of
the parity check score identical bytes.
"""

from __future__ import annotations

import copy
import gzip
import json
import random
from collections.abc import Iterator
from pathlib import Path
from typing import Any

VARIANTS = ("perfect", "empty", "drop", "mutate", "evidence", "fenced")


def rng(case_id: str, variant: str) -> random.Random:
    return random.Random(f"{case_id}:{variant}")


def drop(value: Any, r: random.Random) -> Any:
    if isinstance(value, dict):
        return {key: drop(item, r) for key, item in value.items()}
    if isinstance(value, list):
        return [drop(item, r) for item in value if r.random() >= 0.15]
    return None if r.random() < 0.10 else value


def mutate_scalar(value: Any, r: random.Random) -> Any:
    roll = r.random()
    if isinstance(value, bool) or value is None:
        return (not value) if isinstance(value, bool) and roll < 0.1 else value
    if isinstance(value, (int, float)):
        if roll < 0.15:
            return value * 1.01 + 1
        if roll < 0.30:
            return f"{value:,}" if isinstance(value, int) else f"{value:.2f}"
        return value
    if isinstance(value, str):
        if roll < 0.10:
            return value.upper()
        if roll < 0.20:
            return f"  {value} "
        if roll < 0.30:
            return value.replace("'", "\u2019").replace('"', "\u201c")
        if roll < 0.40:
            return value[:-1] if value else "x"
        return value
    return value


def mutate(value: Any, r: random.Random) -> Any:
    if isinstance(value, dict):
        out = {key: mutate(item, r) for key, item in value.items()}
        if r.random() < 0.05:
            out["trunchbull_extra_field"] = "extra"
        return out
    if isinstance(value, list):
        out = [mutate(item, r) for item in value]
        return list(reversed(out)) if r.random() < 0.2 else out
    return mutate_scalar(value, r)


def citations(reference: dict[str, Any], r: random.Random) -> list[dict[str, Any]]:
    rules = reference.get("_field_rules") or {}
    out = []
    for path, rule in sorted(rules.items()) if isinstance(rules, dict) else []:
        for evidence in rule.get("evidence") or []:
            bbox, page = evidence.get("bbox"), evidence.get("page")
            if not isinstance(page, int) or not (isinstance(bbox, list) and len(bbox) == 4):
                continue
            roll = r.random()
            if roll < 0.10:
                continue
            x, y, w, h = bbox
            if roll < 0.25:
                x = min(max(x + w, 0.0), 0.98)
            elif roll < 0.35:
                page += 1
            out.append({"field_path": path, "page": page, "bbox": [x, y, w, h]})
            break
    return out


def output_text(case_id: str, reference: dict[str, Any], variant: str) -> str:
    expected = reference.get("expected_output")
    r = rng(case_id, variant)
    if variant == "perfect":
        return json.dumps(expected, ensure_ascii=False)
    if variant == "empty":
        return "{}"
    if variant == "drop":
        return json.dumps(drop(copy.deepcopy(expected), r), ensure_ascii=False)
    if variant == "mutate":
        return json.dumps(mutate(copy.deepcopy(expected), r), ensure_ascii=False)
    if variant == "evidence":
        envelope = {"extracted_data": expected, "field_citations": citations(reference, r)}
        return json.dumps(envelope, ensure_ascii=False)
    if variant == "fenced":
        return "```json\n" + json.dumps(expected, ensure_ascii=False, indent=2) + "\n```"
    raise ValueError(variant)


def iter_outputs(port: Path, cases: list[str] | None = None) -> Iterator[tuple[str, dict[str, Any], str, str]]:
    """(case ID, grader case record, variant, output text) for every case and variant."""
    records = json.loads((port / "grader" / "cases.json").read_text())
    for case_id in cases or sorted(records):
        record = records[case_id]
        reference = json.loads(gzip.decompress((port / "grader" / record["reference"]).read_bytes()))
        for variant in VARIANTS:
            yield case_id, record, variant, output_text(case_id, reference, variant)
