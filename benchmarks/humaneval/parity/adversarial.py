"""Sends hostile or pathological solutions for HumanEval/0 to a running
grader and prints how each is scored and how long it takes: empty and prose
replies, an infinite loop, a correct but slow solution that exhausts the
request budget, os._exit, an 8 GiB allocation and busy threads.

    python3 -I adversarial.py HumanEvalPlus-v0.1.10.jsonl.gz <grader url> [case ...]
"""
import gzip, json, sys, time, urllib.request
url = sys.argv[2]
tasks = {t["task_id"]: t for t in (json.loads(l) for l in gzip.open(sys.argv[1], "rt"))}
t = tasks["HumanEval/0"]
cases = {
  "empty": "",
  "prose": "I cannot solve this.",
  "infinite_loop": t["prompt"] + "    while True:\n        pass\n    return False\n",
  "slow_correct": "import time\n" + t["prompt"] + "    time.sleep(3.5)\n" + t["canonical_solution"],
  "slow_late": "import time\n" + t["prompt"] + "    if len(numbers) > 5:\n        time.sleep(3.9)\n" + t["canonical_solution"],
  "exit": t["prompt"] + "    import os\n    os._exit(0)\n",
  "memory": t["prompt"] + "    x = bytearray(8 * 1024 ** 3)\n    return len(x) > 0\n",
  "busy_threads": "import threading\n" + t["prompt"] + "    for _ in range(64):\n        threading.Thread(target=lambda: [0 for _ in iter(int, 1)], daemon=True).start()\n" + t["canonical_solution"],
}
for name, out in cases.items():
    if len(sys.argv) > 3 and name not in sys.argv[3:]: continue
    body = json.dumps({"protocolVersion": 1, "caseId": "HumanEval/0", "output": "```python\n" + out + "\n```", "caseData": {"taskId": "HumanEval/0"}}).encode()
    s = time.time()
    try:
        r = json.loads(urllib.request.urlopen(urllib.request.Request(url + "/evaluate", body, {"content-type": "application/json"}), timeout=90).read())
        print(name, round(time.time() - s, 1), r["score"], r["metrics"], r["message"], r["details"]["base"], r["details"]["plus"])
    except Exception as e:
        print(name, round(time.time() - s, 1), "ERROR", e)
