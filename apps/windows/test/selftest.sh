#!/bin/sh
# Runs the app's self-test on copies of songs. Each group of screens gets its own app, home and copies, so they run at the same time.
#   sh test/selftest.sh [folder for the pictures] [a results folder to copy, more...]
# UTOPIA_ONLY=setup starts with no engine and sets it up for real (sh build/kit.sh mac first; it downloads about 500 MB).
# UTOPIA_ONLY=monkey presses random buttons for 45 seconds (UTOPIA_SEED=n picks which). At most two at once: more chokes the graphics chip.
# UTOPIA_ONLY=notes,play runs just those, in one app. UTOPIA_ANALYZE=track.wav also reads a real track (minutes).
cd "$(dirname "$0")/.." || exit 1
OUT=${1:-/tmp/utopia-windows-test}; [ $# -gt 0 ] && shift
[ $# -gt 0 ] || set -- "$HOME/Music/utopia.lab/example_track"
export UTOPIA_BIN="${UTOPIA_BIN:-$(cd ../.. && pwd)/.venv/bin/utopia}"
LOGS=$(mktemp -d)
# UTOPIA_APP=path/to/the/packaged/app tests that instead (UTOPIA_PACK_TEST=1 npx electron-builder --mac --config electron-builder.js makes one)
one() { # name, parts, songs...
  name=$1; parts=$2; shift 2; T=$(mktemp -d); mkdir -p "$T/Music/utopia.lab"
  for s in "$@"; do cp -R "$s" "$T/Music/utopia.lab/"; done
  BIN=$UTOPIA_BIN KIT=; [ "$parts" = setup ] && { BIN= KIT="$PWD/kit-mac"; }
  UTOPIA_BIN="$BIN" UTOPIA_KIT="$KIT" UTOPIA_ONLY="$parts" UTOPIA_TEST="$OUT" UTOPIA_HOME="$T" UTOPIA_DATA="$T/data" ${UTOPIA_APP:-npx electron .} > "$LOGS/$name.log" 2>&1
  echo $? > "$LOGS/$name.code"; rm -rf "$T"
}
if [ -n "$UTOPIA_ONLY" ]; then groups="$UTOPIA_ONLY"
else groups="play,overview,stems,mix sounds,recipe,notes,sample library,learn,rebuilds,guide,tutorials,genres,example,skill,options,ask,reaper,fl tapes,many,gpu"; [ -n "$UTOPIA_ANALYZE" ] && groups="$groups analyze"; fi
n=0; for g in $groups; do n=$((n+1)); one "$n" "$g" "$@" & done; wait
bad=0; for f in "$LOGS"/*.log; do grep -v "sandbox_extension\|^$" "$f"; [ "$(cat "${f%.log}.code")" = 0 ] || bad=1; done
rm -rf "$LOGS"; [ $bad = 0 ] && echo "EVERY GROUP PASSED" || echo "SOMETHING FAILED"; exit $bad
