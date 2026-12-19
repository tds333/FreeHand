# Remove the Electron desktop app, keep the PyInstaller CLI build

## Intent and why

Freehand ships two human interfaces that matter going forward: the terminal and `freehand web`. The Electron
desktop app is another distribution channel with its own dependencies, release workflow, signing, auto-updates and
bug surface. We want to stop maintaining and shipping it, while keeping the ability to build the standalone
`freehand` executable that PyInstaller already produces from `desktop/bundle_entry.py` and its spec.

## Goals

- Delete the Electron app, its npm toolchain, installers, updater, release workflow and tests.
- Keep the PyInstaller build of the standalone CLI as a supported local/manual build, with a CI smoke build that
  proves the checked-in spec and script still produce a runnable `freehand`.
- Remove the Electron-only bridge code from the browser interface and its tests.
- Leave the browser interface, `freehand web`, and the terminal unchanged for people who do not use Electron.

## Non-goals

- No standalone CLI release workflow or downloadable PyInstaller artifacts for GitHub Releases. The tag-triggered
  PyPI release stays as it is.
- No change to `freehand web --background` / the background-server daemon or its `/api/ping` endpoint; they remain
  ordinary web-server features.
- No edits to `CHANGELOG.md` or historical `docs/releases/*` notes.
- No new features in the browser interface to replace desktop-only conveniences; browser fallbacks that already
  exist (path prompt, Web Notifications) are the only behaviour.

## Constraints

- `src/freehand/runtime/` stays stdlib-only and importable on Python 3.11.
- Lines at most 120 characters; comments say why, not what.
- A behaviour change comes with a test; no real model APIs or user credentials in tests.
- Version strings remain consistent in `src/freehand/__init__.py` and `src/freehand/runtime/agent.py`; the desktop
  package version checks go away with the package.

## Approaches

1. **Build-only (chosen).** Move `bundle_entry.py`, the PyInstaller spec and `bundle-cli.sh` to a new `packaging/`
   directory; delete the rest of `desktop/`; add one CI smoke job that runs the script and the built binary. Simple,
   keeps the binary buildable without resurrecting an installer pipeline.
2. **Release artifacts.** Replace `desktop-release.yml` with a workflow that builds the frozen CLI on macOS and Linux
   and attaches archives to a draft release. Rejected: pulls release/signing/update maintenance back in for a format
   nobody has asked to keep publishing.
3. **Fold into `release.yml`.** Build the frozen CLI as part of the tag-triggered PyPI release. Rejected: the tag
   release is about the Python package, and this couples two independent deliverables.

## Design

- **Packaging layout.** `packaging/bundle_entry.py` (moved unchanged), `packaging/freehand.spec` (entry path
  adjusted for the new location), and `packaging/bundle-cli.sh`. The script builds with PyInstaller into
  `dist/freehand` and work files in `build/pyinstaller`, then runs the built binary with `--version` in a temporary
  `FREEHAND_HOME`. Root `dist/` and `build/` are already ignored; adjust `.gitignore` and `Makefile clean` for the
  old `desktop/` paths.
- **CI smoke build.** A `cli-bundle` job in `ci.yml` on `ubuntu-latest`, gated by `scope.full` like the other heavy
  jobs, runs `packaging/bundle-cli.sh` and fails if the frozen binary cannot report its version. Add it to
  `.github/scripts/ci.py`'s check list and the `result` job's needs so CI cannot pass with it broken.
- **Electron removal.** Delete `.github/workflows/desktop-release.yml`, the `desktop-dependencies` CI job,
  `.github/scripts/npm_audit.py`, the npm Dependabot entry, all desktop JS and Python tests, and the remaining
  `desktop/` files. Update `pr_hygiene.py` so only web/UI prefixes require visual proof, and update any CODEOWNERS or
  Makefile references. Installer/update docs (`desktop/README.md`) disappear with the app.
- **Web bridge removal.** Remove `window.freehandDesktop` branches and desktop-only code paths from
  `src/freehand/web/` (notices, native menus and shortcuts, folder picker/remembered folder, save-as, update and
  service-restart UI, desktop path/thumbnail helpers, desktop state handshake). Keep the browser fallbacks and any
  server endpoint still used by the browser or by `freehand web --background`. Delete or convert tests that only
  exercised the Electron bridge.
- **Docs.** Update `README*.md`, `CONTRIBUTING.md`, `AGENTS.md` and current docs under `docs/` so they describe the
  terminal and `freehand web` only, and document `packaging/bundle-cli.sh` as the way to build a standalone binary.
  Keep historical release notes untouched.
- **Tests.** Point the CA-bundle and frozen-CLI tests in `tests/test_packaging.py` at `packaging/bundle_entry.py`;
  drop desktop version checks; rewrite workflow/CI contract tests for the new job and the absence of the desktop
  workflow; keep browser coverage of the remaining page behaviour.

## What's left to the builder

- Exact line-level list of `window.freehandDesktop` branches and which server endpoints become unused; remove only
  what is proven desktop-only.
- Exact test rewrites for tests that currently stub the Electron bridge to test normal page behaviour.
- Any leftover references in scripts, workflows, docs and generated assets discovered while deleting `desktop/`.
