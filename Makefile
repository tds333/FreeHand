.DEFAULT_GOAL := help
SRC_DIR = ./src
PY_VERSIONS = 3.11 3.12 3.13 3.14 3.15 3.15t
TEST_SHARDS ?= 3
export UV_MANAGED_PYTHON ?= 1

##@ Build
.PHONY: build
build: ## Build wheel and source distribution
	uv build

.PHONY: bundle-cli
bundle-cli: ## Build the standalone CLI directory (dist/freehand/freehand)
	sh packaging/bundle-cli.sh

.PHONY: bundle-cli-onefile
bundle-cli-onefile: ## Build a single-file standalone CLI executable (dist/onefile/freehand)
	sh packaging/bundle-cli.sh onefile

##@ Quality
.PHONY: lint
lint: ## Run code checks
	uv run pyflakes src tests .github/scripts

.PHONY: runtime-check
runtime-check: ## Verify stdlib-only runtime imports on Python 3.11
	uv run --no-project --python 3.11 python -I -c "import sys; sys.path.insert(0, '$(SRC_DIR)/freehand/runtime'); import agent, providers, auth, shellenv, wsclient, calltrace"

.PHONY: test
test: ## Run non-browser tests in parallel shards
	uv run --no-sync python .github/scripts/ci.py parallel --shards 3 -- uv run --no-sync pytest -q --suite=core

.PHONY: test-file
test-file: ## Run tests matching TEST (e.g. make test-file TEST=tests/test_runtime.py)
	@test -n "$(TEST)" || (echo "Usage: make test-file TEST=path/or/-k expr" >&2; exit 2)
	uv run pytest -q $(TEST)

.PHONY: test-browser
test-browser: ## Run real-browser tests
	uv run pytest -q --suite=browser --require-browser

.PHONY: test-all
test-all: ## Run all tests in current Python
	uv run pytest -q

.PHONY: test-versions
test-versions: ## Run non-browser tests on all supported Python versions in parallel
	@pids=""; status=0; \
	for py_v in $(PY_VERSIONS); do \
		( uv run --isolated -p $$py_v python .github/scripts/ci.py parallel --shards $(TEST_SHARDS) -- \
			uv run --isolated -p $$py_v --with-editable . --extra dev pytest -q --suite=core ) & \
		pids="$$pids $$!"; \
	done; \
	for pid in $$pids; do wait $$pid || status=1; done; \
	exit $$status

##@ Utility
.PHONY: clean
clean: ## Delete temporary build and test files
	find . \( -path ./.git -o -path ./.venv \) -prune -o -type d \( -name __pycache__ -o -name .pytest_cache \) -prune -exec rm -rf {} +
	rm -rf build dist test-results htmlcov src/*.egg-info
	rm -f .coverage

.PHONY: install
install: install-uv ## Install the development environment
	uv sync --extra dev

.PHONY: install-uv
install-uv: ## Install uv
	@command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh

.PHONY: update-uv
update-uv: ## Update uv
	uv self update

.PHONY: update-lock
update-lock: ## Update lockfile
	uv lock --upgrade

.PHONY: help
help: ## Display this help
	@awk 'BEGIN {FS = ":.*##"; printf "\nUsage:\n  make <target>\033[36m\033[0m\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2 } /^##@/ { printf "\n\033[1m%s\033[0m\n", substr($$0, 5) } ' $(MAKEFILE_LIST)
