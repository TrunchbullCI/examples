"""Posts each raw sample to a running grader and compares the base and plus
results with upstream evalplus.evaluate's results.

    python3 -I compare.py raw.jsonl results.json <grader url>
"""

import json
import sys
import urllib.request

source, results, url = sys.argv[1], sys.argv[2], sys.argv[3].rstrip("/")
upstream = json.load(open(results))["eval"]
mismatches = []
totals = {"tasks": 0, "grader_base": 0, "grader_plus": 0, "upstream_base": 0, "upstream_plus": 0}
slowest = 0.0
for line in open(source):
    row = json.loads(line)
    body = json.dumps({"protocolVersion": 1, "caseId": row["task_id"], "output": row["raw"], "caseData": {"taskId": row["task_id"]}}).encode()
    request = urllib.request.Request(url + "/evaluate", data=body, headers={"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=70) as response:
        graded = json.loads(response.read())
    seconds = graded["details"]["base"]["seconds"] + ((graded["details"]["plus"] or {}).get("seconds") or 0)
    slowest = max(slowest, seconds)
    result = upstream[row["task_id"]][0]
    upstream_base = result["base_status"] == "pass"
    upstream_plus = upstream_base and result["plus_status"] == "pass"
    grader_base = graded["score"] == 1.0
    grader_plus = graded["metrics"]["plus_pass"] == 1.0
    totals["tasks"] += 1
    totals["grader_base"] += grader_base
    totals["grader_plus"] += grader_plus
    totals["upstream_base"] += upstream_base
    totals["upstream_plus"] += upstream_plus
    if (grader_base, grader_plus) != (upstream_base, upstream_plus):
        mismatches.append({
            "task": row["task_id"],
            "grader": graded["message"],
            "upstream": f"base {result['base_status']}, plus {result['plus_status']}",
        })
print(json.dumps({**totals, "slowestCheckSeconds": round(slowest, 3), "mismatches": mismatches}))
sys.exit(1 if mismatches else 0)
