#!/bin/sh
# Makes the kit the app sets its engine up from (see setup.js): uv, the package list and the engine.
#   sh build/kit.sh          kit/      for Windows, goes in the installer
#   sh build/kit.sh mac      kit-mac/  for this Mac, to test setup for real
set -e
cd "$(dirname "$0")/.."; REPO=$(cd ../.. && pwd); PY="$REPO/.venv/bin/python"; UV=0.14.0
case "${1:-win}" in
  win) OUT=kit; FILE=uv-x86_64-pc-windows-msvc.zip; SUM=4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f; EXE=uv.exe;;
  mac) OUT=kit-mac; FILE=uv-aarch64-apple-darwin.tar.gz; SUM=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1; EXE=uv;;
  *) echo "win or mac"; exit 2;;
esac
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; mkdir -p "$OUT"
if [ "$(cat "$OUT/uv.version" 2>/dev/null)" != "$UV" ]; then
  curl -fsSL -o "$T/$FILE" "https://github.com/astral-sh/uv/releases/download/$UV/$FILE"
  echo "$SUM  $T/$FILE" | shasum -a 256 -c - >/dev/null || { echo "uv's checksum is wrong: not using it"; exit 1; }
  mkdir "$T/uv"; tar -xf "$T/$FILE" -C "$T/uv"; mv "$(find "$T/uv" -type f -name "$EXE")" "$OUT/$EXE"; echo $UV > "$OUT/uv.version"
fi
# the engine, built from a copy so nothing is left behind in the repo
mkdir "$T/src"; (cd "$REPO" && cp -R pyproject.toml README.md LICENSE engine "$T/src/"); find "$T/src" -name '*.egg-info' -prune -exec rm -rf {} +
rm -f "$OUT"/*.whl; "$PY" -m pip wheel -q --no-deps -w "$OUT" "$T/src"
if [ "$OUT" = kit ]; then cp engine-lock.txt "$OUT/"; else sh build/lock.sh mac "$OUT/engine-lock.txt"; fi
ls -l "$OUT"
