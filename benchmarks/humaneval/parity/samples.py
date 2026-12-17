"""Turns an EvalPlus v0.1.0 sample archive (<model>.zip, one folder per task
with 0.py) into JSONL rows {"task_id", "raw"}."""

import json
import sys
import zipfile

archive, target = sys.argv[1], sys.argv[2]
rows = {}
with zipfile.ZipFile(archive) as bundle:
    for name in bundle.namelist():
        parts = name.split("/")
        if len(parts) >= 2 and parts[-1] == "0.py" and parts[-2].startswith("HumanEval_"):
            rows[parts[-2].replace("_", "/")] = bundle.read(name).decode("utf-8")
if len(rows) != 164:
    sys.exit(f"{archive}: expected 164 tasks, found {len(rows)}")
with open(target, "w") as out:
    for task_id in sorted(rows, key=lambda key: int(key.split("/")[1])):
        out.write(json.dumps({"task_id": task_id, "raw": rows[task_id]}) + "\n")
