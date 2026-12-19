# Remove Electron Desktop App, Keep PyInstaller CLI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Delete the Electron desktop shell, its npm/release/update machinery and its page bridge, while keeping a local and CI-verified PyInstaller build of the standalone `freehand` CLI.

**Architecture:** Move the two tracked PyInstaller inputs (`bundle_entry.py`, `bundle-cli.sh`) to `packaging/`; the spec stays generated into ignored `build/pyinstaller/`. Delete `desktop/` and all Electron automation/tests, add one `cli-bundle` CI job, and strip `window.freehandDesktop` paths from `src/freehand/web/` while preserving browser behaviour and stored path attachments.

**Tech Stack:** Python 3.11+, stdlib-only runtime, plain JavaScript/CSS, PyInstaller via `uv run --with pyinstaller`, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-19-remove-electron-desktop-keep-pyinstaller-design.md`

## Global Constraints

- `src/freehand/runtime/` stays stdlib-only and importable on Python 3.11.
- Lines are at most 120 characters; comments say why, not what.
- Do not edit `CHANGELOG.md` or historical `docs/releases/*`.
- Do not change model-facing text in `src/freehand/session.py` (including the prompt phrase "web and desktop interfaces"); it requires separate approval.
- Never call a real model API from a test.
- Version checks remain only for `freehand.__version__` and `agent.VERSION` (plus existing release tag check).
- Each task ends with `uv run pyflakes src tests .github/scripts` and its named tests passing, then a commit.

## Review Focus

- Frozen CLI entry points (`__terminal__`, `__acp_mcp__`, CA bundle fallback) still work from `packaging/bundle_entry.py`; covered by `tests/test_packaging.py`.
- Browser pages with no `window.freehandDesktop` have no `ReferenceError: desktop is not defined` and keep browser notifications, folder prompt, find and settings restart message; covered by `test_browser_assets_have_no_desktop_bridge` and the existing browser journeys.
- A browser reload keeps `freehand.cwd` (`null` for No project) without native folder storage; covered by `test_no_project` browser reload test.
- Old conversations/drafts containing `{path}` attachments still render as removable file cards and send the quoted path; covered by `test_saved_path_attachments_still_render_as_cards`.
- CI collection and contract tests no longer name deleted desktop tests/modules/jobs; covered by `test_real_collection_partitions_every_test_once_including_custom_browser_fixtures`, `test_gate_and_workflow_account_for_the_same_jobs`, and the updated release workflow tests.

---

### Task 1: Remove the desktop bridge from the browser page

**Files:**
- Modify: `src/freehand/web/app.js`, `src/freehand/web/workbench.js`, `src/freehand/web/state.js`
- Modify: `src/freehand/web/app.css`, `src/freehand/web/panels.css`, `src/freehand/web/index.html`
- Delete: `tests/test_web_attachments.py`
- Modify: `tests/test_web_e2e_more.py`, `tests/test_web_files.py`, `tests/test_web_no_project.py`,
  `tests/test_web_daily.py`, `tests/test_web_preview.py`, `tests/test_worktree_files.py`,
  `tests/test_web_progress.py`, `tests/test_web_workbench.py`, `tests/test_web_polish.py`, `tests/test_ci.py`

**Interfaces:**
- Consumes: existing browser APIs `/api/workbench/state`, `/api/settings`, `/api/projects`, `Notification`.
- Produces: no `window.freehandDesktop`/top-level `desktop` reference in `src/freehand/web/*.js`; no `.desktop.mac`
  CSS; historical `{path, preview}` file entries still render and send.

- [ ] **Step 1: Add the two regression tests before removing the bridge**

In `tests/test_web_workbench.py` add:

```python
def test_browser_assets_have_no_desktop_bridge():
    web = Path(server.__file__).parent / "web"
    for path in web.glob("*.js"):
        assert "freehandDesktop" not in path.read_text(), path.name
    for path in web.glob("*.css"):
        assert ".desktop.mac" not in path.read_text(), path.name
```

In `tests/test_web_e2e_more.py` add:

```python
def test_saved_path_attachments_still_render_as_cards(tmp_path, isolated_home, page):
    srv = FakeResponses([])
    httpd, hub = serve(tmp_path, srv.url, page)
    try:
        page.eval("view.files.push({name:'paper.pdf', size:3, path:'/data/paper.pdf'}); drawThumbs()")
        assert page.eval("document.querySelector('.file-card-name').textContent") == "paper.pdf"
        assert page.eval("document.querySelector('.file-card').title") == "/data/paper.pdf"
        page.eval("document.querySelector('.file-card-remove').click()")
        assert page.eval("view.files.length === 0 && $('thumbs').hidden")
    finally:
        stop(httpd, srv)
```

- [ ] **Step 2: Run both tests**

Run: `uv run pytest -q tests/test_web_workbench.py -k browser_assets_have_no_desktop_bridge tests/test_web_e2e_more.py -k saved_path_attachments_still_render_as_cards`
Expected: `browser_assets_have_no_desktop_bridge` FAILS because `freehandDesktop` is still in `app.js`;
`saved_path_attachments_still_render_as_cards` PASSES now and must keep passing after the bridge is removed.

- [ ] **Step 3: Strip the bridge from production JavaScript/CSS**

In `src/freehand/web/state.js`, delete the `window.freehandDesktop?.saveUIState?...` block in `enqueue` and the
`await window.freehandDesktop?.ackUIState?...` line in `flush`; keep server state sync and `lastError` reporting.
In `src/freehand/web/app.js`:
- delete `const desktop = window.freehandDesktop || null;`; make diagnostics `platform: "web"`.
- delete the `if (desktop) stage.addEventListener("contextmenu", ...)` picture-menu block (browser's native image menu stays).
- in `ended()`, delete `desktop.attention`, `desktop.notify` and `desktop.focus` branches; keep the browser
  `Notification` path and in-sight toast.
- delete `pathOf`; change `attach(files, asPaths = false)` to `attach(files)` and delete path/`asPaths` handling and
  the `desktop.thumbnailFor` promise block; keep `TEXTISH`/text/image handling. Keep `localFileCard`, `showPreview`,
  `if (file.path)` rendering/serialization so stored path attachments still work; remove `filePreviews` WeakMap and
  the `filePreviews.set(...)` line. Change the non-text/non-image toast to end with
  `"Put it in the project and mention it with @ instead."` (no desktop app mention).
- change the drop listener call to `attach([...event.dataTransfer.files])`.
- in `help()`, delete the `desktop ? [[MOD+F, ...]] : []` row.
- in `communicationSetting`, delete the `if (window.freehandDesktop?.restartService)` branch; always render the
  `span` `"Restart required"` and append `" Stop and restart freehand web, then reopen its address."`.
- in notification settings, delete `const web = !(desktop && desktop.notify)` and all `!web` branches; always use
  browser permission logic.
- set `const NEW_KEY = `⇧${MOD}O`;` and delete the `if (desktop) document.documentElement.classList.add(...)` line.
- delete `if (desktop && desktop.rememberFolder) ...` in `openFolder`; make `addProject` always use `askText`.
- change the find shortcut condition to `if (key === "f" && !event.shiftKey && (!$("findbar").hidden || log.querySelector(".earlier")))`.
- delete the entire `if (desktop && desktop.onCommand) { ... }` block.
- in `start()`, replace the desktop/lastFolder block with:
  `const folder = last === "null" ? null : last || undefined;` and
  `await loadOverview(folder).catch(() => loadOverview());`.
- update comments mentioning the desktop app/Electron where they explain removed code.

In `src/freehand/web/workbench.js`: delete the `desktop?.setShortcuts?...` line in `syncKeys`; in `saveAs` always
use `await askText("Save a copy", ...)`; delete the `desktop?.restartService` and `desktop?.checkUpdates` help cards
and their `help.push(...)` blocks.
In `app.css`: remove the `.drag`/`.desktop.mac` rules and `.desktop.mac` overrides (lines around 122-137, 847, 859,
870) and update the find comment. In `panels.css`: remove the `.desktop.mac #head` rule. In `index.html`: remove
`<div class="drag"></div>`.

- [ ] **Step 4: Update/delete bridge-only tests**

Delete `tests/test_web_attachments.py` and remove any `test_web_attachments`/deleted-module names from
`tests/test_ci.py` (the `for module in (...)` tuple in the collection test).
Delete these tests/blocks:
- `tests/test_web_e2e_more.py`: `DESKTOP_NOTIFY`, `test_in_the_desktop_app_a_finished_session_notifies_through_the_app`,
  `test_older_desktop_bridges_show_file_cards_without_native_previews`.
- `tests/test_web_daily.py`: `test_native_shortcuts_respect_the_same_modal_boundary_as_page_keys`.
- `tests/test_web_preview.py`: `test_desktop_picture_menu_distinguishes_files_from_attachments`.
- `tests/test_web_no_project.py`: `test_desktop_restores_selection_or_starts_with_no_project`.
- `tests/test_web_progress.py`: `test_desktop_restart_is_explicit_and_failure_stays_visible_above_settings`.
- `tests/test_web_workbench.py`: `test_native_and_page_search_use_the_same_switcher`.
- `tests/test_web_polish.py`: `test_the_window_edges_are_not_drag_regions_under_an_open_dialog_or_menu`.
Remove the `desktop` parameter and `window.freehandDesktop` stub from:
- `tests/test_web_files.py::test_file_links_in_saved_and_streaming_replies` (keep one browser run).
- `tests/test_worktree_files.py::test_worktree_markdown_preview_and_context_actions` (keep one browser run,
  screenshot suffix `worktree-preview-web`/`worktree-context-menu-web`).

- [ ] **Step 5: Run the affected browser tests and pyflakes**

Run:
`uv run pytest -q --require-browser tests/test_web_e2e_more.py tests/test_web_files.py tests/test_web_no_project.py tests/test_web_daily.py tests/test_web_preview.py tests/test_worktree_files.py tests/test_web_progress.py tests/test_web_workbench.py tests/test_web_polish.py`
Expected: PASS; also run `uv run pytest -q tests/test_ci.py` (collection test still passes).

- [ ] **Step 6: Commit**

```bash
git add src/freehand/web tests
git commit -m "remove the Electron desktop bridge from the browser page"
```

---

### Task 2: Delete the Electron app, npm/updater release pipeline and their tests

**Files:**
- Delete: `desktop/` Electron files (`development.js`, `main.js`, `notice*`, `package*.json`, `preload.js`,
  `recovery.js`, `updates.js`, `build/*`, `scripts/dev-app.js`, `scripts/release-updates.js`,
  `scripts/render-icons.py`, `README.md`); keep `desktop/bundle_entry.py` and `desktop/scripts/bundle-cli.sh` for Task 3
- Delete: `tests/desktop_*.js`, `tests/test_desktop_*.py`, `tests/test_npm_audit.py`
- Delete: `.github/scripts/npm_audit.py`, `.github/workflows/desktop-release.yml`
- Modify: `.github/workflows/ci.yml`, `.github/scripts/ci.py`, `.github/dependabot.yml`, `.github/CODEOWNERS`,
  `.github/scripts/pr_hygiene.py`, `Makefile`, `tests/test_ci.py`, `tests/test_release_workflows.py`,
  `tests/test_packaging.py`, `tests/test_brand_assets.py`, `tests/test_pr_hygiene.py`

**Interfaces:**
- Consumes: existing CI check list `CHECKS` in `.github/scripts/ci.py` and job names in `ci.yml`.
- Produces: CI checks `('scope', 'quality', 'core', 'browser', 'runtime-python311', 'install-script')`;
  `CI result` needs exactly those; no npm/Electron files in the repository.

- [ ] **Step 1: Delete the Electron files and desktop-only tests**

Remove the listed files/directories with `git rm`; verify only `desktop/bundle_entry.py`, `desktop/scripts/bundle-cli.sh`
(and empty `.pyinstaller` if present) remain before Task 3.

- [ ] **Step 2: Remove desktop automation**

- `.github/workflows/ci.yml`: delete the `desktop-dependencies` job; remove it from the `result` job's `needs`;
  change the JS syntax step to `for file in src/freehand/web/*.js; do node --check "$file"; done`.
- `.github/scripts/ci.py`: remove `'desktop-dependencies'` from `CHECKS`.
- `.github/dependabot.yml`: delete the npm `/desktop` entry; keep github-actions and uv.
- `.github/CODEOWNERS`: delete the two `/desktop/package*.json` lines.
- `.github/scripts/pr_hygiene.py`: change `VISUAL_PREFIXES` to `("src/freehand/web/",)` and update the reminder
  text to `"UI/TUI/Web or export files"`; update `tests/test_pr_hygiene.py` by deleting the desktop test and adding
  `assert hygiene.VISUAL_PREFIXES == ("src/freehand/web/",)`.
- `Makefile`: remove `-o -path ./desktop/node_modules` from `clean`.

- [ ] **Step 3: Update packaging/version/brand/workflow contract tests**

- `tests/test_packaging.py`: replace `test_runtime_and_desktop_versions_match_the_package` with
  `test_runtime_version_matches_the_package` asserting only `agent.VERSION == freehand.__version__`; keep the CA and
  frozen-CLI tests pointing at `desktop/bundle_entry.py` until Task 3.
- `tests/test_brand_assets.py`: delete `test_desktop_rasters_are_current_and_have_the_expected_canvas` and
  `test_desktop_packages_use_the_current_icons`; remove now-unused `hashlib`/`json`/`struct` imports and update the
  module docstring.
- `tests/test_ci.py`: replace `'desktop/README.md'` in `test_unknown_and_executable_paths_require_full_checks` with
  `'scripts/file-icons.mjs'`; remove the `test_desktop_notice_page` assertion from the collection test.
- `tests/test_release_workflows.py`: delete `test_desktop_package_and_lockfile_versions_match_the_cli`,
  `test_lockfile_excludes_the_reported_vulnerable_build_dependencies`,
  `test_desktop_build_node_requirement_matches_the_toolchain_and_docs`,
  `test_desktop_main_ipc_handlers_validate_trusted_sender`, `test_desktop_publishing_joins_all_platforms_and_never_lets_builders_upload`,
  `test_desktop_checks_use_persisted_channel_and_rosetta_architecture`,
  `test_linux_desktop_release_builds_and_collects_rpm_alongside_existing_formats`, and
  `test_packaging_uses_validated_sources_and_smoke_tests_the_native_bundle_instead_of_repeating_pytest`. Change
  `test_publishers_require_the_shared_checks_on_the_release_ref` to parametrize only `("release.yml", "pypi")`. Remove
  the desktop-dependencies block from `test_shared_checks_cover_supported_platforms_browser_runtime_install_and_dependencies`
  and the desktop-release assertions from `test_workflows_declare_least_privilege_permissions_and_pin_third_party_actions`.
  Add:

```python
def test_desktop_app_and_release_pipeline_are_gone():
    assert not (ROOT / "desktop" / "package.json").exists()
    assert not (WORKFLOWS / "desktop-release.yml").exists()
    assert not (ROOT / ".github" / "scripts" / "npm_audit.py").exists()
    ci = (WORKFLOWS / "ci.yml").read_text()
    assert "desktop-dependencies" not in ci and "npm " not in ci
    assert "desktop-release" not in "".join(p.read_text() for p in WORKFLOWS.glob("*.yml"))
```

- [ ] **Step 4: Run contract tests and pyflakes**

Run: `uv run pyflakes src tests .github/scripts && uv run pytest -q tests/test_ci.py tests/test_release_workflows.py tests/test_packaging.py tests/test_brand_assets.py tests/test_pr_hygiene.py`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A desktop tests .github Makefile
git commit -m "remove the Electron desktop app and its release pipeline"
```

---

### Task 3: Move the PyInstaller build to `packaging/` and add the CI smoke build

**Files:**
- Move: `desktop/bundle_entry.py` -> `packaging/bundle_entry.py`
- Move: `desktop/scripts/bundle-cli.sh` -> `packaging/bundle-cli.sh`
- Modify: `.gitignore`, `.github/workflows/ci.yml`, `.github/scripts/ci.py`, `tests/test_packaging.py`,
  `tests/test_release_workflows.py`, `tests/test_ci.py`
- Modify comments/paths: `src/freehand/mcp.py`, `src/freehand/acp_mcp.py`

**Interfaces:**
- Consumes: `packaging/bundle_entry.py` entry behavior (`__terminal__`, `__acp_mcp__`, CA fallback, `freehand.cli.main`).
- Produces: `sh packaging/bundle-cli.sh` outputs `dist/freehand/freehand`; CI job `cli-bundle` runs that script and
  joins `CHECKS`/`result` needs.

- [ ] **Step 1: Move the tracked PyInstaller assets and update the script**

Run `mkdir -p packaging && git mv desktop/bundle_entry.py packaging/bundle_entry.py && git mv desktop/scripts/bundle-cli.sh packaging/bundle-cli.sh`
and remove the leftover empty `desktop/` directory (the ignored `.pyinstaller`/`runtime` build output is not tracked).
Rewrite `packaging/bundle-cli.sh`:

```sh
#!/bin/sh
# Build on each target OS/architecture. Never copy a developer's home, settings or credentials into the bundle.
set -eu
cd "$(dirname "$0")/.."
uv run --with pyinstaller pyinstaller --noconfirm --clean --onedir --name freehand \
  --distpath dist --workpath build/pyinstaller --specpath build/pyinstaller \
  --collect-all freehand --collect-all anthropic --collect-all prompt_toolkit --collect-all rich \
  --hidden-import freehand.terminal_child --hidden-import freehand.__main__ packaging/bundle_entry.py
FREEHAND_HOME="$(mktemp -d)" dist/freehand/freehand --version
```

The spec stays generated in ignored `build/pyinstaller/`; do not add a tracked spec. Remove `/desktop/runtime/` and
`/desktop/.pyinstaller/` from `.gitignore` (root `/build/` and `dist/` already cover the new outputs).

- [ ] **Step 2: Point tests/comments at the new paths**

- `tests/test_packaging.py`: change both `Path(...)/"desktop"/"bundle_entry.py"` references and the `frozen_cli`
  docstring to `packaging/bundle_entry.py`; keep all CA-bundle and frozen-CLI assertions unchanged.
- `src/freehand/acp_mcp.py` line ~187: change `(desktop/bundle_entry.py)` to `(packaging/bundle_entry.py)`.
- `src/freehand/mcp.py` line ~460 and `src/freehand/cli.py` help/comments: reword "desktop app's bundled CLI" to
  "bundled CLI" without changing behavior.

- [ ] **Step 3: Add the `cli-bundle` CI job**

In `.github/workflows/ci.yml`, add under `install-script`:

```yaml
  cli-bundle:
    needs: [scope, quality]
    if: needs.scope.outputs.full == 'true'
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09 # v5
      - uses: astral-sh/setup-uv@d0cc045d04ccac9d8b7881df0226f9e82c39688e # v6
      - run: uv sync --locked
      - run: sh packaging/bundle-cli.sh
```

Add `cli-bundle` to `CHECKS` in `.github/scripts/ci.py` and to the `result` job's `needs` list in `ci.yml`.

- [ ] **Step 4: Update CI/release contract tests**

In `tests/test_release_workflows.py` update `test_shared_checks_cover_supported_platforms...` to assert `cli-bundle`
has `sh packaging/bundle-cli.sh`; add:

```python
def test_cli_bundle_job_runs_the_packaging_script_and_joins_the_result_gate():
    source = (WORKFLOWS / "ci.yml").read_text()
    bundle = job(source, "cli-bundle")
    assert "needs: [scope, quality]" in bundle
    assert "if: needs.scope.outputs.full == 'true'" in bundle
    assert "sh packaging/bundle-cli.sh" in bundle
    result = job(source, "result")
    assert "cli-bundle" in re.search(r"needs: \[([^]]+)\]", result).group(1)
    script = (ROOT / "packaging" / "bundle-cli.sh").read_text()
    assert "packaging/bundle_entry.py" in script
    assert "dist/freehand/freehand --version" in script
```

`tests/test_ci.py` needs no new list entry beyond `CHECKS` being imported from `ci.py`; run it to verify the gate and
workflow job names still match.

- [ ] **Step 5: Run the tests and build the frozen CLI**

Run: `uv run pyflakes src tests .github/scripts && uv run pytest -q tests/test_packaging.py tests/test_ci.py tests/test_release_workflows.py`
Expected: PASS. Then run `sh packaging/bundle-cli.sh` (needs uv and network for PyInstaller); expected: exit 0 and a
version line from `dist/freehand/freehand --version`.

- [ ] **Step 6: Commit**

```bash
git add -A packaging desktop .gitignore .github src tests
git commit -m "move PyInstaller CLI build to packaging and smoke-test it in CI"
```

---

### Task 4: Update documentation for a terminal-and-web-only product

**Files:**
- Modify: `README.md`, `README.es.md`, `README.fr.md`, `README.ja.md`, `README.ko.md`, `README.zh-CN.md`
- Delete: `docs/assets/desktop-demo.webp`
- Modify: `CONTRIBUTING.md`, `AGENTS.md`, `docs/releasing.md`, `docs/ci.md`, `docs/usage.md`, `docs/workbench.md`,
  `docs/web-ui.md`, `docs/config.md`, `docs/security.md`

**Interfaces:**
- Consumes: the `packaging/bundle-cli.sh` build command and the final CI job list from Tasks 2-3.
- Produces: current docs describe terminal/web and mention `packaging/bundle-cli.sh`, with no links to deleted
  `desktop/` paths.

- [ ] **Step 1: Rewrite the README desktop content in every language**

In each README: remove the desktop-only paragraph under Install ("Desktop builds target..." / localized equivalent),
remove the whole "Desktop app (beta)" section and its `desktop-demo.webp` image, rename/reword the remaining
"browser and desktop" mentions to browser/web only, and add one sentence under Install/Quick start that a standalone
binary can be built with `sh packaging/bundle-cli.sh` (outputs `dist/freehand/freehand`). Delete
`docs/assets/desktop-demo.webp`. Replace "the desktop app (beta), a..." product sentence with the web interface only.

- [ ] **Step 2: Update contributor, agent and current docs**

- `CONTRIBUTING.md`: in Layout replace `desktop/ Electron shell around freehand web` with
  `packaging/ PyInstaller entry point and script for the standalone freehand binary`; remove `desktop` from the
  visual-proof list; change the Releases line to remove "desktop dependency overrides and platform targets".
- `AGENTS.md`: remove the `When changing desktop/` command paragraph; change the version rule from four places to
  two (`src/freehand/__init__.py` and `src/freehand/runtime/agent.py`); update Layout with `packaging/` and no
  `desktop/`; keep the runtime, model-facing and testing rules intact.
- `docs/releasing.md`: keep only `release.yml` in "Required checks"; replace the desktop npm bullet with the
  `cli-bundle` PyInstaller smoke bullet; delete "Desktop build dependencies", the desktop Platform targets bullets
  (leave CLI/web), the desktop publishing steps 5-7 (renumber the remaining steps), and the entire "Desktop update
  acceptance" section.
- `docs/ci.md`: change the Runtime/install/dependencies row to mention the PyInstaller CLI bundle smoke build; remove
  desktop packaging claims from the paragraph after the docs allowlist explanation; remove the npm-audit bullet from
  "Reading a red check" (CI result/cli-bundle guidance replaces it); add `cli-bundle` to the job coverage.
- `docs/usage.md`, `docs/workbench.md`, `docs/web-ui.md`, `docs/config.md`, `docs/security.md`: replace "browser and
  desktop"/"web and desktop" with the browser interface only; remove links to `desktop/README.md`; delete the
  "Desktop packaging" workbench table row and desktop package/update bullet points; in `docs/web-ui.md` remove
  `tests/test_desktop_*.py` from the test list. Do not edit `src/freehand/session.py` prompt text.

- [ ] **Step 3: Verify docs and tests**

Run:
`uv run pytest -q tests/test_brand_assets.py`
and grep for stale current-doc references:

```sh
grep -rn -E 'desktop/README|desktop-release|npm_audit|desktop-demo|desktop/package' README*.md CONTRIBUTING.md AGENTS.md docs --exclude-dir=releases
```

Expected: no output (only historical release notes may still mention desktop).

- [ ] **Step 4: Commit**

```bash
git add -A README*.md CONTRIBUTING.md AGENTS.md docs
git commit -m "update documentation for web-only interface and packaging build"
```

---

### Task 5: Final repository verification

**Files:**
- No production edits expected; fix only stale references or test failures found here.

- [ ] **Step 1: Run lint and runtime import checks**

Run:
```bash
uv run pyflakes src tests .github/scripts
uv run --no-project --python 3.11 python -I -c "import sys; sys.path.insert(0, 'src/freehand/runtime'); import agent, providers, auth, shellenv, wsclient, calltrace"
```
Expected: both exit 0 with no output from pyflakes.

- [ ] **Step 2: Run the affected core and browser tests**

Run the targeted files from Tasks 1-4 plus `tests/test_ci.py tests/test_release_workflows.py tests/test_packaging.py tests/test_brand_assets.py tests/test_pr_hygiene.py`; for browser files use `--require-browser`. Expected: all pass.

- [ ] **Step 3: Confirm no stale Electron/PyInstaller references remain**

Run:
```sh
grep -rn -E 'freehandDesktop|desktop-release|npm_audit|desktop/package|desktop/runtime|desktop/.pyinstaller|desktop/bundle_entry' src tests .github Makefile .gitignore README*.md CONTRIBUTING.md AGENTS.md docs --exclude-dir=releases
```
Expected: no output except intentionally retained historical/model-facing text (none of the listed tokens should
appear).

- [ ] **Step 4: Commit any verification fixes**

```bash
git add -A
git commit -m "finish removing Electron desktop references"
```
(If no changes were needed, skip this commit and report that the tree is clean.)
