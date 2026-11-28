#!/bin/sh
# Re-render the README images from their HTML sources (macOS, Google Chrome).
set -e
cd "$(dirname "$0")"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
shot() { "$CHROME" --headless --hide-scrollbars --force-device-scale-factor=2 --window-size="$2" --screenshot="../$1.png" "file://$PWD/$1.html"; }
shot flow 1200,330
shot day 1200,640
