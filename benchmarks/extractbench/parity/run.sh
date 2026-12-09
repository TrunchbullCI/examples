#!/bin/sh
# Grader parity: score six synthetic predictions per case with upstream's own
# runner and with the grader container, then compare them exactly.
#
#   benchmarks/extractbench/parity/run.sh [work-directory]
#
# Needs Docker, uv and the generated dataset (tools/prepare.sh). The container
# runs as linux/amd64 with one CPU and 6 GB, the shape of the standard-2
# instance its benchmark.config.ts declares. Upstream runs outside Docker
# from the vendored source, installed with its own uv.lock.
set -eu

PORT_DIR=$(cd "$(dirname "$0")/.." && pwd)
WORK=${1:-"$PORT_DIR/.cache/parity"}
SNAPSHOT="$PORT_DIR/.cache/$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["datasetRevision"])' "$PORT_DIR/grader/pins.json")"
IMAGE=trunchbull-extractbench-grader:parity
NAME=trunchbull-extractbench-parity
mkdir -p "$WORK"

docker build --quiet --platform linux/amd64 -t "$IMAGE" "$PORT_DIR/grader" > /dev/null
docker rm -f "$NAME" > /dev/null 2>&1 || true
docker run -d --name "$NAME" --platform linux/amd64 --cpus=1 --memory=6g -p 127.0.0.1:18080:8080 "$IMAGE" > /dev/null
trap 'docker rm -f "$NAME" > /dev/null 2>&1 || true' EXIT
until curl -fs http://127.0.0.1:18080/health > /dev/null; do sleep 1; done
python3 -I "$PORT_DIR/parity/grader_scores.py" --port "$PORT_DIR" --url http://127.0.0.1:18080 --out "$WORK/grader.json"
python3 -I "$PORT_DIR/parity/timing.py" --port "$PORT_DIR" --url http://127.0.0.1:18080 --out "$WORK/timing.json" > /dev/null

rm -rf "$WORK/upstream" && cp -R "$PORT_DIR/grader/upstream" "$WORK/upstream"
(cd "$WORK/upstream" && uv sync --quiet --frozen --no-dev --python 3.12)
"$WORK/upstream/.venv/bin/python" -I "$PORT_DIR/parity/upstream_scores.py" \
  --port "$PORT_DIR" --snapshot "$SNAPSHOT" --work "$WORK/upstream-run" --out "$WORK/upstream.json"

python3 -I "$PORT_DIR/parity/compare.py" --upstream "$WORK/upstream.json" --grader "$WORK/grader.json" \
  --timing "all-requests=$WORK/grader.json" "largest-references=$WORK/timing.json" --out "$PORT_DIR/parity/report.json" \
  --environment "grader: linux/amd64 container, --cpus=1 --memory=6g, on $(uname -sm); upstream: native $(uname -sm)"
