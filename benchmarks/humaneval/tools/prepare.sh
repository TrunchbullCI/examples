#!/bin/sh
# Fetches the pinned HumanEvalPlus release file into grader/data/ and
# verifies it, then checks that data/prompts.jsonl was built from it.
#
#   benchmarks/humaneval/tools/prepare.sh
#
# The file carries HumanEval's canonical solutions and the HumanEval+ test
# inputs. It is a protected object in a Trunchbull Repository (see
# trunchbull.data.json and .trunchbullignore), so it is not in Git.
set -eu

PORT_DIR=$(cd "$(dirname "$0")/.." && pwd)
URL=https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus.jsonl.gz
TARGET="$PORT_DIR/grader/data/HumanEvalPlus-v0.1.10.jsonl.gz"
SHA256=272720b90ac375502c8ed23cd791c2a93dfb22a911641a494da74a426c09f101

mkdir -p "$(dirname "$TARGET")"
if [ ! -f "$TARGET" ] || [ "$(shasum -a 256 "$TARGET" | cut -d' ' -f1)" != "$SHA256" ]; then
  curl -fsSL -o "$TARGET.partial" "$URL"
  mv "$TARGET.partial" "$TARGET"
fi
ACTUAL=$(shasum -a 256 "$TARGET" | cut -d' ' -f1)
if [ "$ACTUAL" != "$SHA256" ]; then
  rm -f "$TARGET"
  echo "HumanEvalPlus v0.1.10 has sha256 $ACTUAL, expected $SHA256" >&2
  exit 1
fi
python3 -I "$PORT_DIR/tools/build_prompts.py" --check
