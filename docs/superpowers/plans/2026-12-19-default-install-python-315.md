# Default Install on Python 3.15 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** New installs through `install.sh` use uv-managed Python 3.15 by default.

**Architecture:** `install.sh` passes `--python 3.15` to `uv tool install`; the install-script contract tests and installation docs change with it. Python 3.15 is already in the CI core matrix on Linux and macOS.

**Tech Stack:** POSIX sh, uv, Python 3.15, pytest.

**Spec:** This plan's Goal and Global Constraints (single-line behavior change; no separate design doc).

## Global Constraints

- `pyproject.toml` keeps `requires-python = ">=3.11"`; 3.15 is the default install interpreter, not a new minimum.
- Use stable Python `3.15`, not free-threaded `3.15t`.
- Do not change existing-install migration behavior: `freehand update` still runs `uv tool upgrade freehand-ai` and does not switch an existing tool environment's Python.
- Do not change the container example `docs/container.md` (`FROM python:3.12-slim`) or `docs/benchmarks.md` (Harbor's own requirement).
- Do not edit `CHANGELOG.md`.

## Review Focus

- An existing uv tool installation keeps its original Python after this change; only fresh installs get 3.15 (accepted non-goal, no migration).
- Translators keep every localized README's install sentence consistent with the English README and with each other.
- The fake-uv tests assert exact `uv tool install` arguments for both the default GitHub spec and `FREEHAND_INSTALL_SPEC`; both must expect 3.15.
- uv must provision Python 3.15 on both Linux and macOS without a fallback; CI core already runs on 3.15, so no fallback logic is added.

---

### Task 1: Pass Python 3.15 from the install script

**Files:**
- Modify: `install.sh`
- Test: `tests/test_packaging.py`

**Interfaces:**
- Consumes: existing `install.sh` argument construction and `test_install_sh_builds_from_the_github_source_unless_told_otherwise`.
- Produces: `install.sh` invokes `uv tool install --upgrade --python 3.15 "$spec"`.

- [ ] **Step 1: Update the failing test expectations**

In `tests/test_packaging.py::test_install_sh_builds_from_the_github_source_unless_told_otherwise`, change both assertions to `--python 3.15`:

```python
assert "tool install --upgrade --python 3.15 git+https://github.com/microsoft/FreeHand" in log.read_text()
...
assert f"tool install --upgrade --python 3.15 {tmp_path / 'checkout'}" in log.read_text()
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `uv run --no-sync pytest -q tests/test_packaging.py::test_install_sh_builds_from_the_github_source_unless_told_otherwise`
Expected: FAIL because the script still logs `--python 3.12`.

- [ ] **Step 3: Change the installer**

In `install.sh`, change line 27 to:

```sh
uv tool install --upgrade --python 3.15 "$spec"     # warns, with the fix, if the command directory is not on PATH
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `uv run --no-sync pytest -q tests/test_packaging.py::test_install_sh_builds_from_the_github_source_unless_told_otherwise`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add install.sh tests/test_packaging.py
git commit -m "install with Python 3.15 by default"
```

---

### Task 2: Update installation docs to Python 3.15

**Files:**
- Modify: `README.md`, `README.es.md`, `README.fr.md`, `README.ja.md`, `README.ko.md`, `README.zh-CN.md`
- Modify: `docs/copilot.md`

**Interfaces:**
- Consumes: Task 1's `--python 3.15` installer behavior.
- Produces: all docs describing the script's default and matching `uv tool install` example say Python 3.15.

- [ ] **Step 1: Update the English README**

In `README.md`, replace both `3.12` occurrences in the install paragraph with `3.15`:
"the script installs ... Freehand with its own Python 3.15" and
`uv tool install --python 3.15 git+https://github.com/microsoft/FreeHand`.

- [ ] **Step 2: Update each localized README**

Make the same two `3.12` -> `3.15` replacements in the install paragraph of `README.es.md`, `README.fr.md`,
`README.ja.md`, `README.ko.md`, and `README.zh-CN.md`.

- [ ] **Step 3: Update the Copilot install example**

In `docs/copilot.md`, change `uv tool install --python 3.12 'freehand-ai[copilot]'` to
`uv tool install --python 3.15 'freehand-ai[copilot]'`.

- [ ] **Step 4: Verify no installer docs still say 3.12**

Run:
```bash
grep -rn "3\.12" install.sh README*.md docs/copilot.md --exclude='*.svg'
```
Expected: no matches.

- [ ] **Step 5: Run affected checks**

Run:
```bash
uv run --no-sync pyflakes src tests .github/scripts
uv run --no-sync pytest -q tests/test_packaging.py tests/test_release_workflows.py::test_shared_checks_cover_supported_platforms_browser_runtime_install_and_dependencies
```
Expected: pyflakes prints nothing; pytest passes.

- [ ] **Step 6: Commit**

```bash
git add README.md README.es.md README.fr.md README.ja.md README.ko.md README.zh-CN.md docs/copilot.md
git commit -m "document Python 3.15 as the default install"
```
