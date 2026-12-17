#!/usr/bin/env bash
# Replays EvalPlus's published greedy HumanEval samples (release v0.1.0)
# through upstream's sanitize + evaluate (in the grader image) and through
# the grader, and compares every task's base and plus result. Also checks
# that every canonical solution passes. Needs Docker, curl and python3, and
# grader/data/ from tools/prepare.sh. Usage: parity/run.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
data="$here/../grader/data/HumanEvalPlus-v0.1.10.jsonl.gz"
image="tb-humaneval-grader:parity"
work="$(mktemp -d)"
trap 'docker rm -f humaneval-parity >/dev/null 2>&1 || true; rm -rf "$work"' EXIT

models="gpt-4_temp_0.0:7281a89bfd683ec83ea8bdaf19e2c2d230cda2a4818ddb0761974a52f1172520
gpt-4-1106-preview_temp_0.0:cad51c9c1d1f0491adc79cbb5739e10891472497e391d510cbd27ed9707b6015
chatgpt_temp_0.0:456a49813ad3afac920b92e53d921cf0a2693f06cb980a85a2ef2e55a717dd47
code-llama-13b_temp_0.0:f73f004315dcab4fdf5a941c2429890de63e475b8873e4047fb0f9d26433f977
codegen-2b_temp_0.0:9e5a3c8327401098e8d85d1a079bc1d9aed76bef8edefdd704ee14782109bf4f"

docker build -q -t "$image" "$here/../grader" >/dev/null
docker run -d --rm --name humaneval-parity -p 127.0.0.1:18091:8080 "$image" >/dev/null
until curl -fsS http://127.0.0.1:18091/health >/dev/null 2>&1; do sleep 1; done
python3 -I "$here/canonical.py" "$data" http://127.0.0.1:18091

for entry in $models; do
  model="${entry%%:*}"
  sha="${entry##*:}"
  curl -fsSL -o "$work/$model.zip" "https://github.com/evalplus/evalplus/releases/download/v0.1.0/$model.zip"
  echo "$sha  $work/$model.zip" | shasum -a 256 -c - >/dev/null
  python3 -I "$here/samples.py" "$work/$model.zip" "$work/$model.raw.jsonl"
  docker run --rm --network none -u "$(id -u)" -v "$work:/work" -v "$here:/parity:ro" "$image" \
    python -I /parity/upstream_eval.py "/work/$model.raw.jsonl" "/work/$model.results.json" >/dev/null 2>&1
  echo "$model"
  python3 -I "$here/compare.py" "$work/$model.raw.jsonl" "$work/$model.results.json" http://127.0.0.1:18091
done
