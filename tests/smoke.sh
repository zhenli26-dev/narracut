#!/usr/bin/env bash
# End-to-end smoke test. No footage or network required.
# Usage: bash tests/smoke.sh [workdir]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PYTHON:-python}"
WORK="${1:-$(mktemp -d)}"
D="$WORK/narracut-smoke"

echo "== capabilities =="
"$PY" "$ROOT/narracut.py" caps

echo "== demo =="
"$PY" "$ROOT/narracut.py" demo "$D"

echo "== build =="
"$PY" "$ROOT/narracut.py" build "$D/project"

echo "== render =="
"$PY" "$ROOT/narracut.py" render "$D/project" --orientation both

echo "== qc =="
"$PY" "$ROOT/narracut.py" qc "$D/project" \
  "$D/project/output/landscape-1920.mp4" --out review/qc.jpg

echo
echo "== assertions =="
"$PY" - "$D" <<'PY'
import json, subprocess, sys
from pathlib import Path

d = Path(sys.argv[1]) / "project"
ok = True

for name, expected in (("landscape-1920.mp4", (1920, 1080)),
                       ("vertical-1080.mp4", (1080, 1920))):
    f = d / "output" / name
    if not f.exists():
        print("FAIL missing", f); ok = False; continue
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True)
    wh = tuple(int(x) for x in r.stdout.strip().split(",")[:2])
    if wh != expected:
        print("FAIL %s is %s, expected %s" % (name, wh, expected)); ok = False
    else:
        print("ok  %s %sx%s" % (name, wh[0], wh[1]))

plan = json.loads((d / "plan" / "edit_plan.json").read_text(encoding="utf-8"))
subs = json.loads((d / "plan" / "subs.json").read_text(encoding="utf-8"))
print("ok  plan: %d shots, %.1fs, %d captions" % (plan["n_shots"], plan["total"], len(subs)))
if not subs:
    print("FAIL no captions generated"); ok = False
if not (d / "review" / "qc.jpg").exists():
    print("FAIL no QC sheet"); ok = False

sys.exit(0 if ok else 1)
PY

echo
echo "smoke test passed. artefacts in $D"
