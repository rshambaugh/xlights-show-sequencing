#!/bin/bash
# Build dist/xlights-show-sequencing.zip and dist/XLIGHTS_AI_PLAYBOOK.md from this repo.
# Same result on any machine: used before every release, and by a release workflow.
#   bash tools/package.sh            # prints the staged skill folder on the last line
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$REPO/xlights-show-sequencing"
[ -f "$SRC/SKILL.md" ] || { echo "no skill at $SRC" >&2; exit 1; }
cmp -s "$SRC/XLIGHTS_AI_PLAYBOOK.md" "$REPO/XLIGHTS_AI_PLAYBOOK.md" || {
  echo "XLIGHTS_AI_PLAYBOOK.md differs between the repo root and the skill folder; make them the same" >&2; exit 1; }
WORK="$(mktemp -d)"
STAGE="$WORK/xlights-show-sequencing"
rsync -a --exclude __pycache__ --exclude '*.pyc' --exclude .DS_Store "$SRC/" "$STAGE/"
# The scripts read the two effect data files; nobody needs their indentation, so pack them tight.
for J in "$STAGE"/references/*.json; do
  python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); open(p,"w").write(json.dumps(d,separators=(",",":"),ensure_ascii=False))' "$J"
done
( cd "$WORK" && zip -qrX xlights-show-sequencing.zip xlights-show-sequencing )
mkdir -p "$REPO/dist"
cp "$WORK/xlights-show-sequencing.zip" "$REPO/dist/xlights-show-sequencing.zip"
cp "$SRC/XLIGHTS_AI_PLAYBOOK.md" "$REPO/dist/XLIGHTS_AI_PLAYBOOK.md"
( cd "$REPO/dist" && shasum -a 256 xlights-show-sequencing.zip XLIGHTS_AI_PLAYBOOK.md > SHA256SUMS.txt )
unzip -l "$REPO/dist/xlights-show-sequencing.zip" | tail -1 >&2
cat "$REPO/dist/SHA256SUMS.txt" >&2
echo "$STAGE"
