#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d -p "$(mkdir -p cloud3d/runs; echo cloud3d/runs)" studio.XXXXXXXX)
echo "$out"
python3 cloud3d/probe.py >"$out/environment.json"
cat "$out/environment.json"
"${BLENDER:-cloud3d/.runtime/blender}" -b --factory-startup --disable-autoexec --python-exit-code 1 -P cloud3d/studio.py -- "$out"
py=cloud3d/.runtime/venv/bin/python
"$py" .agents/skills/create-3d-model/references/modules/quality-refinement-autoloop/scripts/ralph_autoloop_plan.py --feedback "silhouette scale and shape; verify exported glb" --out "$out/plan.json"
for model in gem vase orrery; do
  dir="$out/$model"
  "$py" .agents/skills/blender-workbench/scripts/compare.py --candidate "$dir/hero.png" --reference "${REFERENCE_DIR:-$dir}/${REFERENCE_DIR:+$model/}pass0.png" --out "$dir/comparison" --align bbox > "$dir/metrics.json"
done
"$py" cloud3d/verify.py "$out"
