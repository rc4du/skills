#!/bin/sh
# Exit 4 with the install line when uv is missing; otherwise run ingest.py through uv (defuddle is checked by ingest.py).
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
if ! command -v uv >/dev/null 2>&1; then
  echo "uv is not on PATH: curl -LsSf https://astral.sh/uv/install.sh | sh (or brew install uv)" >&2
  exit 4
fi
exec uv run --quiet --script "$here/ingest.py" "$@"
