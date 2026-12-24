PYTHON ?= python3

.DEFAULT_GOAL := help

.PHONY: help install test lint fmt clean

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

install: ## Install the development tools (ruff)
	$(PYTHON) -m pip install ruff

test: ## Run the tests
	$(PYTHON) -m unittest discover -s tests -v

lint: ## Check formatting and style
	ruff check .
	ruff format --check .
	$(PYTHON) -m json.tool .claude-plugin/marketplace.json > /dev/null
	$(PYTHON) -m json.tool .claude-plugin/plugin.json > /dev/null
	$(PYTHON) -m json.tool .mcp.json > /dev/null
	@if command -v claude >/dev/null 2>&1; then claude plugin validate . --strict; elif [ -n "$$CI" ]; then echo "claude not found: CI needs it for plugin validate" >&2; exit 1; else echo "claude not found, skipping plugin validate"; fi
	@if command -v shellcheck >/dev/null 2>&1; then shellcheck install.sh; else echo "shellcheck not found, checking syntax only"; sh -n install.sh; fi

fmt: ## Format the Python code
	ruff format .

clean: ## Remove caches
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .ruff_cache
