#!/usr/bin/env bash
set -euo pipefail
# Explicit human-run action after the PR has been reviewed and deployed.
command -v google-chrome >/dev/null || { echo 'Google Chrome is required' >&2; exit 1; }
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APP_DIR"
cp "$(dirname "${BASH_SOURCE[0]}")/tool-calendar.desktop" "$APP_DIR/tool-calendar.desktop"
chmod 644 "$APP_DIR/tool-calendar.desktop"
printf 'Installed %s/tool-calendar.desktop\n' "$APP_DIR"
