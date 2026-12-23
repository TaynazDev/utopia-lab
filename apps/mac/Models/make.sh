#!/bin/sh
# Rebuilds every model in this folder: each NAME.py becomes NAME.usdz. Needs Blender.
# Run from anywhere: sh apps/mac/Models/make.sh [name ...]
set -e
cd "$(dirname "$0")"
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
names=${*:-$(ls *.py | sed 's/\.py$//')}
for n in $names; do
  "$BLENDER" -b --factory-startup -P "$n.py" -- "$(pwd)/$n.usdz" 2>&1 | grep -E "wrote|Error|Traceback|line [0-9]" || true
done
