#!/bin/bash
# Shared by CI and the release gate. Uses an isolated runner profile/library.
set -euo pipefail
: "${RUNNER_TEMP:?This script requires a disposable RUNNER_TEMP directory}"
if [[ ! -d /Applications/calibre.app ]]; then
  brew install --cask calibre
fi
export CALIBRE_CONFIG_DIRECTORY="$RUNNER_TEMP/calibre-tailnet-profile"
export TAILNET_TEST_LIBRARY="$RUNNER_TEMP/calibre-tailnet-library"
mkdir -p "$CALIBRE_CONFIG_DIRECTORY" "$TAILNET_TEST_LIBRARY"
/Applications/calibre.app/Contents/MacOS/calibre-debug -c 'import sys; from calibre.db.legacy import LibraryDatabase; db=LibraryDatabase(sys.argv[1]); db.close()' "$TAILNET_TEST_LIBRARY"
/Applications/calibre.app/Contents/MacOS/calibre-customize -a dist/Calibre-Tailnet-0.1.1.zip
QT_QPA_PLATFORM=offscreen /Applications/calibre.app/Contents/MacOS/calibre-debug -e scripts/calibre_smoke.py
python scripts/lifecycle_smoke.py
