#!/usr/bin/env bash
# Replays upstream's 541 GPT-4 responses through upstream's evaluation_main
# (RUNS times, in the grader image) and through the grader, then compares
# them per instruction. Needs Docker and python3. Usage: parity/run.sh [RUNS]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
runs="${1:-5}"
image="tb-ifeval-grader:parity"
work="$(mktemp -d)"
trap 'docker rm -f ifeval-parity >/dev/null 2>&1 || true; rm -rf "$work"' EXIT

docker build -q -t "$image" "$here/../grader" >/dev/null
python3 -I "$here/parity.py" "$here/input_response_data_gpt4_20231107_145030.jsonl" prepare "$work/responses.jsonl"
for run in $(seq 1 "$runs"); do
  mkdir -p "$work/upstream-$run"
  docker run --rm --network none -u "$(id -u)" \
    -v "$work:/work" -w /opt/ifeval/upstream "$image" \
    python -m instruction_following_eval.evaluation_main \
      --input_data=/opt/ifeval/upstream/instruction_following_eval/data/input_data.jsonl \
      --input_response_data=/work/responses.jsonl \
      --output_dir="/work/upstream-$run" >/dev/null 2>&1
done
docker run -d --rm --name ifeval-parity -p 127.0.0.1:18081:8080 "$image" >/dev/null
until curl -fsS http://127.0.0.1:18081/health >/dev/null 2>&1; do sleep 1; done
for run in $(seq 1 "$runs"); do
  echo "upstream run $run"
  python3 -I "$here/parity.py" "$here/input_response_data_gpt4_20231107_145030.jsonl" compare http://127.0.0.1:18081 "$work/upstream-$run"
done
