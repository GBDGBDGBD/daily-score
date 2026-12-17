#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d -p "$(mkdir -p cloud3d/runs; echo cloud3d/runs)" studio.XXXXXXXX)
echo "$out"
python3 cloud3d/probe.py >"$out/environment.json"
cat "$out/environment.json"
cloud3d/.runtime/blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P cloud3d/studio.py -- "$out"
