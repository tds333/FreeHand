"""Publishing must validate the release ref, not rely on an unrelated green main build."""
from pathlib import Path
import re

import pytest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


def job(source, name):
    match = re.search(rf"(?ms)^  {re.escape(name)}:\n(.*?)(?=^  [\w-]+:\n|\Z)", source)
    assert match, f"Missing workflow job: {name}"
    return match.group(1)


@pytest.mark.parametrize("workflow,publisher", [("release.yml", "pypi")])
def test_publishers_require_the_shared_checks_on_the_release_ref(workflow, publisher):
    source = (WORKFLOWS / workflow).read_text()
    checks = job(source, "checks")
    assert checks.strip() == "uses: ./.github/workflows/ci.yml"
    publishing = job(source, publisher)
    assert "    needs: checks\n" in publishing
    assert not re.search(r"^    (if|continue-on-error):", publishing, re.MULTILINE)
    assert "ref:" not in source


def test_shared_checks_cover_supported_platforms_browser_runtime_install_and_dependencies():
    source = (WORKFLOWS / "ci.yml").read_text()
    assert "  workflow_call:\n" in source
    tests = job(source, "core")
    assert "os: [ubuntu-latest, macos-latest]" in tests
    assert 'python: ["3.11", "3.15"]' in tests
    assert "pytest -q --suite=core" in tests
    quality = job(source, "quality")
    for command in ("pyflakes src tests .github/scripts", "node --check", "uv build", "actionlint"):
        assert command in quality
    browser = job(source, "browser")
    assert "--suite=browser --require-browser" in browser
    assert "os: [ubuntu-latest, macos-latest]" in browser
    assert "shard: [1, 2, 3]" in browser
    assert "--shard=${{ matrix.shard }}/3" in browser
    assert "--python 3.11" in job(source, "runtime-python311")
    assert 'sh install.sh' in job(source, "install-script")
    assert "sh packaging/bundle-cli.sh" in job(source, "cli-bundle")
    assert "continue-on-error" not in source


def test_workflows_declare_least_privilege_permissions_and_pin_third_party_actions():
    sha_ref = re.compile(r"uses:\s+[\w.-]+/[\w.-]+@[0-9a-f]{40}\b")
    for path in sorted(WORKFLOWS.glob("*.yml")):
        source = path.read_text()
        assert re.search(r"(?m)^permissions:\n  contents: read\n", source), path.name
        for line in source.splitlines():
            stripped = line.strip()
            if stripped.startswith("- uses:") or stripped.startswith("uses:"):
                if "./.github/" in stripped:
                    continue
                assert sha_ref.search(stripped), (path.name, stripped)


def test_one_required_result_checks_skips_and_failures_without_skipping_the_workflow():
    source = (WORKFLOWS / "ci.yml").read_text()
    assert "paths-ignore:" not in source and "paths:" not in source.split("jobs:")[0]
    assert "cancel-in-progress:" in source and "github.event_name == 'pull_request'" in source
    assert "group: ci-${{ github.workflow }}-" in source
    result = job(source, "result")
    assert "name: CI result" in result and "if: always()" in result
    checks = re.findall(r"^  ([\w-]+):$", source.split("jobs:", 1)[1], re.MULTILINE)
    needs = re.search(r"needs: \[([^]]+)\]", result).group(1).split(", ")
    assert set(needs) == set(checks) - {"result"}
    assert "toJSON(needs)" in result and "ci.py result" in result
    for name in set(needs) - {"scope", "quality"}:
        source_job = job(source, name)
        assert "needs: [scope, quality]" in source_job
        assert "if: needs.scope.outputs.full == 'true'" in source_job
    for name in ("core", "browser"):
        source_job = job(source, name)
        assert "--durations=20" in source_job and "--junitxml=" in source_job
        assert "if: always()" in source_job and "actions/upload-artifact@" in source_job




def test_desktop_app_and_release_pipeline_are_gone():
    assert not (ROOT / "desktop" / "package.json").exists()
    assert not (WORKFLOWS / "desktop-release.yml").exists()
    assert not (ROOT / ".github" / "scripts" / "npm_audit.py").exists()
    ci = (WORKFLOWS / "ci.yml").read_text()
    assert "desktop-dependencies" not in ci and "npm " not in ci
    assert "desktop-release" not in "".join(p.read_text() for p in WORKFLOWS.glob("*.yml"))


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
    assert 'target="dist/freehand/freehand"' in script
    assert 'target="dist/onefile/freehand"' in script
    assert 'FREEHAND_HOME="$(mktemp -d)" "$target" --version' in script
