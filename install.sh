#!/usr/bin/env bash
# Installs the `dayboard` command, seeds ~/.config/dayboard, and turns on the 04:05 nightly timer.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
bin="$HOME/.local/bin"
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

claude_path="$(command -v claude || true)"
[[ -n $claude_path ]] || { echo "claude CLI not found on PATH; install it first" >&2; exit 1; }
claude_path="$(readlink -f "$claude_path")"

mkdir -p "$bin" "$units"
ln -sf "$here/bin/dayboard" "$bin/dayboard"
sed "s|@CLAUDE@|$claude_path|" "$here/systemd/dayboard-nightly.service" >"$units/dayboard-nightly.service"
cp "$here/systemd/dayboard-nightly.timer" "$units/dayboard-nightly.timer"

DAYBOARD_DIR="$here" "$bin/dayboard" init
systemctl --user daemon-reload
systemctl --user enable --now dayboard-nightly.timer
echo "Installed. Run 'dayboard' to open it; the report runs nightly at 04:05."
