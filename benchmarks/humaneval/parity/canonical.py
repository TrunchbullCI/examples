"""Sends every task's canonical solution, in a Markdown code block, to a
running grader; each must pass base and plus. Prints the slowest checks.

    python3 -I canonical.py HumanEvalPlus-v0.1.10.jsonl.gz <grader url>
"""
import gzip, json, sys, time, urllib.request
url = sys.argv[2]
tasks = [json.loads(l) for l in gzip.open(sys.argv[1], "rt")]
slow = []
fails = []
start = time.time()
for t in tasks:
    out = "```python\n" + t["prompt"] + t["canonical_solution"] + "\n```"
    body = json.dumps({"protocolVersion": 1, "caseId": t["task_id"], "output": out, "caseData": {"taskId": t["task_id"]}}).encode()
    s = time.time()
    r = json.loads(urllib.request.urlopen(urllib.request.Request(url + "/evaluate", body, {"content-type": "application/json"}), timeout=70).read())
    d = time.time() - s
    slow.append((round(d, 2), t["task_id"], r["details"]["base"]["seconds"], (r["details"]["plus"] or {}).get("seconds")))
    if r["score"] != 1 or r["metrics"]["plus_pass"] != 1:
        fails.append((t["task_id"], r["message"]))
slow.sort(reverse=True)
print(json.dumps({"tasks": len(tasks), "fails": fails, "totalSeconds": round(time.time() - start, 1), "slowest": slow[:8]}, indent=1))
