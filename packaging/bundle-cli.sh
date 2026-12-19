#!/bin/sh
# Build on each target OS/architecture. Never copy a developer's home, settings or credentials into the bundle.
set -eu
cd "$(dirname "$0")/.."
uv run --with pyinstaller pyinstaller --noconfirm --clean --onedir --name freehand \
  --distpath dist --workpath build/pyinstaller --specpath build/pyinstaller \
  --collect-all freehand --collect-all anthropic --collect-all prompt_toolkit --collect-all rich \
  --hidden-import freehand.terminal_child --hidden-import freehand.__main__ packaging/bundle_entry.py
FREEHAND_HOME="$(mktemp -d)" dist/freehand/freehand --version
