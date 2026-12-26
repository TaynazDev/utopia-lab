#!/bin/sh
# Writes engine-lock.txt: every package the engine needs on Windows, with checksums, at the versions in this checkout's .venv
# (the ones the tests run on). Run it after changing the engine's dependencies.   sh build/lock.sh [win|mac] [file]
set -e
cd "$(dirname "$0")/.."; REPO=$(cd ../.. && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
UV=${UTOPIA_UV:-$(command -v uv || echo kit-mac/uv)}
cp build/overrides.txt "$T/over.txt"; PLATFORM=x86_64-pc-windows-msvc
if [ "$1" = mac ]; then PLATFORM=aarch64-apple-darwin; export MACOSX_DEPLOYMENT_TARGET=14.0; echo "pywebview ; sys_platform == 'never'" >> "$T/over.txt"; fi # the Mac's own window isn't used here
"$REPO/.venv/bin/python" -m pip freeze | grep -E '^[A-Za-z0-9._-]+==' | grep -vE '^(sox|ncls)==' > "$T/tested.txt" # those two have no ready-made package at the tested version
"$UV" pip compile "$REPO/pyproject.toml" --python-platform $PLATFORM --python-version 3.13 --only-binary :all: --override "$T/over.txt" -c "$T/tested.txt" --generate-hashes --no-annotate --no-header -q -o "$T/lock.txt"
mv "$T/lock.txt" "${2:-engine-lock.txt}"
