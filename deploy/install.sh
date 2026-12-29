#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root="$HOME/.local/share/sarts-net-skimmer"
unit=sarts-net-skimmer.service
voices="$HOME/.cache/sarts-net-skimmer"

tailscale ip -4 >/dev/null
bun install --frozen-lockfile
bun run build
install -d "$root"/{skimmer,web,dist} "$HOME/.config/systemd/user" "$voices"
install -m 644 .python-version pyproject.toml uv.lock known-calls.txt "$root/"
install -m 644 skimmer/*.py "$root/skimmer/"
install -m 644 web/index.html "$root/web/"
install -m 644 dist/log.{css,js} "$root/dist/"
(
  cd "$root"
  uv sync --locked --no-dev
  .venv/bin/python -m piper_tts.download_voices --download-dir "$voices" en_GB-alba-medium en_US-ljspeech-high
  HF_HUB_DISABLE_XET=1 .venv/bin/python -c 'from skimmer.speech import Local; Local()'
)
install -m 644 "deploy/$unit" "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable "$unit"
systemctl --user restart "$unit"
