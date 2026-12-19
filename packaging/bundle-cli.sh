#!/bin/sh
# Build on each target OS/architecture. Never copy a developer's home, settings or credentials into the bundle.
set -eu
mode="${1:-onedir}"
case "$mode" in
  onedir)
    flags="--onedir"
    dist="dist"
    work="build/pyinstaller"
    target="dist/freehand/freehand"
    ;;
  onefile)
    flags="--onefile"
    dist="dist/onefile"
    work="build/pyinstaller-onefile"
    target="dist/onefile/freehand"
    ;;
  *)
    echo "usage: $0 [onedir|onefile]" >&2
    exit 2
    ;;
esac
cd "$(dirname "$0")/.."
uv run --with pyinstaller pyinstaller --noconfirm --clean "$flags" --name freehand \
  --distpath "$dist" --workpath "$work" --specpath "$work" \
  --collect-all freehand --collect-all anthropic --collect-all prompt_toolkit --collect-all rich \
  --hidden-import freehand.terminal_child --hidden-import freehand.__main__ packaging/bundle_entry.py
FREEHAND_HOME="$(mktemp -d)" "$target" --version
