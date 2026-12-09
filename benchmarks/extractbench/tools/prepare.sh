#!/bin/sh
# Download, verify, and package the ExtractBench dataset with the pinned
# upstream toolchain.
#
#   benchmarks/extractbench/tools/prepare.sh [cache-directory]
#
# tools/prepare.py runs inside the grader image's "upstream" stage
# (grader/Dockerfile): the digest-pinned linux/amd64 Python image with
# upstream ExtractBench installed from its own uv.lock. The reference sidecars
# are therefore rebuilt by upstream's own code, and the recorded gzip hashes
# are reproducible on any Docker host.
set -eu

PORT_DIR=$(cd "$(dirname "$0")/.." && pwd)
CACHE_DIR=${1:-"$PORT_DIR/.cache"}
mkdir -p "$CACHE_DIR"
IMAGE=trunchbull-extractbench-prepare

docker build --quiet --platform linux/amd64 --target upstream -t "$IMAGE" "$PORT_DIR/grader" > /dev/null
docker run --rm --platform linux/amd64 \
  --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e PYTHONHASHSEED=0 \
  -v "$PORT_DIR:/port" -v "$CACHE_DIR:/cache" \
  "$IMAGE" python -I /port/tools/prepare.py --port /port --cache /cache
