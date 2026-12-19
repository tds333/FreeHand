# Releasing Freehand

## Required checks

The tag-triggered PyPI release calls [the shared CI workflow](../.github/workflows/ci.yml) from the selected release
commit. Publishing jobs use `needs: checks`, so a failed or cancelled check prevents publication. They do not reuse a
green result from a different commit on `main`.

The shared checks include:

- one quick gate for Python lint, JavaScript/workflow syntax, CI contracts, documentation assets and package builds;
- non-browser tests on macOS and Linux, each on Python 3.11 and 3.14;
- real-browser tests on both macOS and Linux, on Python 3.11, in three deterministic shards per OS;
  Chrome is required, so a missing browser fails rather than silently skipping the suite;
- standard-library runtime imports on Python 3.11;
- installation through `install.sh` on Linux;
- a PyInstaller smoke build of the standalone CLI (`sh packaging/bundle-cli.sh`) that runs the built executable with
  `--version` in an isolated home;
- a final result that rejects failed, cancelled, missing or unexpectedly skipped checks.

Release callers always run the full shared checks, even for documentation-only release commits. The light path and
cancellation of superseded ordinary CI runs do not bypass or cancel a release caller's checks. See [CI](ci.md).

These checks use fake model providers; they do not need model API credentials. Real-provider compatibility checks
are a separate, optional nightly workflow and are not release gates.

## Platform targets

- CLI and web: macOS and Linux, including Linux under WSL2. Native Windows: **coming soon**.
- The standalone PyInstaller CLI can be built locally or by the `cli-bundle` CI job with `sh packaging/bundle-cli.sh`;
  it writes `dist/freehand/freehand`. `make bundle-cli-onefile` builds a single-file executable at
  `dist/onefile/freehand`. Neither is published by the release workflow.

## Before publishing

1. Confirm the applicable Microsoft open-source, security, third-party and branding approvals with the maintainers.
2. Review the release diff, update the changelog and keep CLI/runtime release versions aligned.
3. In repository settings, configure the PyPI trusted publisher for `release.yml` and the `pypi` environment;
   restrict release-tag creation and configure any required environment reviewers. These settings are not created
   by the workflow files.
4. Push the matching `vX.Y.Z` tag only when publication is intended. The workflow re-runs the shared checks,
   verifies the tag against the package version, builds and publishes.
5. On clean target machines, verify installation, sign-in, a small task, interrupt/resume and uninstall.

Do not treat local partial test results as a substitute for the complete release checks.
